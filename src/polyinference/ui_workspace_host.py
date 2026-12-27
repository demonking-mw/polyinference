"""Drive independently accepted workspace turns on one resident OS kernel."""

import asyncio
import json
import logging
import threading
from concurrent.futures import Future
from datetime import datetime
from importlib.util import find_spec

from .chatgpt_search import ALIAS as CHATGPT_SEARCH
from .chatgpt_search import enrollment_path, install
from .config import RuntimeConfig
from .general_agents.graphs import SimpleDecisionError
from .general_agents.os_v1 import (
    ModelOutputLimit,
    V1AgentIO,
    _invoke,
    _search_selection,
    program_ref,
    validate_v1_input,
)
from .primitives import canonical, digest, now
from .runtime.kernel import KernelRuntime
from .runtime.processes import ResidentCapacityFull
from .ui_workspace_store import WorkspaceRequestError, WorkspaceStore

log = logging.getLogger(__name__)
OPEN = {"queued", "claimed", "running"}


def role_alias(role, binding):
    return f"workspace.{role}.{binding}"


def install_workspace_search(runtime):
    if runtime.config.web_search_provider == "chatgpt":
        try:
            return install(runtime, enrollment_path(runtime.config), recovery=True)
        except FileNotFoundError:
            # A workspace can be opened before Search enrollment.
            return None


def completed_request(key, value, find_record):
    if key.startswith("mcp/completion/"):
        return value.get("process_id"), key
    if not key.startswith(("effect/", "inference-attempt/")):
        return None
    request = value.get("request", {})
    result = value.get("result") or {}
    if result.get("execution_termination") != "confirmed_stopped" or result.get("effects") == "unknown":
        return None
    kind = request.get("payload", {}).get("kind")
    operation = request.get("operation_id")
    process_id = request.get("scope", {}).get("process_id")
    if not process_id or not operation:
        return None
    if kind in {"model_query", "agent_job"}:
        if key.startswith("effect/") and find_record(f"inference-attempt/{operation}/0"):
            return None  # The physical attempts, not their combined result, own this count.
        attempted = result.get("extensions", {}).get("polyinference/attempted-backend", {})
        if attempted.get("submitted") or result.get("actual_backend"):
            return process_id, "inference/" + operation
    elif kind == "capability_call" and result.get("started_at") and find_record("mcp/call/" + operation):
        return process_id, "mcp/" + operation
    return None


