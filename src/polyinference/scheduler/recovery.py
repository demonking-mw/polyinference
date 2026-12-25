"""Narrow a retained MCP hold only when the OS journal proves independence."""

import json
import sqlite3

from ..contracts import AgentJob, CapabilityCall, ModelQuery, OperationRequest
from ..primitives import canonical, digest, operation_fingerprint
from ..runtime.mcp_deadline import MCPDeadline
from ..runtime.storage import Records


class _HoldWatch:
    """Disposable hint for queue polling. Never used by the OS dispatch guard.

    Track only the names of changed records on this coordinator's connection.
    SQLite rolls the hints back with their writes, even within a savepoint.
    A different writer, unavailable TEMP storage or any unresolved key falls
    back to the complete recovery checks.
    """

    def __init__(self, records):
        self.db = db = records.db
        with records.transaction():
            self.version = db.execute("PRAGMA main.data_version").fetchone()
            db.execute("CREATE TEMP TABLE IF NOT EXISTS scheduler_dirty(key TEXT PRIMARY KEY) WITHOUT ROWID")
            for action in ("INSERT", "UPDATE"):
                db.execute(f"""
                    CREATE TEMP TRIGGER IF NOT EXISTS scheduler_watch_{action} AFTER {action} ON main.records
                    WHEN NEW.key GLOB 'effect/*' OR NEW.key GLOB 'mcp/control/*' OR NEW.key GLOB 'mcp/call/*'
                    BEGIN
                        INSERT INTO scheduler_dirty SELECT NEW.key
                        WHERE NOT EXISTS (SELECT 1 FROM scheduler_dirty WHERE key=NEW.key);
                    END""")
            db.execute("DELETE FROM scheduler_dirty")
            for prefix in ("effect/", "mcp/control/", "mcp/call/"):
                for key, _, row in records.scan(prefix):
                    if row.get("state") in (None, "uncertain"):
                        db.execute("INSERT INTO scheduler_dirty VALUES (?)", (key,))
            self.temp_version = db.execute("PRAGMA temp.schema_version").fetchone()

    def intact(self):
        # A missing trigger can leave an apparently empty dirty set.
        return self.db.execute("PRAGMA temp.schema_version").fetchone() == self.temp_version

    def detach(self):
        # A surviving trigger would make journal writes fail if its target
        # table disappeared. Only touch this connection's temporary objects.
        for action in ("INSERT", "UPDATE"):
            self.db.execute(f"DROP TRIGGER IF EXISTS temp.scheduler_watch_{action}")
        self.db.execute("DROP TABLE IF EXISTS temp.scheduler_dirty")

    def clear(self):
        if self.db.execute("PRAGMA main.data_version").fetchone() != self.version:
            return False
        changed = False
        for body, in self.db.execute("""
                SELECT body FROM temp.scheduler_dirty LEFT JOIN main.records USING(key)"""):
            if body is None or json.loads(body).get("state") in (None, "uncertain"):
                return False
            changed = True
        if changed:
            self.db.execute("DELETE FROM temp.scheduler_dirty")
        return True


