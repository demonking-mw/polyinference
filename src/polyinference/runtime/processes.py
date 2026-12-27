"""One driver per durable process, status/wait and cooperative cancellation."""

from __future__ import annotations

import asyncio
import uuid

from ..os_config import BOUNDS
from ..primitives import now
from .lifecycle import pending_mcp_controls, settled


def request_resume(records, process_id=None, text=None, *, request_id=None):
    """Record an operator signal; the owning application supplies continuation policy."""
    if text is not None and (not isinstance(text, str) or len(text) > BOUNDS["resume_chars"]):
        raise ValueError(f"Steering instructions must be at most {BOUNDS['resume_chars']} characters")
    if request_id is not None and (not isinstance(request_id, str) or not 1 <= len(request_id) <= BOUNDS["request_id_chars"]):
        raise ValueError(f"Resume request ID must be a nonempty string of at most {BOUNDS['request_id_chars']} characters")
    from ..primitives import digest

    request_id = request_id if request_id is not None else uuid.uuid4().hex
    key = "resume-request/" + digest(request_id.encode())[7:]
    content = {"process_id": process_id, "text": (text or "").strip(), "request_id": request_id}
    previous = records.get(key)
    if previous:
        if any(previous[1].get(field) != value for field, value in content.items()):
            raise ValueError("Resume request ID was already used for different instructions")
        return key
    if process_id is None:
        if not any(body.get("state") in {"paused", "running", "ready"} for _, _, body in records.scan("process/")):
            raise ValueError("This execution has no paused process")
        control_key = "resume-control/run"
        control = records.get(control_key)
        records.compare_and_publish(
            {control_key: control[0] if control else 0},
            {control_key: {"resume_request_ref": key}},
            {key: {**content, "requested_at": now().isoformat()}},
        )
        return key
    if not isinstance(process_id, str):
        raise ValueError("Invalid process ID")
    process = records.get("process/" + process_id)
    if not process or process[1].get("state") != "paused":
        raise ValueError("Select a paused process to resume")
    control_key = "process-control/" + process_id
    control = records.get(control_key)
    if control and control[1].get("cancel_requested"):
        raise ValueError("A cancelled process cannot be resumed")
    # Acceptance records intent only. Preparation and dispatch still enforce
    # effect certainty before allowing any new execution.
    records.compare_and_publish(
        {"process/" + process_id: process[0], control_key: control[0] if control else 0},
        {control_key: {**(control[1] if control else {}), "resume_request_ref": key}},
        {key: {**content, "requested_at": now().isoformat()}},
    )
    return key


def request_cancel(records, process_id, reason):
    process = records.get("process/" + process_id)
    if not process:
        raise ValueError("Unknown process")
    if process[1].get("management", False):
        raise ValueError("Use the owning agent's control interface for management processes")
    if process[1]["state"] in {"completed", "cancelled"}:
        return
    key = "process-control/" + process_id
    prior = records.get(key)
    status_key = "process-status/" + process_id
    status = records.get(status_key)
    expected = {key: prior[0] if prior else 0}
    updates = {key: {"cancel_requested": True, "reason": reason, "requested_at": now().isoformat()}}
    if status:
        expected[status_key] = status[0]
        updates[status_key] = {
            **status[1],
            "revision": status[1]["revision"] + 1,
            "cancellation_requested": True,
        }
    records.compare_and_publish(expected, updates)


class ResidentCapacityFull(RuntimeError):
    """The process was registered but could not acquire residency."""