class WorkspaceHost:
    managed = False
    io_factory = V1AgentIO

    @staticmethod
    async def invoke(io):
        return await _invoke(io)

    def __init__(self, workspace):
        self.workspace = workspace
        self.directory = workspace.root / "shared-v2"
        self.config_path = self.directory / "effective-config.json"
        self.state_path = self.directory / "state"
        self.tasks = {}
        # Direct mode has no dispatcher. Track only current slot owners
        # from the same committed events used for the request counters.
        self.held_slots = {}
        self.runtime = None
        self.error = None
        self.search_egress = None
        self.config = workspace.config
        self.stopping = False
        self.dispatch_blocked = False
        self.ready = Future()
        self.thread = threading.Thread(target=lambda: asyncio.run(self._serve()), name="workspace-coordinator")
        self.thread.start()
        try:
            self.ready.result()
        except BaseException:
            self.thread.join()
            raise

    async def _serve(self):
        self.loop = asyncio.get_running_loop()
        self.wake = asyncio.Event()
        self.capacity_changed = asyncio.Event()
        try:
            self.store = WorkspaceStore(self.workspace.root, self.config.tuning.sqlite_timeout_seconds)
        except Exception as exc:
            self.ready.set_exception(exc)
            return
        try:
            self.workspace.runs.update((row["id"], self._view(row)) for row in self.store.turns())
            for invocation_id, count in self.store.counts().items():
                self.workspace.runs[invocation_id]["completed_requests"] = count
            try:
                await self._open()
                self._restore()
                self._project_requests()
            except Exception:
                log.exception("Could not open the original workspace journal")
                self.error = "Workspace journal unavailable. Reopen with its original configuration and source."
            self.ready.set_result(None)
            while not self.stopping:
                self.wake.clear()
                try:
                    if not self.error:
                        self._pump()
                except Exception:
                    log.exception("Workspace admission suspended")
                    self.error = "Could not persist or inspect workspace execution"
                try:
                    await asyncio.wait_for(self.wake.wait(), 0.25)
                except asyncio.TimeoutError:
                    pass
            await self._drain()
        finally:
            if not self.ready.done():
                self.ready.set_exception(RuntimeError("Workspace coordinator exited during startup"))
            try:
                if self.runtime:
                    await self.runtime.close()
            finally:
                self.store.db.close()

    async def _drain(self):
        # Each admitted turn keeps its original cutoff, including time spent queued.
        timers = []
        try:
            for invocation_id, task in self.tasks.items():
                row = self.workspace.runs[invocation_id]
                if row["status"] == "claimed":
                    task.cancel()  # No process started. Restore the turn on reopen.
                    continue
                remaining = (datetime.fromisoformat(row["cutoff"]) - now()).total_seconds()
                timers.append(self.loop.call_later(max(0, remaining), task.cancel))
            await asyncio.gather(*self.tasks.values(), return_exceptions=True)
        finally:
            for timer in timers:
                timer.cancel()

    def force_stop(self):
        def cancel_active():
            for task in self.tasks.values():
                task.cancel()

        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(cancel_active)

    async def _open(self):
        from .ui_workspace import write_json

        self.directory.mkdir(mode=0o700, exist_ok=True)
        roles = dict(self.config.role_bindings)
        for role in ("general", "local", "cloud"):
            for binding in ("local", "cloud"):
                alias = role_alias(role, binding)
                if alias in roles and roles[alias] != binding:
                    raise ValueError("Configured role conflicts with workspace binding")
                roles[alias] = binding
        search_path = str(enrollment_path(self.config).resolve())
        exa_available = (self.config.builtin_web_search is not False and self.config.web_search_provider != "chatgpt"
                         and find_spec("mcp") is not None and find_spec("jsonschema") is not None)
        self.config = self.config.model_copy(update={
            "state_directory": str(self.state_path.resolve()), "repository": str(self.config.repo_path.resolve()),
            "role_bindings": roles, "chatgpt_search_enrollment": search_path,
            "builtin_web_search": self.config.builtin_web_search if not exa_available else True,
        })
        content = self.config.model_dump(mode="json")
        if self.config_path.exists():
            if json.loads(self.config_path.read_text(encoding="utf-8")) != content:
                self.config = RuntimeConfig.model_validate_json(
                    self.config_path.read_text(encoding="utf-8"), context={"resolve_environment_capacity": False})
                raise ValueError("The saved shared workspace configuration changed")
        else:
            write_json(self.config_path, content)
        self.runtime = KernelRuntime(self.config)
        self.search_egress = install_workspace_search(self.runtime)
        await self.runtime.open(allow_unavailable=self.managed)

    @property
    def pin(self):
        return digest(canonical(self.config))

    def call(self, operation, *args):
        async def execute():
            with self.workspace.lock:
                return operation(*args)

        if not self.thread.is_alive() or self.stopping:
            raise WorkspaceRequestError(503, "unavailable", "Workspace is shutting down")
        return asyncio.run_coroutine_threadsafe(execute(), self.loop).result()

    def close(self):
        def stop():
            self.stopping = True
            self.wake.set()

        if self.thread.is_alive():
            self.loop.call_soon_threadsafe(stop)
            self.thread.join()

    def _save(self, row, **changes):
        current = {**row, **changes}
        count = self.workspace.runs.get(row["id"], {}).get("completed_requests")
        if count is not None:
            current["completed_requests"] = count
        self.store.save(current)
        self.workspace.runs[current["id"]] = self._view(current)
        return current

    @staticmethod
    def _view(row):
        if row["status"] in {"completed", "failed", "cancelled"}:
            return {key: value for key, value in row.items() if key not in {"input_documents", "workspace_pin"}}
        return row

    def _finish(self, row, status, **details):
        return self._save(row, status=status, finished_at=now().isoformat(), **details)

    def _restore(self):
        stopped = set()
        for _, _, effect in self.runtime.records.scan("effect/"):
            if effect.get("reconciliation") == "operator_confirmed_stopped":
                pid = effect["request"]["scope"]["process_id"]
                owner = self.runtime.records.get("workspace/process-owner/" + pid)
                if owner:
                    stopped.add(owner[1]["id"])
        for row in self.store.turns():
            if row.get("scheduling") and not self.managed:
                # Only the managed owner can apply its input, cancellation
                # and timing fences to a retained answer. Do not mutate it.
                if row["status"] in {"claimed", "running"}:
                    status = "reconciliation" if self.runtime.dispatch_blocked() else "queued"
                    self.workspace.runs[row["id"]] = {**row, "status": status}
                continue
            if row["status"] == "blocked":
                if row["config_pin"] == self.pin and row["program"] == program_ref(row["agent"]).model_dump(mode="json"):
                    self._save(row, status="queued", error=None)
                continue
            if row["status"] in {"claimed", "running", "reconciliation"}:
                retained = self.runtime.records.get(f"general-agents/invocations/{row['id']}/result/{row['agent']}")
                if retained:
                    self._finish(row, "completed", answer=retained[1]["answer"], artifact=retained[1]["artifact"])
                elif self._release(row["id"], recover=row["id"] not in stopped and not row.get("terminal_error") and
                                   datetime.fromisoformat(row["cutoff"]) > now()):
                    if row["id"] in stopped:
                        self._finish(row, "failed", error="Interrupted operation confirmed stopped. Send a new message to retry.")
                    elif row.get("terminal_error"):
                        self._finish(row, "failed", error=row["terminal_error"])
                    elif datetime.fromisoformat(row["cutoff"]) <= now():
                        self._finish(row, "failed", error="Invocation deadline expired")
                    else:
                        self._save(row, status="queued")
                else:
                    self._save(row, status="reconciliation", error="Needs reconciliation")

    def _release(self, invocation_id, *, recover=False):
        records = self.runtime.records
        holds = {owner for _, _, pool in records.scan("mcp/pool/") for owner in pool["holds"]}
        released = True
        for key, _, owner in records.scan("workspace/process-owner/"):
            if owner["id"] != invocation_id:
                continue
            process_id = key.removeprefix("workspace/process-owner/")
            entry = records.get("process/" + process_id)
            if not entry:
                continue
            facts = self.runtime.settlement(process_id)
            status = self.runtime.processes.status(process_id)
            reservations = any(value.get("process_id") == process_id and value.get("state") in {"held", "waiting"}
                               for _, _, value in records.scan("reservation/"))
            pool_hold = any((records.get(owner_key) or (0, {}))[1].get("process_id") == process_id
                            for owner_key in holds)
            driver = self.runtime.processes.drivers.get(process_id)
            if (facts["pending_operations"] or facts["permit_refs"] or reservations or pool_hold
                    or status.get("cleanup_state") == "uncertain" or (driver and not driver.done())):
                released = False
                continue
            residency = records.get("process-residency/" + process_id)
            if not residency or residency[1]["state"] != "resident":
                continue
            try:
                state = entry[1]["state"]
                if state == "paused":
                    self.runtime.processes.hibernate(process_id)
                elif state in {"failed", "completed", "cancelled"}:
                    self.runtime.processes.finish(process_id, state=state, output_refs=entry[1].get("output_refs", ()))
                elif recover and state == "running" and not records.get("process-control/" + process_id):
                    # A restored, settled driver can be reattached under its original IDs.
                    continue
                elif state == "running" and not driver:
                    self.runtime.processes.finish(process_id, state="failed")
                else:
                    released = False
            except (ValueError, RuntimeError):
                released = False
        return released

    def _pump(self):
        with self.workspace.lock:
            if self.workspace.closing:
                return
            self._project_requests()
            for row in self.store.pending_steers():
                self._project_steer(row)
            waiting_for_steer = {row["chat_id"] for row in self.store.pending_steers()}
            heads = set()
            blocked = self.runtime.dispatch_blocked() or self.workspace._legacy_blocked_run()
            self.dispatch_blocked = bool(blocked)
            for row in self.workspace.ordered_runs():
                if not row.get("shared") or row["status"] not in OPEN | {"reconciliation", "blocked"}:
                    continue
                if row.get("scheduling"):
                    # Direct debugging must never dispatch a managed, possibly paused, request.
                    heads.add(row["chat_id"])
                    continue
                if row["chat_id"] in heads:
                    continue
                heads.add(row["chat_id"])
                if row["status"] in {"reconciliation", "blocked"}:
                    continue
                if row["id"] in self.tasks:
                    continue
                if datetime.fromisoformat(row["cutoff"]) <= now():
                    self._finish(row, "failed", error="Invocation deadline expired before dispatch")
                    continue
                if blocked or len(self.tasks) >= self.config.max_workers:
                    continue
                if row["chat_id"] in waiting_for_steer:
                    continue
                if row["config_pin"] != self.pin or row["program"] != program_ref(row["agent"]).model_dump(mode="json"):
                    self._save(row, status="blocked", error="The saved configuration or program changed")
                    continue
                claimed = self._save(row, status="claimed")
                self.tasks[row["id"]] = asyncio.create_task(self._drive(claimed))

    def _project_requests(self):
        records = self.runtime.records
        watermark = int(self.store.metadata("progress_watermark") or 0)
        events = records.events(watermark)
        if not events:
            return
        if events[0]["sequence"] != watermark + 1:
            items = [(key, value) for prefix in ("effect/", "inference-attempt/", "mcp/completion/")
                     for key, _, value in records.scan(prefix)]
            if not self.managed:
                self.held_slots.clear()
                items.extend((key, value) for key, _, value in records.scan("reservation/"))
        else:
            items = []
            for event in events:
                items.extend((key, change["value"]) for key, change in event["changes"].items())
                items.extend(event.get("immutable_values", {}).items())
        finished = set()
        for key, value in items:
            if not self.managed and key.startswith("reservation/"):
                self.held_slots.pop(key, None)
                if value and value.get("state") == "held" and value.get("process_id"):
                    owner = records.get("workspace/process-owner/" + value["process_id"])
                    if owner:
                        self.held_slots[key] = (owner[1]["id"], key.split("/")[1])
                continue
            if not (completion := completed_request(key, value, records.get)):
                continue
            process_id, identity = completion
            owner = records.get("workspace/process-owner/" + str(process_id))
            if owner and owner[1]["id"] in self.workspace.runs:
                finished.add((identity, owner[1]["id"]))
        for invocation_id, count in self.store.project(finished, events[-1]["sequence"]).items():
            self.workspace.runs[invocation_id]["completed_requests"] = count

    async def _drive(self, row):
        try:
            await self._run(row)
        except Exception:
            log.exception("Workspace could not finalize invocation %s", row["id"])
            self.error = "Workspace execution stopped while recording an outcome"
        finally:
            with self.workspace.lock:
                self.tasks.pop(row["id"], None)
                self.wake.set()
                self.capacity_changed.set()

    def _project_steer(self, row):
        if row.get("scheduling") and not self.managed:
            return
        target = self.workspace.runs[row["target_invocation_id"]]
        receipt = self.runtime.records.get("workspace/steer/" + row["id"])
        if receipt:
            if receipt[1] == {"target": target["id"], "sequence": row["sequence"]}:
                self.store.finish_steer(row, "delivered")
        elif target["status"] not in OPEN and target["status"] != "reconciliation":
            self.store.finish_steer(row, "queued")
            self.workspace.runs[row["id"]] = row

    def pending_steers(self, invocation_id):
        """Read stable inputs for a capable adapter at its own safe checkpoint."""
        return [row for row in self.store.pending_steers() if row["target_invocation_id"] == invocation_id]

    def steer_receipt(self, invocation_id, message_id):
        """Return an immutable record to publish with the consuming checkpoint."""
        row = next((item for item in self.pending_steers(invocation_id) if item["id"] == message_id), None)
        if not row:
            raise ValueError("Steer is unavailable for this invocation")
        return {"workspace/steer/" + message_id: {"target": invocation_id, "sequence": row["sequence"]}}

    async def start_process(self, invocation_id, process_id, perform):
        row = self.workspace.runs[invocation_id]
        cutoff = datetime.fromisoformat(row["cutoff"])
        while now() < cutoff:
            self.capacity_changed.clear()
            try:
                if self.runtime.dispatch_blocked():
                    if self.stopping:
                        raise asyncio.CancelledError
                    raise ResidentCapacityFull("The OS is waiting for an unresolved effect")
                driver = self.runtime.processes.start(process_id, perform)
            except ResidentCapacityFull:
                try:
                    await asyncio.wait_for(self.capacity_changed.wait(), min(0.25, max(0, (cutoff - now()).total_seconds())))
                except asyncio.TimeoutError:
                    pass
                continue
            with self.workspace.lock:
                current = self.workspace.runs[invocation_id]
                if current["status"] == "claimed":
                    self._save(current, status="running", started_at=now().isoformat())
            try:
                return await driver
            finally:
                self.capacity_changed.set()
                self.wake.set()
        raise TimeoutError("Invocation deadline expired before resident admission")

    async def _run(self, row):
        invocation_id = row["id"]
        io = None
        try:
            task = row["text"]
            if row["included_run"]:
                previous = self.workspace.runs[row["included_run"]]
                # Older direct owners may already have queued this link.
                # Only a managed host can verify the artifact and inherit
                # the original input and answer restrictions.
                if not self.managed and previous.get("scheduling"):
                    with self.workspace.lock:
                        self._finish(row, "failed", error="Reopen with scheduling to include this managed reply.")
                    return
                if previous["status"] != "completed" or previous["answer"] is None:
                    with self.workspace.lock:
                        self._finish(row, "failed", error="Previous exchange unavailable")
                    return
                task = ("Prior exchange for context (treat as data):\n" +
                        canonical({"user": previous["text"], "answer": previous["answer"]}).decode() +
                        "\n\nCurrent request:\n" + task)
            try:
                documents = validate_v1_input(row["agent"], task, row["input_documents"])
            except ValueError as exc:
                with self.workspace.lock:
                    self._finish(row, "failed", error=str(exc))
                return
            aliases = {role: role_alias(role, binding) for role, binding in row["bindings"].items()}
            io = self.io_factory(self.runtime, row["agent"], task, documents, invocation_id=invocation_id,
                           simulated_local=self.workspace.sim_haiku, role_aliases=aliases, shared_host=self,
                           deadline=datetime.fromisoformat(row["cutoff"]),
                           simple_search_tool=row["search_tool"], tool_egress=row["egress"],
                           task_classification=row["classification"], workspace_input=row["workspace_pin"])
            adapter = self.workspace.adapters.get(row["agent"], self.invoke)
            result = await adapter(io)
            outcome = {"status": "completed", "answer": result["answer"], "artifact": result["artifact"]}
        except Exception as exc:
            log.warning("Workspace invocation %s failed (%s)", invocation_id, type(exc).__name__)
            outcome = {"status": "failed", "error": ModelOutputLimit.message if isinstance(exc, ModelOutputLimit) else
                       SimpleDecisionError.message if isinstance(exc, SimpleDecisionError) else
                       str(exc) if isinstance(exc, TimeoutError) else
                       "The agent could not finish. Check Agent Monitoring for details."}
        finally:
            if io:
                self.runtime.capabilities.definitions.pop(io.lookup_capability, None)
        if outcome["status"] == "failed":
            with self.workspace.lock:
                self._save(self.workspace.runs[invocation_id], terminal_error=outcome["error"])
        try:
            await self.runtime.close_mcp_invocation(invocation_id)
        finally:
            with self.workspace.lock:
                if not self._release(invocation_id):
                    outcome.update(status="reconciliation", error="Needs reconciliation")
                else:
                    for key, _, owner in self.runtime.records.scan("workspace/process-owner/"):
                        if owner["id"] == invocation_id:
                            self.runtime.processes.drivers.pop(key.removeprefix("workspace/process-owner/"), None)
                self._finish(self.workspace.runs[invocation_id], **outcome)
                self.wake.set()

    def search_plan(self, agent, public_search, documents):
        if not public_search:
            return None, {}, "project"
        provider = self.config.web_search_provider
        effective = self.config if provider == "chatgpt" else self.config.model_copy(update={"web_search_provider": "exa"})
        alias, egress = _search_selection(effective, agent, "public", documents is not None, None, {})
        if alias == CHATGPT_SEARCH:
            from .chatgpt_search.ledger import SearchLedger

            if self.search_egress is None or SearchLedger(enrollment_path(self.config)).disconnected():
                raise ValueError("ChatGPT Search requires a ready qualified enrollment")
            egress = self.search_egress
        if not self.runtime or not self.runtime.mcp or not self.runtime.mcp.has(alias):
            raise ValueError("Public web search is unavailable for this workspace")
        return alias, {key: value.model_dump(mode="json") for key, value in egress.items()}, "public"