class Recovery:
    def __init__(self, runtime, *, unavailable=None, active_ticket=None):
        self.runtime = runtime
        self.unavailable = unavailable
        self.active_ticket = active_ticket
        self.records = runtime.records
        self.broker = getattr(runtime, "mcp", None)
        self._queue_hold = False
        if self.broker:
            runtime.dispatch_guard = self
        self._watch = None
        if type(self.records) is Records and self.records.coordinator and not self.records.pending_owner:
            from ..runtime.kernel import KernelRuntime

            if (type(runtime) is KernelRuntime and not self.records.db.in_transaction
                    and self.records.get("runtime/config")):
                try:
                    self._watch = _HoldWatch(self.records)
                except sqlite3.Error:
                    pass

    def _clear(self):
        if (self._queue_hold or self._watch is None or self.runtime.dispatch_guard not in (None, self)
                or "dispatch_blocked" in vars(self.runtime) or "uncertain" in vars(self.runtime)
                or self.broker is not self.runtime.mcp or (self.broker and "control_holds" in vars(self.broker))):
            return False
        watch = self._watch
        try:
            if watch.intact():
                return watch.clear()
        except sqlite3.Error:
            pass
        self._watch = None
        try:
            watch.detach()
            if watch.db.in_transaction:
                # A rollback can restore the triggers. Recheck after commit.
                self._watch = watch
        except sqlite3.Error:
            pass
        return False

    def barrier(self):
        """A global hold at this poll. Dispatch itself always rechecks the OS."""
        return not self._clear() and self.runtime.dispatch_blocked()

    def restore_workers(self):
        """Check only prior activations owned by this managed coordinator."""
        if self.broker:
            # Batch drivers can reattach to a resident process without a
            # workspace restore pass. A queue with unproven ownership cannot
            # safely promise independent capacity, even to another job.
            for key, _, row in self.records.scan("mcp/call/"):
                if row["state"] == "queued" and not self._inherited_ticket(key):
                    self._queue_hold = True
                    break
        for key, _, row in self.records.scan("process-residency/"):
            if row["state"] != "resident":
                continue
            pid = key.removeprefix("process-residency/")
            if not self.records.get("scheduler/ready/" + pid):
                continue
            facts = self.runtime.settlement(pid)
            if not facts["pending_operations"] and not facts["permit_refs"]:
                self.runtime.processes.release_orphan(pid)
            elif request := self.prepared_action({pid}):
                self.runtime.processes.release_orphan(pid, prepared=request)

    def _read(self, key):
        saved = self.records.get(key)
        return saved[1] if saved else {}

    def _inherited_ticket(self, key):
        op = key.removeprefix("mcp/call/")
        effect = self._read("effect/" + op)
        try:
            request = OperationRequest.model_validate(effect["request"])
            pid = request.scope.process_id
            if not self.records.get("scheduler/ready/" + pid):
                return True  # A legacy driver has its own recovery rules.
            invocation = request.extensions["mcp/invocation"]
            return (effect["state"] == "prepared" and not effect.get("result") and not effect.get("delivery_result")
                    and isinstance(request.payload, CapabilityCall) and not request.causal_parent_ref
                    and request.operation_id == op and request.owner_generation == self._read("process/" + pid)["owner_generation"]
                    and operation_fingerprint(request) == request.intent_digest == effect["fingerprint"]
                    and self._queued_tool(request, invocation))
        except (KeyError, TypeError, ValueError):
            return False

    def _queued_tool(self, request, invocation):
        """Require a matching, unsent broker ticket before inheriting its driver."""
        broker = self.broker
        alias = request.payload.capability_id
        if not broker or not broker.has(alias):
            return False
        scope, op = request.scope, request.operation_id
        pid = scope.process_id
        tool = broker.config.tools[alias]
        profile = broker.config.servers[tool.server]
        key = "mcp/call/" + op
        call = self._read(key)
        if (call.get("state") != "queued" or call.get("delivery") != "pending" or call.get("sent_at")
                or call.get("operation_id") != op or call.get("process_id") != pid
                or call.get("owner_generation") != request.owner_generation or call.get("invocation") != invocation
                or call.get("alias") != alias or call.get("intent_fingerprint") != request.intent_digest
                or call.get("account") != request.budget_account_ref or call.get("resource_account") != self.runtime.account(pid)
                or call.get("profile_digest") != broker.profiles[tool.server][2]
                or (call.get("server"), call.get("pool"), call.get("principal")) != (tool.server, profile.pool, profile.principal)
                or call.get("send_window") != self.send_window(pid) or call.get("deadline") != request.deadline.isoformat()
                or tool.effect_class != request.payload.effect_class
                or self.records.get("mcp/cancel/" + op) or key in broker.ready_drivers
                or key not in self._read("mcp/pool/" + profile.pool).get("queue", ())):
            return False
        if tool.effect_class != "external_write":
            return call.get("external_write_key") is None
        # Read-only verification of the broker's v1 idempotency identity.
        # Never repair a mismatched key or give this call a new ticket.
        return call.get("external_write_key") == digest(canonical([
            "mcp-write/1", broker.namespace, scope.tenant_id, scope.project_id, scope.run_id, invocation,
            pid, request.logical_step_id, profile.principal, alias,
        ]))[7:]

    def prepared_action(self, owners):
        """Find one inherited, unsent action among a serial graph's processes.

        The OS can reclaim the worker. An unsent intent remains pending,
        retaining its original owner and requiring a fresh admission.
        """
        pending = None
        for pid in owners:
            process = self._read("process/" + pid)
            status = self._read("process-status/" + pid)
            residency = self._read("process-residency/" + pid)
            facts = self.runtime.settlement(pid)
            if (pid in self.runtime.processes.drivers or self.records.get("process-control/" + pid)
                    or self.records.get("process-parked/" + pid) or facts["permit_refs"]
                    or status.get("cleanup_state") == "uncertain" or status.get("cancellation_requested")
                    or status.get("permit_refs") or status.get("reservation_refs")):
                return None
            if (process.get("state") == status.get("state") == "completed"
                    and residency.get("state") == "released" and not facts["pending_operations"]):
                continue
            if (pending or process.get("state") != "running" or residency.get("state") not in {"resident", "released"}
                    or status.get("state") not in {"ready", "waiting", "running"}
                    or len(facts["pending_operations"]) != 1 or not self.records.get("scheduler/ready/" + pid)):
                return None
            op, = facts["pending_operations"]
            effect = self._read("effect/" + op)
            if (effect.get("state") != "prepared" or effect.get("result") or effect.get("delivery_result")
                    or status.get("pending_operations") not in ([], [op]) or op in self.runtime.inflight
                    or self.records.get("scheduler/routing/attempt/" + op)):
                return None
            request = OperationRequest.model_validate(effect["request"])
            if (request.scope.process_id != pid or request.operation_id != op or request.causal_parent_ref
                    or request.owner_generation != process["owner_generation"]
                    or request.owner_generation != status["owner_generation"]
                    or effect["fingerprint"] != request.intent_digest or operation_fingerprint(request) != request.intent_digest):
                return None
            if isinstance(request.payload, CapabilityCall) and (invocation := request.extensions.get("mcp/invocation")):
                if not self._queued_tool(request, invocation):
                    return None
            elif not (isinstance(request.payload, (ModelQuery, AgentJob))
                      or isinstance(request.payload, CapabilityCall) and request.payload.effect_class == "read"):
                return None
            pending = request
        if any(row.get("process_id") in owners and row["state"] in {"held", "waiting"}
               for _, _, row in self.records.scan("reservation/")):
            return None
        if any(self._read(key).get("process_id") in owners
               for _, _, pool in self.records.scan("mcp/pool/") for key in pool["holds"]):
            return None
        return pending

    def bind(self, pid, objective, agent, stop, *, immutable=None, send_clock=None):
        if not self.broker:
            return
        key = "scheduler/scope/" + pid
        scope = self._read(key)
        if not scope:
            window = send_clock.clip(stop) if send_clock else MCPDeadline.start(stop)
            scope = {"objective": objective, "agent": agent, "send_window": window.fields()}
            if immutable is None:
                self.records.put_once(key, scope)
            else:
                immutable[key] = scope
        elif (scope["objective"], scope["agent"], MCPDeadline.load(scope["send_window"]).cutoff) != (
                objective, agent, stop):
            raise ValueError("Changed scheduler process ownership or send deadline")

    def send_window(self, pid):
        return self._read("scheduler/scope/" + pid).get("send_window")

    def _scope(self, pid):
        scope = self._read("scheduler/scope/" + pid)
        if not scope.get("objective") or not scope.get("agent"):
            return None
        process = self._read("process/" + pid)
        if process:
            spec = self._read(process["spec_ref"])
            if (not spec or spec.get("parent_process_id") or spec.get("workspace_id")
                    or spec["schedule"]["conflict_keys"] or spec["schedule"]["prerequisites"]
                    or spec["extensions"].get("mcp/invocation", scope["objective"]) != scope["objective"]):
                return None
        return scope

    def _owner(self, op, call):
        # Unknown termination retains the physical slot. Unknown effects of
        # a write retain its principal permit even after a matched error reply.
        from ..runtime.mcp import call_key, conflict_key, pool_key

        pid = call["process_id"]
        scope = self._scope(pid)
        request = self.broker._request(op)
        payload = request.payload
        tool = self.broker.config.tools[call["alias"]]
        profile = self.broker.config.servers[tool.server]
        session = self._read("mcp/session/" + call["session_generation"])
        if (not scope or scope["objective"] != call["invocation"] or scope["send_window"] != call.get("send_window")
                or not isinstance(payload, CapabilityCall) or payload.workspace_id or request.causal_parent_ref
                or request.conflict_keys or request.operation_id != op or request.scope.process_id != pid
                or operation_fingerprint(request) != request.intent_digest
                or request.intent_digest != call["intent_fingerprint"] or request.owner_generation != call["owner_generation"]
                or call["owner_generation"] != self._read("process/" + pid)["owner_generation"]
                or request.extensions.get("mcp/invocation") != call["invocation"]
                or (payload.capability_id, payload.effect_class) != (call["alias"], tool.effect_class)
                or self.broker._write_ownership(call) is not None
                or (call["server"], call["pool"], call["principal"]) != (tool.server, profile.pool, profile.principal)
                or call["profile_digest"] != self.broker.profiles[tool.server][2]
                or call["resource_account"] != self.runtime.account(pid)
                or session.get("invocation") != call["invocation"] or session.get("server") != tool.server
                or session.get("coordinator_generation") != call["coordinator_generation"]):
            return None
        if call["execution_termination"] == "unknown":
            if self._read(pool_key(profile.pool))["holds"].get(call_key(op)) != "tool":
                return None
        if tool.effect_class == "external_write":
            permit = self._read(conflict_key(profile.principal))
            if (not call["external_write_key"] or call["effects"] != "unknown"
                    or (permit.get("operation_id"), permit.get("process_id")) != (op, pid)):
                return None
        elif call["execution_termination"] != "unknown":
            return None
        return scope

    def _holds(self):
        if self._queue_hold:
            return None
        if not self.broker:
            return []
        if self.broker.control_holds():
            return None
        uncertain = set(self.runtime.uncertain())
        holds = []
        try:
            for key, _, call in self.records.scan("mcp/call/"):
                if call["state"] != "uncertain":
                    continue
                op = call["operation_id"]
                if key != "mcp/call/" + op or op not in uncertain:
                    return None
                scope = self._owner(op, call)
                if not scope:
                    return None
                holds.append((scope, call))
                uncertain.remove(op)
        except (KeyError, ValueError, TypeError):
            return None
        return None if uncertain else holds

    def workers_held(self):
        """A scoped MCP hold may still occupy the last resident worker."""
        if self._clear():
            return False
        owners = set()
        for operation in self.runtime.uncertain():
            effect = self._read("effect/" + operation)
            pid = effect["request"]["scope"]["process_id"]
            if self._read("process-residency/" + pid).get("state") == "resident":
                owners.add(pid)
        return len(owners) >= self.runtime.config.max_workers

    def conflicts(self):
        """Capture one synchronous policy pass. Kernel checks always read live records."""
        holds = [] if self._clear() else self._holds()
        return lambda pid, pool=None: self._conflict(holds, pid, pool)

    def _conflict(self, holds, pid, pool):
        if not holds:
            return holds is None
        scope = self._scope(pid)
        if not scope:
            return True
        pools, principals = {pool}, set()
        for name in self._read("process/" + pid).get("capabilities", []):
            tool = self.broker.config.tools.get(name)
            if not tool or self.broker._write_ownership({"alias": name}) is not None:
                return True
            profile = self.broker.config.servers[tool.server]
            pools.add(profile.pool)
            principals.add(profile.principal)
        return any(scope["objective"] == owner["objective"] or scope["agent"] == owner["agent"]
                   or self.runtime.account(pid) == row["resource_account"]
                   or row["pool"] in pools or row["principal"] in principals for owner, row in holds)

    def blocked(self, request=None):
        # A capability can be queued at the broker or still discovering its
        # catalog after the step was granted. Check again before a new call.
        # An existing response or reconciliation uses its original evidence.
        if request and isinstance(request.payload, CapabilityCall):
            if self.unavailable and self.unavailable():
                return True
            # Only the current activation can withdraw its pending handoff.
            # A pause applies at the next checkpoint and keeps this step intact.
            ticket = self.active_ticket and self.active_ticket(request.scope.process_id)
            if ticket and ticket.job.cancelled:
                return True
        if request and self._read("process-residency/" + request.scope.process_id).get("state") == "awaiting_mcp":
            return True
        holds = self._holds()
        if not holds or request is None:
            return holds is None
        pid = request.scope.process_id
        if (request.causal_parent_ref or request.conflict_keys or request.extensions.get("polyinference/workspace-view")
                or self._conflict(holds, pid, None)):
            return True
        payload = request.payload
        if isinstance(payload, ModelQuery):
            return bool(payload.session_ref or payload.capability_requirements)
        if isinstance(payload, AgentJob):
            return bool(payload.session_ref or payload.allowed_capabilities or payload.workspace_id != "none")
        if isinstance(payload, CapabilityCall):
            return (bool(payload.workspace_id) or not self.broker.has(payload.capability_id)
                    or payload.capability_id not in self._read("process/" + pid)["capabilities"]
                    or request.extensions.get("mcp/invocation") != self._scope(pid)["objective"])
        return True
