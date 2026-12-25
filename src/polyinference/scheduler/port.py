"""Optional, in-process policy port. Only the trusted host may attach a policy.

The existing OS coordinator lock is the outer lease. A manual policy can lose
its shorter lease without disturbing a physical handoff or its collector.
"""

from __future__ import annotations

import asyncio
import base64
import re
from dataclasses import dataclass
from datetime import datetime
from time import monotonic
from uuid import uuid4

from ..ports import RecordConflict
from ..primitives import canonical, digest

HEAD = "scheduler/control/head"
DECISION = "scheduler/control/decision/"
WAIT = "scheduler/control/wait/"
FEATURE = "runtime/process-control"


class LeaseEnded(RuntimeError):
    """The owner can no longer authorize a fresh process start."""


@dataclass(frozen=True)
class ManualPolicy:
    """Ask the coordinator to withhold new starts until a trusted caller decides."""

    name: str
    version: str = "1"
    lease_seconds: float = 30

    def __post_init__(self):
        if (not 0.1 <= self.lease_seconds <= 3600
                or not all(isinstance(x, str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,64}", x)
                           for x in (self.name, self.version))):
            raise ValueError("Choose a policy name, version and bounded lease duration")

    def order(self, ready):
        return [item.process_id for item in ready]


class ProcessControl:
    """Observe the current generation, or submit one conditional manual action."""

    def __init__(self, gate):
        self._gate = gate
        self._records = gate.records
        policy = gate.policy
        self.manual = isinstance(policy, ManualPolicy)
        identity = type(policy).__module__ + "." + type(policy).__qualname__
        contract = {"feature": FEATURE, "version": "1", "policy": identity,
                    "name": getattr(policy, "name", identity), "policy_version": getattr(policy, "version", "1")}
        saved = self._records.get(HEAD)
        if saved and saved[1]["contract"] != contract:
            raise ValueError("Use the pinned scheduling policy and version")
        previous = saved[1] if saved else {"contract": contract, "generation": 0, "state": "", "cursor": 0,
                                          "state_revision": 0}
        self._head = {**previous, "generation": previous["generation"] + 1}
        self._head_revision = (saved[0] if saved else 0) + 1
        self._records.compare_and_publish({HEAD: self._head_revision - 1}, {HEAD: self._head})
        self._revision = self._head["generation"] << 40
        self._session = uuid4().hex
        self._expiry = monotonic() + policy.lease_seconds if self.manual else None
        self._event = asyncio.Event()
        self.permitted = None

    def changed(self):
        self._revision += 1
        self._event.set()
        self._event = asyncio.Event()

    @property
    def expired(self):
        return self.manual and monotonic() >= self._expiry

    def _live(self):
        if self._gate.runtime.closing or self._gate.closing or self.expired:
            raise LeaseEnded("Process control lease ended")

    def _owner(self, generation, lease_id):
        self._live()
        if not self.manual or generation != self._head["generation"] or lease_id != self._session:
            raise PermissionError("Not the current manual policy owner")

    def renew(self, owner_generation, lease_id):
        self._owner(owner_generation, lease_id)
        self._expiry = monotonic() + self._gate.policy.lease_seconds
        return self._expiry

    def snapshot(self):
        """Read scoped demand only. Never include prompts, credentials or tool arguments."""
        self._live()
        gate = self._gate
        items = []
        at = gate.clock()
        for active, group in ((True, gate.active), (False, gate.waiting)):
            for pid, ticket in group.items():
                j = ticket.job
                earliest = j.window(ticket.step)[0]
                waiting = max((v for v in (earliest, ticket.retry_at) if v), default=None)
                items.append({
                    "pid": pid, "objective": j.id, "agent": j.agent, "step": ticket.step,
                    "priority": j.level, "sequence": j.sequence, "top_order": j.top_order,
                    "active": active, "started": ticket.started, "paused": j.paused,
                    "cancelled": j.cancelled, "replay": ticket.replay,
                    "eligible_seconds": ticket.earned(ticket.admitted if active else at),
                    "ready": not (active or gate.unavailable or j.paused or j.cancelled or (waiting and at < waiting)
                                  or ticket.expired(at)),
                    "not_before": waiting.isoformat() if waiting else None,
                    "deadline": ticket.deadline.isoformat(), "pool": ticket.pool, "reason": j.reason,
                    "preempt_requested": ticket.yield_requested,
                })
        return {"revision": self._revision, "generation": self._head["generation"],
                "contract": dict(self._head["contract"]), "lease_id": self._session if self.manual else None,
                "expires_monotonic": self._expiry, "cursor": self._head["cursor"],
                "state": base64.b64decode(self._head["state"]), "state_revision": self._head["state_revision"],
                "processes": items, "unavailable": gate.unavailable, "max_workers": gate.runtime.config.max_workers}

    async def watch(self, after_revision, until):
        """Wait for a change or a monotonic deadline. Resnapshot across a generation gap."""
        self._live()
        if after_revision >> 40 != self._head["generation"] or after_revision > self._revision:
            return "gap"
        if after_revision == self._revision:
            end = min(until, self._expiry) if self.manual else until
            try:
                await asyncio.wait_for(self._event.wait(), max(0, end - monotonic()))
            except asyncio.TimeoutError:
                self._live()
                return "timer"
        self._live()
        return "changed"

    def _state(self, expected_revision, state, state_revision):
        if expected_revision != self._revision or self._head["state_revision"] != state_revision:
            raise RecordConflict("Stale scheduling or policy state revision")
        if not isinstance(state, bytes) or len(state) > 65536:
            raise ValueError("Policy state must be bytes within 64 KiB")
        return {**self._head, "state_revision": state_revision + 1, "cursor": expected_revision,
                "state": base64.b64encode(state).decode("ascii")}

    def restore_wait(self, pid):
        if self.manual and (saved := self._records.get(WAIT + pid)) and saved[1]["not_before"]:
            return datetime.fromisoformat(saved[1]["not_before"])
        return None

    def _publish(self, head, receipt=None, *, wait=None):
        expected, updates = {HEAD: self._head_revision}, {HEAD: head}
        if wait:
            pid, not_before = wait
            key = WAIT + pid
            expected[key] = (self._records.get(key) or (0,))[0]
            updates[key] = {"not_before": not_before.isoformat() if not_before else None}
        self._records.compare_and_publish(expected, updates, receipt)
        self._head = head
        self._head_revision += 1
        self.changed()

    def checkpoint_state(self, *, expected_revision, owner_generation, lease_id, state, state_revision):
        self._owner(owner_generation, lease_id)
        self._publish(self._state(expected_revision, state, state_revision))
        return self._revision

    def decide(self, pid, action, decision_id, *, expected_revision, owner_generation, lease_id,
               state, state_revision, not_before=None, contender=None):
        """Commit a decision with its state. No application callback runs in this transaction."""
        self._owner(owner_generation, lease_id)
        if not isinstance(decision_id, str) or not 1 <= len(decision_id) <= 256:
            raise ValueError("Choose a bounded decision identity")
        if not isinstance(state, bytes) or len(state) > 65536:
            raise ValueError("Policy state must be bytes within 64 KiB")
        if not_before is not None and (action != "wait" or not isinstance(not_before, datetime)
                                       or not_before.utcoffset() is None):
            raise ValueError("Only wait accepts an offset-aware wake time")
        if action not in {"run", "wait", "preempt"} or (action == "preempt") != bool(contender):
            raise ValueError("Use run, wait or preempt with a contender")
        key = DECISION + digest(decision_id.encode())
        fingerprint = digest(canonical([pid, action, expected_revision, state_revision, digest(state),
                                        not_before.isoformat() if not_before else None, contender]))
        old = self._records.get(key)
        if old:
            if old[1]["fingerprint"] != fingerprint:
                raise RecordConflict("Policy decision identity was reused")
            return old[1]["receipt"]
        head = self._state(expected_revision, state, state_revision)
        gate = self._gate
        ticket = (gate.active if action == "preempt" else gate.waiting).get(pid)
        if not ticket or ticket.job.cancelled:
            raise RecordConflict("Process is no longer eligible for that decision")
        if action == "preempt":
            other = gate.waiting.get(contender)
            shared = other and ticket.pool and ticket.pool == other.pool
            ready = any(p["pid"] == contender and p["ready"] for p in self.snapshot()["processes"])
            if not ready or not ticket.started or not (shared or len(gate.active) >= gate.runtime.config.max_workers):
                raise RecordConflict("No competing process at this checkpoint")
        if action == "run":
            self.permitted = pid
            try:
                gate._select()
            finally:
                self.permitted = None
            if pid not in gate.active:
                return {"state": "blocked", "reason": ticket.job.reason}
        disposition = {"run": "admitted", "preempt": "pending", "wait": "deferred"}[action]
        receipt = {"decision_id": decision_id, "pid": pid, "state": disposition,
                   "state_revision": head["state_revision"]}
        try:
            self._owner(owner_generation, lease_id)
            self._publish(head, {key: {"fingerprint": fingerprint, "receipt": receipt}},
                          wait=(pid, not_before) if action == "wait" else None)
        except BaseException as exc:
            # A synchronous offer is still local. Its coroutine has not yet
            # resumed and may not start if persistence or lease validation failed.
            if action == "run":
                ticket.revoked = True
            gate.fail_policy(exc)
            raise
        if action == "wait":
            ticket.retry_at = not_before
            ticket.job.next_event = not_before
        if action == "preempt":
            ticket.yield_requested = True
        gate.wake()
        return receipt

    def permits_start(self, pid):
        ticket = self._gate.active.get(pid)
        permitted = bool(ticket and not self._gate.unavailable and not ticket.revoked
                         and not ticket.job.paused and not ticket.job.cancelled)
        # Check the lease last. Expiry during the guard must return the
        # unsent step to its owner instead of reporting invalid activation.
        self._live()
        return permitted
