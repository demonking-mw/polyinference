"""Manage tool waits without taking over the broker's physical reservations."""

import asyncio
import sqlite3
from collections import deque
from dataclasses import replace
from datetime import datetime
from time import monotonic

from ..chatgpt_search import ALIAS, SearchLedger
from ..runtime.mcp_deadline import MCPDeadline
from ..runtime.processes import ResidentCapacityFull


class _SearchCapacity:
    """Treat contention in the separate Search account as unavailable capacity."""

    def __init__(self, ledger):
        self.ledger = ledger
        self.retry_at = 0.0
        self.claimed = None

    def __getattr__(self, name):
        return getattr(self.ledger, name)

    def _try(self, method, *args):
        try:
            return method(*args)
        except sqlite3.OperationalError as exc:
            if getattr(exc, "sqlite_errorcode", None) != sqlite3.SQLITE_BUSY:
                raise
            # Search closes the transaction before propagating BUSY. No
            # tool handoff can occur until a claim actually returns True.
            # Hold off the next head check so the broker yields to timers,
            # cancellations and other drivers rather than spinning on claim.
            self.retry_at = monotonic() + 0.25
            return False

    def available(self):
        return monotonic() >= self.retry_at and self._try(self.ledger.available)

    def claim(self, broker, row, arguments):
        if not self._try(self.ledger.claim, broker, row, arguments):
            return False
        self.claimed = row["operation_id"]
        return True

    def release(self, row):
        self.ledger.release(row)
        if self.claimed == row["operation_id"]:
            self.claimed = None

    def settled(self, row):
        # A cancelled or expired waiter never owned the account. Do not
        # require a write lock to release a claim it never acquired.
        if (not row.get("sent_at") and row["execution_termination"] == "not_started"
                and self.claimed != row["operation_id"]):
            return
        self.ledger.settled(row)


class Parking:
    """Track one directly-awaited call per managed driver and prioritize its return."""

    def __init__(self, gate):
        self.gate = gate
        self.watchers = {}
        self.waiting = {}
        self.returning = deque()
        broker = getattr(gate.runtime, "mcp", None)
        adapter = getattr(broker, "adapters", {}).get(ALIAS)
        if adapter and isinstance(adapter.ownership, SearchLedger):
            broker.adapters[ALIAS] = replace(adapter, ownership=_SearchCapacity(adapter.ownership))
        if broker and not gate.control.manual:
            gate.runtime.processes.read_waiter = self

    def occupied(self):
        # An application cannot observe or execute with the answer until the
        # OS restores its worker. Reserve returning readers ahead of new work.
        if not self.waiting:
            return len(self.gate.active)
        in_use = sum(pid not in self.waiting for pid in self.gate.active)
        return min(self.gate.runtime.config.max_workers, in_use + len(self.returning))

    def observe(self, request):
        pid = request.scope.process_id
        ticket = self.gate.active.get(pid)
        runtime = self.gate.runtime
        if (not ticket or not ticket.started or ticket.request or not ticket.pool
                or ticket.job.id != request.extensions.get("mcp/invocation")
                or request.payload.effect_class != "read" or not runtime.mcp.has(request.payload.capability_id)
                or not runtime.processes.owns_worker(pid) or request.operation_id in self.watchers):
            return False
        self.watchers[request.operation_id] = asyncio.current_task()
        return True

    def blocked(self, ticket):
        """A tool grant alone is not proof that a process waited for a peer."""
        if ticket.blocked:
            return True
        if not ticket.pool or not ticket.started or not ticket.admitted:
            return False
        return any(row["process_id"] == ticket.pid and row["pool"] == ticket.pool
                   and not row["external_write_key"] and row.get("sent_at")
                   and datetime.fromisoformat(row["sent_at"]) >= ticket.admitted
                   and row.get("execution_termination") != "not_started"
                   for _, _, row in self.gate.records.scan("mcp/call/"))

    def release(self, request):
        pid, op = request.scope.process_id, request.operation_id
        ticket = self.gate.active.get(pid)
        task = self.watchers.get(op)
        if (not task or not ticket or pid in self.waiting or self.gate.closing or self.gate.runtime.closing
                or ticket.job.cancelled or ticket.job.paused or self.gate.runtime.dispatch_blocked()
                or not self.gate.runtime.processes.handover_read(request, task)):
            return
        self.waiting[pid] = op
        ticket.blocked = True
        ticket.job.reason = "Waiting for the tool reply. Worker released"
        self.gate.control.changed()
        self.gate.wake()

    async def rejoin(self, request, *, cancelled=False):
        pid, op = request.scope.process_id, request.operation_id
        self.watchers.pop(op, None)
        if self.waiting.get(pid) != op:
            return
        runtime = self.gate.runtime
        ticket = self.gate.active[pid]
        ticket.job.reason = "Waiting for a worker to collect the tool result"
        self.returning.append(pid)
        self.gate.control.changed()
        deadline = MCPDeadline.load(runtime.records.get("mcp/call/" + op)[1])
        expiry = ticket.job.window(ticket.step)[3]
        interrupted = cancelled
        try:
            while True:
                if self.returning[0] == pid:
                    try:
                        runtime.processes.reattach_read(pid, op)
                    except ResidentCapacityFull:
                        pass
                    else:
                        ticket.job.reason = "Collecting the tool result"
                        if interrupted:
                            raise asyncio.CancelledError
                        if self.gate.clock() >= expiry:
                            raise TimeoutError("Tool result retained after objective expiry")
                        return
                # No new work or answer can be delivered without a worker.
                # A closing coordinator cannot depend on another driver draining.
                # Expiry forbids consuming the reply. If the current resident
                # can drain, still reacquire for cleanup before unwinding.
                expired = self.gate.clock() >= expiry or not deadline.remaining()
                if runtime.closing or self.gate.closing or (expired and not self._can_drain()):
                    if interrupted:
                        raise asyncio.CancelledError
                    raise TimeoutError("Worker unavailable for tool delivery")
                try:
                    await asyncio.sleep(0.01)
                except asyncio.CancelledError:
                    # Reacquire before unwinding a live application continuation.
                    interrupted = True
        finally:
            self.returning.remove(pid)
            self.waiting.pop(pid)
            self.gate.control.changed()
            self.gate.wake()

    def _can_drain(self):
        processes = self.gate.runtime.processes
        return any(not task.done() and pid not in self.waiting
                   for pid, task in processes.drivers.items())