class Processes:
    def __init__(self, records, max_workers, policy=None):
        self.records, self.max_workers = records, max_workers
        self.policy = policy
        self.drivers = {}
        self.on_cancel = None
        self.start_guard = None
        self.read_waiter = None
        self.retry_waiter = False
        self._continuations = {}
        self._admitted_here = set()

    def register(self, spec, binding_ref, *, management=False, capabilities=()):
        from ..contracts import ProcessStatus

        if self.policy:
            self.policy.register(spec, binding_ref)

        key = "process/" + spec.process_id
        status = ProcessStatus(
            record_id="process-status/" + spec.process_id, revision=1,
            scope=spec.scope, created_at=now(), process_spec_ref=spec.record_id,
            state="ready", phase=spec.entry_point, owner_generation=1,
            binding_generation=1, binding_ref=binding_ref, wait=None,
            pending_operations=[], reservation_refs=[], permit_refs=[],
            continuation_ref=None, terminal_result_ref=None, cancellation_requested=False,
        )
        self.records.compare_and_publish(
            {key: 0, status.record_id: 0},
            {key: {"process_id": spec.process_id, "role": spec.role, "management": management,
                   "owner_generation": 1, "state": "ready", "spec_ref": spec.record_id,
                   "started_at": now().isoformat(),
                   "task_ref": spec.task_spec_ref,
                   "capabilities": list(capabilities)},
             status.record_id: status.model_dump(mode="json")},
            {spec.record_id: spec.model_dump(mode="json")},
        )

    def start(self, process_id, factory):
        existing = self.drivers.get(process_id)
        if existing and not existing.done():
            return existing
        if self.start_guard is not None and not self.start_guard(process_id):
            raise ValueError("No current process activation")
        process = self.records.get("process/" + process_id)
        if not process:
            raise ValueError("Unregistered process")
        if process[1]["state"] in {"completed", "failed", "cancelled", "paused"}:
            raise ValueError("Process is stopped; explicit recovery is required")
        self.admit(process_id)
        async def drive():
            try:
                key = "process/" + process_id
                current = self.records.get(key)
                self.records.compare_and_publish({key: current[0]}, {key: {**current[1], "state": "running"}})
                spec = self.records.get(process[1].get("spec_ref", ""))
                if spec and spec[1].get("limits"):
                    from datetime import datetime

                    deadline = datetime.fromisoformat(process[1].get("started_at", spec[1]["created_at"]).replace("Z", "+00:00")).timestamp()
                    cutoff = deadline + spec[1]["limits"]["max_wall_time_ms"] / 1000
                    inherited = self.records.get("process-account/" + process_id)
                    if inherited:
                        cutoff = min(cutoff, datetime.fromisoformat(inherited[1]["deadline"]).timestamp())
                    remaining = cutoff - now().timestamp()
                    track = self.read_waiter or self.retry_waiter
                    call = self._invoke(process_id, factory) if track else factory()
                    result = await asyncio.wait_for(call, max(0, remaining))
                else:
                    result = await factory()
                status = self.records.get("process-status/" + process_id)
                if status and status[1]["state"] not in {"completed", "cancelled", "failed", "paused"}:
                    control = self.records.get("process-control/" + process_id)
                    self.finish(process_id, state="cancelled" if control and control[1].get("cancel_requested") else "completed")
                elif status and status[1]["state"] in {"completed", "cancelled", "failed"}:
                    residency = self.records.get("process-residency/" + process_id)
                    if residency and residency[1]["state"] == "resident":
                        current = self.records.get("process/" + process_id)
                        self.finish(process_id, state=status[1]["state"],
                                    output_refs=current[1].get("output_refs", ()))
                return result
            except BaseException:
                status = self.records.get("process-status/" + process_id)
                if status and status[1]["state"] not in {"completed", "cancelled", "failed", "paused"}:
                    control = self.records.get("process-control/" + process_id)
                    state = "cancelled" if control and control[1].get("cancel_requested") else "paused"
                    try:
                        self.finish(process_id, state=state)
                    except ValueError:
                        self.finish(process_id, state="paused")
                raise

        self.drivers[process_id] = asyncio.create_task(drive(), name=process_id)
        return self.drivers[process_id]

    def finish(self, process_id, *, state="completed", output_refs=()):
        """Terminate an OS process; artifacts and even an empty result are valid."""
        if state not in {"completed", "cancelled", "failed", "paused"}:
            raise ValueError("Process finish requires a terminal or paused state")
        process_key, status_key = "process/" + process_id, "process-status/" + process_id
        process, status = self.records.get(process_key), self.records.get(status_key)
        if not process or not status:
            raise ValueError("Unknown process")
        unsettled = [body for _, _, body in self.records.scan("effect/")
                     if body["request"]["scope"].get("process_id") == process_id
                     and body["state"] in {"prepared", "submitting", "active", "uncertain"}]
        if state != "paused" and (unsettled or pending_mcp_controls(self.records, process_id)):
            raise ValueError("Process has unsettled effects")
        if state == "completed" and any(
            body.get("process_id") == process_id for _, _, body in self.records.scan("permit/")
        ):
            raise ValueError("Process still owns a resource permit")
        expected = {process_key: process[0], status_key: status[0]}
        updates = {
                process_key: {**process[1], "state": state,
                              "output_refs": [ref.model_dump(mode="json") if hasattr(ref, "model_dump") else ref
                                              for ref in output_refs]},
                status_key: {**status[1], "state": state, "revision": status[1]["revision"] + 1,
                             "last_progress_at": now().isoformat()},
            }
        residency = self.records.get("process-residency/" + process_id)
        if state != "paused" and residency:
            expected["process-residency/" + process_id] = residency[0]
            updates["process-residency/" + process_id] = {**residency[1], "state": "released"}
        self.records.compare_and_publish(expected, updates)

    def admit(self, process_id):
        self._admit(process_id)

    async def _invoke(self, process_id, factory):
        # wait_for can create its own task. Only the task executing the
        # continuation can prove it is blocked, not an arbitrary child task.
        self._continuations[process_id] = asyncio.current_task()
        try:
            return await factory()
        finally:
            self._continuations.pop(process_id, None)

    def owns_worker(self, process_id):
        return self._continuations.get(process_id) is asyncio.current_task()

    def handover_retry(self, request, result, owner):
        """Release the sole blocked driver's residency between settled model attempts."""
        pid = request.scope.process_id
        if (not self.retry_waiter or owner is None or self._continuations.get(pid) is not owner
                or owner.done() or owner is asyncio.current_task() or request.causal_parent_ref
                or result.state != "failed" or result.execution_termination != "confirmed_stopped"
                or result.effects != "known"
                or request.conflict_keys or request.resources or request.payload.kind != "model_query"):
            return False
        with self.records.transaction():
            def read(key):
                return (self.records.get(key) or (0, {}))[1]

            key = "process-residency/" + pid
            prior = self.records.get(key)
            process = read("process/" + pid)
            status = read("process-status/" + pid)
            spec = read(process["spec_ref"])
            effect = read("effect/" + result.operation_id)
            if (not prior or prior[1]["state"] != "resident" or process["state"] != "running"
                    or process["management"] or process["owner_generation"] != request.owner_generation
                    or status["owner_generation"] != request.owner_generation or status["state"] != "ready"
                    or status.get("cleanup_state") == "uncertain" or status.get("cancellation_requested")
                    or status["pending_operations"] or status["permit_refs"] or status["reservation_refs"]
                    or spec["parent_process_id"] or spec["workspace_id"] or spec["schedule"]["conflict_keys"]
                    or spec["resume_strategy"] == "native_session" or read("process-parked/" + pid)
                    or read("process-control/" + pid).get("cancel_requested")
                    or not settled(effect) or effect["request"]["scope"]["process_id"] != pid
                    or effect["request"]["owner_generation"] != request.owner_generation
                    or effect["request"]["payload"]["kind"] != "model_query"
                    or effect["result"] != result.model_dump(mode="json")
                    or pending_mcp_controls(self.records, pid)
                    or any(row.get("process_id") == pid for _, _, row in self.records.scan("permit/"))
                    or any(row.get("process_id") == pid and row.get("state") in {"waiting", "held"}
                           for _, _, row in self.records.scan("reservation/"))
                    or any(row["request"]["scope"].get("process_id") == pid and not settled(row)
                           for _, _, row in self.records.scan("effect/"))
                    or any(read(hold).get("process_id") == pid
                           for _, _, pool in self.records.scan("mcp/pool/") for hold in pool["holds"])):
                return False
            self.records.compare_and_publish({key: prior[0]}, {key: {
                **prior[1], "state": "awaiting_retry", "operation_id": result.operation_id,
                "owner_generation": request.owner_generation}})
        return True

    def reattach_retry(self, pid, operation_id, owner):
        if owner is None or self._continuations.get(pid) is not owner or owner.done():
            raise ValueError("Retry continuation no longer owns this process")
        self._admit(pid, retry_operation=operation_id)

    def handover_read(self, request, task):
        """Relinquish one resident worker only while its sole read is with the broker."""
        pid, op = request.scope.process_id, request.operation_id
        if (self.read_waiter is None or task is None or self._continuations.get(pid) is not task
                or task.done() or task is asyncio.current_task()
                or request.causal_parent_ref or request.conflict_keys or request.resources
                or request.payload.kind != "capability_call" or request.payload.effect_class != "read"
                or request.payload.workspace_id or request.payload.model_call_id):
            return False
        expected = {}

        def read(key):
            version, body = self.records.get(key) or (0, {})
            expected[key] = version
            return body

        process = read("process/" + pid)
        status = read("process-status/" + pid)
        spec = read(process["spec_ref"])
        control = read("process-control/" + pid)
        effect = read("effect/" + op)
        call = read("mcp/call/" + op)
        binding = read("mcp/binding/" + pid)
        key = "process-residency/" + pid
        resident = read(key)
        alias = request.payload.capability_id
        if (resident.get("state") != "resident" or process["management"] or process["state"] != "running"
                or process["owner_generation"] != request.owner_generation or process["capabilities"] != [alias]
                or spec["parent_process_id"] or spec["workspace_id"] or spec["resume_strategy"] == "native_session"
                or spec["schedule"]["conflict_keys"] or read("process-parked/" + pid)
                or status.get("state") != "waiting" or status["pending_operations"] != [op]
                or status["owner_generation"] != request.owner_generation
                or status["permit_refs"] or status["reservation_refs"] or control.get("cancel_requested")
                or control.get("mcp_eligible", True) is False or read("mcp/cancel/" + op)
                or effect.get("state") != "submitting" or effect["fingerprint"] != request.intent_digest
                or call.get("state") != "dispatch_intent" or call["alias"] != alias or call["external_write_key"]
                or call["operation_id"] != op or call["intent_fingerprint"] != request.intent_digest
                or binding.get("workspace_id") or binding.get("invocation") != call["invocation"]
                or request.extensions.get("mcp/invocation") != call["invocation"]
                or call["process_id"] != pid or call["owner_generation"] != request.owner_generation
                or read("mcp/pool/" + call["pool"])["holds"].get("mcp/call/" + op) != "tool"
                or pending_mcp_controls(self.records, pid)
                or any(row.get("process_id") == pid for _, _, row in self.records.scan("permit/"))
                or any(row.get("process_id") == pid and row.get("state") in {"waiting", "held"}
                       for _, _, row in self.records.scan("reservation/"))
                or any(body["request"]["scope"].get("process_id") == pid and not settled(body)
                       for name, _, body in self.records.scan("effect/") if name != "effect/" + op)):
            return False
        self.records.compare_and_publish(expected, {key: {
            **resident, "state": "awaiting_mcp", "operation_id": op, "owner_generation": request.owner_generation,
        }})
        return True

    def reattach_read(self, process_id, operation_id):
        if not self.owns_worker(process_id):
            raise ValueError("Only the waiting continuation may reattach")
        self._admit(process_id, read_operation=operation_id)

    def _admit(self, process_id, *, read_operation=None, retry_operation=None):
        process = self.records.get("process/" + process_id)
        if not process:
            raise ValueError("Unknown process")
        if process[1].get("management", False):
            return
        key = "process-residency/" + process_id
        prior = self.records.get(key)
        if prior and prior[1]["state"] == "awaiting_retry":
            op = prior[1]["operation_id"]
            receipt = (self.records.get("effect/" + op) or (0, {}))[1]
            if (prior[1]["owner_generation"] != process[1]["owner_generation"]
                    or not settled(receipt) or receipt["request"]["scope"]["process_id"] != process_id
                    or receipt["request"]["owner_generation"] != prior[1]["owner_generation"]
                    or receipt["result"]["state"] != "failed"
                    or (retry_operation is not None and retry_operation != op)
                    or (retry_operation is None and process_id in self._continuations)):
                raise ValueError("Waiting retry owner changed")
        elif retry_operation is not None:
            raise ValueError("No matching retry wait")
        if prior and prior[1]["state"] == "awaiting_mcp":
            op = prior[1]["operation_id"]
            if (prior[1]["owner_generation"] != process[1]["owner_generation"]
                    or (read_operation is not None and read_operation != op)):
                raise ValueError("Waiting read owner changed")
            if read_operation is None and (process_id in self._continuations
                    or not settled(self.records.get("effect/" + op)[1])):
                raise ValueError("MCP read is still awaiting settlement")
        elif read_operation is not None:
            raise ValueError("No matching MCP read wait")
        if prior and prior[1]["state"] == "resident":
            self._admitted_here.add(process_id)
            return
        residents = sum(row["state"] == "resident"
                        for _, _, row in self.records.scan("process-residency/"))
        if residents >= self.max_workers:
            raise ResidentCapacityFull("Resident worker capacity is full; explicit safe hibernation is required")
        self.records.compare_and_publish(
            {key: prior[0] if prior else 0},
            {key: {"state": "resident", "generation": (prior[1]["generation"] if prior else 0) + 1}},
        )
        self._admitted_here.add(process_id)

    def release_orphan(self, process_id, *, prepared=None):
        """Return a dead coordinator's worker, retaining the exact resumable process."""
        if (not self.records.coordinator or process_id in self._admitted_here
                or process_id in self.drivers or process_id in self._continuations):
            return False
        with self.records.transaction():
            def read(key):
                return (self.records.get(key) or (0, {}))[1]

            process = read("process/" + process_id)
            status = read("process-status/" + process_id)
            key = "process-residency/" + process_id
            prior = self.records.get(key)
            # An inherited, unsent intent can wait without a worker. Leave
            # the process, pending operation and all accounting untouched.
            pending = None
            if prepared is not None:
                pending = prepared.operation_id
                effect = read("effect/" + pending)
                call = read("mcp/call/" + pending)
                if (prepared.scope.process_id != process_id or prepared.causal_parent_ref
                        or prepared.owner_generation != process.get("owner_generation")
                        or process.get("state") != "running" or effect.get("state") != "prepared"
                        or effect.get("result") or effect.get("delivery_result")
                        or effect.get("request") != prepared.model_dump(mode="json")
                        or effect.get("fingerprint") != prepared.intent_digest
                        or (call and (call.get("state") != "queued" or call.get("sent_at")))
                        or (prepared.extensions.get("mcp/invocation") and not call)
                        or self.records.get("mcp/cancel/" + pending)):
                    return False
            if (not prior or prior[1]["state"] != "resident" or not status
                    or process.get("state") not in {"ready", "running"} or process["management"]
                    or (status.get("state") not in {"ready", "running"}
                        and not (pending and status.get("state") == "waiting"))
                    or status["owner_generation"] != process["owner_generation"]
                    or status.get("cleanup_state") == "uncertain" or status.get("cancellation_requested")
                    or (status["pending_operations"] and (not pending or status["pending_operations"] != [pending]))
                    or status["permit_refs"] or status["reservation_refs"]
                    or self.records.get("process-control/" + process_id)
                    or self.records.get("process-parked/" + process_id)
                    or pending_mcp_controls(self.records, process_id)
                    or any(row.get("process_id") == process_id for _, _, row in self.records.scan("permit/"))
                    or any(row.get("process_id") == process_id and row.get("state") in {"waiting", "held"}
                           for _, _, row in self.records.scan("reservation/"))
                    or any(row["request"]["scope"].get("process_id") == process_id and not settled(row)
                           and (not pending or name != "effect/" + pending)
                           for name, _, row in self.records.scan("effect/"))
                    or any(read(owner).get("process_id") == process_id
                           for _, _, pool in self.records.scan("mcp/pool/") for owner in pool["holds"])):
                return False
            self.records.compare_and_publish({key: prior[0]}, {key: {**prior[1], "state": "released"}})
        return True

    def hibernate(self, process_id):
        process = self.records.get("process/" + process_id)
        if not process or process[1]["state"] != "paused":
            raise ValueError("Only a paused process can hibernate")
        driver = self.drivers.get(process_id)
        if driver and not driver.done() and not self.records.get("process-parked/" + process_id):
            raise ValueError("Active driver must settle or be explicitly fenced before hibernation")
        if any(row["request"]["scope"].get("process_id") == process_id
               and not settled(row)
               for _, _, row in self.records.scan("effect/")):
            raise ValueError("Hibernation requires settled effects")
        if pending_mcp_controls(self.records, process_id):
            raise ValueError("Hibernation requires settled MCP control exchanges")
        if any(row.get("process_id") == process_id for _, _, row in self.records.scan("permit/")):
            raise ValueError("Hibernation requires released resource permits")
        if any(row.get("process_id") == process_id and row.get("state") in {"waiting", "held"}
               for _, _, row in self.records.scan("reservation/")):
            raise ValueError("Hibernation requires settled physical reservations")
        key = "process-residency/" + process_id
        prior = self.records.get(key)
        if prior and prior[1]["state"] == "hibernated":
            return
        self.records.compare_and_publish(
            {"process/" + process_id: process[0], key: prior[0] if prior else 0},
            {key: {"state": "hibernated", "generation": prior[1]["generation"] if prior else 0,
                   "continuation_ref": self.status(process_id).get("continuation_ref")}},
        )

    def status(self, process_id):
        status = self.records.get("process-status/" + process_id)
        if not status:
            raise ValueError("Unknown process")
        return status[1]

    def cancel(self, process_id, reason="operator cancellation"):
        request_cancel(self.records, process_id, reason)
        if self.on_cancel:
            self.on_cancel(process_id)

    async def wait(self, process_id, timeout=None):
        async def terminal():
            while True:
                self.records.changed.clear()
                value = self.status(process_id)
                if value["state"] in {"completed", "cancelled", "failed", "paused"}:
                    return value
                await self.records.changed.wait()

        return await asyncio.wait_for(terminal(), timeout)

    async def close(self):
        tasks = [task for task in self.drivers.values() if not task.done()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
