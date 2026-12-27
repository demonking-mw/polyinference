"""Workspace scheduling at the established single-writer and graph boundaries."""

from __future__ import annotations

import asyncio
import sqlite3
from copy import deepcopy

from langgraph.errors import NodeCancelledError

from ..contracts import AgentJob, CapabilityCall, ModelQuery
from ..general_agents.os_v1 import program_ref
from ..primitives import canonical, digest, now
from ..runtime.mcp_deadline import MCPDeadline
from ..runtime.tool_client import step_key
from ..ui_workspace_host import OPEN, WorkspaceHost
from .admission import Admission
from .controls import FIRST, WorkspaceControls, planned, workspace_label
from .dispatch import Dispatcher, ManagedIO, prepare_config
from .graphs import invoke, managed_program_ref
from .observations import routes
from .replies import recover_replies
from .timing import Schedule, advance, catch_up, parse_time


def _clock(settings, name="expiry_clock"):
    # Future occurrences and historical receipts have only absolute times.
    return MCPDeadline.load(settings[name]) if name in settings else None


def _elapsed(settings, name="expiry_clock"):
    clock = _clock(settings, name)
    return clock is not None and not clock.remaining()


class ScheduledHost(WorkspaceControls, WorkspaceHost):
    managed = True
    dispatcher = None
    top_order = 0
    _idle = None
    _check_links = True
    _uncertain_write = False

    def _fence_writes(self):
        # An acknowledgement can fail on either side of commit. Stop grants
        # on the issuing loop and let reopen read the actual turn and graph.
        if not self._uncertain_write:
            self._uncertain_write = True
            self.error = "Could not verify a workspace change. Reopen the workspace to resume."

    def call(self, operation, *args):
        if operation not in (self.workspace._accept, self.workspace._confirm, self.control):
            return super().call(operation, *args)

        def mutate():
            try:
                return operation(*args)
            except (OSError, sqlite3.Error):
                self._fence_writes()
                raise

        return super().call(mutate)

    @property
    def error(self):
        return self._error

    @error.setter
    def error(self, message):
        # The workspace suspends its admission loop on a journal fault. A
        # prepared chat has its own timer and may still receive account
        # updates. Fence that path before handing control back to the loop.
        self._error = message
        if message and self.dispatcher is not None:
            self.dispatcher.fail_policy(RuntimeError(message))
            self.dispatcher.wake()

    async def _open(self):
        self.workspace.host = self
        self._document_matches = {}
        # Populated after checking the original pins and registering any
        # protected quota. This is a wake-up index, never an execution grant.
        self._future_starts = {}
        self.config = prepare_config(self.config)
        try:
            await super()._open()
        finally:
            # A failed open can leave a kernel available for inspection.
            # Fence fresh starts even if the dispatcher never attaches.
            # Keep the guard local so direct journals remain compatible.
            if self.runtime is not None:
                self.runtime.processes.start_guard = self._permits_start
        await recover_replies(self.runtime)
        self.dispatcher = Dispatcher(self.runtime)
        await self.dispatcher.router.start_monitor(self.dispatcher.wake)
        self.admission = Admission(self)
        self.top_order = max(((r.get("scheduling") or {}).get("top_order", 0)
                              for r in self.workspace.runs.values()), default=0)

    def _permits_start(self, pid):
        return self.dispatcher is not None and self.dispatcher.control.permits_start(pid)

    async def start_process(self, invocation_id, process_id, perform):
        return await self.dispatcher.start_process(invocation_id, process_id, perform)

    def io_factory(self, runtime, agent, task, documents, **kwargs):
        row = self.workspace.runs[kwargs["invocation_id"]]
        label = workspace_label(row["classification"], row["workspace_pin"])
        if row.get("included_run"):
            prior = self.workspace.runs[row["included_run"]]
            label = self._input_label(label, prior, verify=True)
        kwargs["task_classification"] = label
        kwargs["workspace_input"] = deepcopy(kwargs["workspace_input"])
        # A document or MCP lookup needs a registered OS principal before
        # any extraction model is chosen. The direct host only creates
        # workspace aliases for its two original bindings. Use an existing
        # role from the pinned catalog for Auto and additional nodes.
        local = row["bindings"].get("local")
        lookup = local if local not in ("local", "cloud") else None
        if lookup == "auto":
            lookup = row["scheduling"]["approved"]["local"][0]
        policy = runtime.config.data_policy
        if agent == "simple" and local and policy and not row["scheduling"].get("legacy"):
            # Simple has no local model selector. Its default lookup role
            # can be excluded even when the chosen general model is allowed.
            # Keep the existing principal whenever the OS would admit it.
            endpoint = self.dispatcher.router.nodes[local].endpoint
            try:
                runtime.process_policy.data(policy, endpoint, local, ())
            except ValueError:
                approved = row["scheduling"]["approved"]["general"]
                selected = row["models"]["general"]["binding"]
                lookup = approved[0] if approved and selected == "auto" else selected
                if lookup not in approved:
                    raise ValueError("No approved lookup role for Simple")
        if lookup:
            kwargs["role_aliases"]["local"] = self.dispatcher.router.nodes[lookup].alias
        return ManagedIO(runtime, agent, task, dict(documents), dispatcher=self.dispatcher,
                         legacy=row["scheduling"].get("legacy", False), **kwargs)

    async def invoke(self, io):
        row = self.workspace.runs[io.invocation_id]
        try:
            if row["scheduling"].get("legacy"):
                return await super().invoke(io)
            return await invoke(io)
        except (TimeoutError, ConnectionError):
            # Step timeouts and transport errors are ordinary turn outcomes.
            raise
        except (OSError, sqlite3.Error):
            # The graph may already have its answer. Do not persist a terminal
            # application failure over a recoverable checkpoint or receipt.
            # The fenced writer cannot reach the usual post-error cleanup.
            self._fence_writes()
            await self.runtime.close_mcp_invocation(io.invocation_id)
            raise
        except NodeCancelledError as exc:
            # LangGraph wraps the cancellation of an individual ticket. On
            # shutdown the unsent step must resume from its committed parent.
            if self.dispatcher.draining and isinstance(exc.__cause__, asyncio.CancelledError):
                raise asyncio.CancelledError from exc
            raise

    def _verified_lookup(self, row):
        """Only the unconsumed action at this graph head can supersede its tool error."""
        records = self.runtime.records
        prefix = f"general-agents/invocations/{row['id']}/graph/"
        head = records.get(prefix + "head")
        if not head or head[1].get("rejected"):
            return False
        for key, _, intent in records.scan(prefix + "intent/"):
            step = key.removeprefix(prefix + "intent/")
            if intent["parent"] != head[1]["id"] or records.get(prefix + "consumed/" + step):
                continue
            pid = intent["pid"]
            bound = records.get(step_key(row["id"], pid, step))
            if not bound:
                continue
            op = bound[1]["request"]["operation_id"]
            call = records.get("mcp/call/" + op)
            effect = records.get("effect/" + op)
            window = self.dispatcher.recovery.send_window(pid)
            if not call or not effect or not window or call[1].get("send_window") != window:
                return False
            result = effect[1].get("result") or {}
            return (call[1]["state"] == effect[1]["state"] == result.get("state") == "succeeded"
                    and call[1]["invocation"] == row["id"] and call[1]["process_id"] == pid
                    and call[1]["alias"] == row["search_tool"] and call[1]["delivery"] == "result_ready"
                    and effect[1]["request"] == bound[1]["request"] and result.get("operation_id") == op
                    and "mcp/reconciliation" in result["extensions"] and "mcp/observation" in result["extensions"])
        return False

    def _prepared_step(self, row):
        """Requeue only the unconsumed prepared action of this managed graph."""
        settings = row.get("scheduling")
        if not settings or settings.get("legacy") or row.get("terminal_error"):
            return False
        records = self.runtime.records
        owners = {key.removeprefix("workspace/process-owner/")
                  for key, _, owner in records.scan("workspace/process-owner/") if owner["id"] == row["id"]}
        recovery = self.dispatcher.recovery
        request = recovery.prepared_action(owners)
        if not request:
            return False
        pid, op = request.scope.process_id, request.operation_id
        prefix = f"general-agents/invocations/{row['id']}/"
        graph = prefix + "graph/"
        head = records.get(graph + "head")
        if not head or head[1].get("rejected"):
            return False
        step = request.logical_step_id
        if isinstance(request.payload, CapabilityCall) and request.extensions.get("mcp/invocation"):
            call = records.get("mcp/call/" + op)
            window = recovery.send_window(pid)
            if (not call or call[1]["state"] != "queued" or call[1]["delivery"] != "pending"
                    or call[1]["invocation"] != row["id"] or call[1]["process_id"] != pid
                    or call[1]["intent_fingerprint"] != request.intent_digest or not window
                    or call[1].get("send_window") != window or call[1]["alias"] != row["search_tool"]
                    or request.extensions["mcp/invocation"] != row["id"]):
                return False
            self.runtime.tool_service.request_binding(request)
        else:
            root = records.get(prefix + "request/" + pid)
            if not root or root[1]["operation_id"] != "ga-effect-" + pid:
                return False
            if isinstance(request.payload, CapabilityCall):
                if request.payload.capability_id != "sources.lookup." + row["id"] or request.payload.effect_class != "read":
                    return False
            elif not isinstance(request.payload, (ModelQuery, AgentJob)):
                return False
            if request.extensions.get("runtime/model-retry"):
                self.runtime.model_retries.authorize(request)
            elif request.extensions.get("runtime/output-retry"):
                self.runtime.model_retries.authorize_output(request)
            elif root[1] != request.model_dump(mode="json"):
                return False
            if self.runtime.model_retries.root(request) != root[1]["operation_id"]:
                return False
            step = root[1]["logical_step_id"]
        intent = records.get(graph + "intent/" + step)
        return (intent and intent[1] == {"parent": head[1]["id"], "pid": pid}
                and not records.get(graph + "consumed/" + step))

    def _restore(self):
        # The shared host saved a terminal error when the tool raised on
        # uncertainty. A verified reply can now satisfy that exact checkpoint.
        # Leave release, cancellation, pins and deadlines to normal restoration.
        for row in self.workspace.runs.values():
            if (row["status"] in {"claimed", "running", "reconciliation"} and row.get("terminal_error")
                    and row.get("search_tool") and row.get("scheduling") and not row["scheduling"].get("legacy")
                    and self._verified_lookup(row)):
                self._save(row, terminal_error=None, error=None, finished_at=None)
        super()._restore()
        # Terminal UI views omit document contents and workspace authority.
        # Use the durable template when repairing a missing successor.
        for row in self.store.turns():
            if row["status"] == "reconciliation" and self._prepared_step(row):
                s = row["scheduling"]
                stop = parse_time(s.get("stop_sending_at"))
                if stop and not s["cancelled"] and (stop <= now() or _elapsed(s, "send_clock")):
                    self._finish(row, "failed", error="Send window closed before dispatch")
                    continue
                row = self._save(row, status="queued", error=None, finished_at=None)
            if row["status"] == "blocked" and row.get("scheduling") and row["config_pin"] == self.pin:
                if row["program"] == managed_program_ref(row["agent"]).model_dump(mode="json"):
                    row = self._save(row, status="queued", error=None)
            if row["status"] in OPEN and not row.get("scheduling"):
                # A legacy turn keeps its selected models, original cutoff and input.
                settings = Schedule().initial(row["id"], row["sequence"])
                settings.update(explicit=False, input_revision=1, activated=True, legacy=True)
                self._save(row, scheduling=settings)
            elif row["status"] in {"completed", "cancelled", "failed"}:
                self._continue_series(row)
        self._expire(now())

    def _register(self, row):
        id = row["id"]
        if id in self.dispatcher.jobs:
            return
        s = row["scheduling"]
        choices = {role: model["binding"] for role, model in row["models"].items()}
        job = self.dispatcher.register(
            id, agent=row["chat_id"], sequence=row["sequence"], priority=s["priority"],
            target_at=parse_time(s.get("target_at")), cutoff=parse_time(row["cutoff"]),
            expiry_clock=_clock(s), send_clock=_clock(s, "send_clock"),
            paused=s["paused"], top_order=s["top_order"], bindings=choices,
            release_at=parse_time(s.get("release_at")), stop_sending_at=parse_time(s.get("stop_sending_at")),
            on_start=lambda: self._started(id), approved=s.get("approved"), created_at=parse_time(row["created_at"]),
            background=s["background"], future_role=FIRST[row["agent"]],
            future_classification=row["classification"],
        )
        if not row.get("started_at") and not job.last_turn:
            job.admission_wait = s.get("admission_wait")
        job.step_waits = s.get("step_waits", {})

    def _started(self, id):
        with self.workspace.lock:
            current = self.workspace.runs[id]
            if current["status"] == "claimed":
                self._save(current, status="running", started_at=current.get("started_at") or now().isoformat())
                # Refill a blocked route's Top contenders while this request
                # is running. Its completion can wake the process queue
                # before the graph driver returns control to the workspace.
                if current["scheduling"]["priority"] == "top" and self.admission.pending_top:
                    self.wake.set()

    def _save(self, row, **changes):
        # A running graph can still settle in the OS. Its in-memory turn
        # cannot supersede an unacknowledged write.
        if self._uncertain_write:
            raise OSError("Workspace changes require recovery")
        self._idle = None
        try:
            saved = super()._save(row, **changes)
        except (OSError, sqlite3.Error):
            # This includes publishing "running" before the OS driver starts.
            self._fence_writes()
            raise
        self._future_starts.pop(row["id"], None)
        return saved

    def _finish(self, row, status, **details):
        current = self.workspace.runs.get(row["id"], row)
        final = self._save(self._outcome(current, status, now(), details))
        if final["status"] in {"failed", "cancelled"}:
            self._check_links = True
        if final["status"] in {"completed", "failed", "cancelled"}:
            self._continue_series(final)
        return final

    def _outcome(self, current, status, at, details):
        if "artifact" in details:
            details = {**details, "artifact": deepcopy(details["artifact"])}
        s = current.get("scheduling")
        if s:
            s = dict(s)
            if self.dispatcher and current["id"] in self.dispatcher.jobs:
                snapshot = self.dispatcher.snapshot(current["id"])
                decision = self.dispatcher.jobs[current["id"]].decision
                if decision:
                    s["routes"] = routes(self.dispatcher.router, decision)
                    s["selection_reason"] = decision.reason
                s["final"] = {key: snapshot.get(key) for key in (
                    "wait_seconds", "eligible_seconds", "last_progress", "binding", "sent", "effective_priority",
                    "policy_ms")}
                self.dispatcher.remove(current["id"])
            if s["cancelled"] and status != "reconciliation":
                status = "cancelled"
                details = {"error": "Cancelled at a safe checkpoint"}
            elif status == "completed" and (parse_time(current["cutoff"]) <= at or _elapsed(s)):
                status = "failed"
                details = {"error": "Objective expired. A late reply was retained for settlement."}
            target = parse_time(s.get("target_at"))
            if target and status in {"completed", "failed"}:
                if status == "completed" or at > target:
                    s["target_met"] = status == "completed" and at <= target
            else:
                s.pop("target_met", None)
            current = {**current, "scheduling": s}
        return dict(current, status=status, finished_at=at.isoformat(), **details)

    def _continue_series(self, row):
        """The deterministic successor ID closes the crash gap after result commit."""
        successor = self._successor(row)
        if successor:
            next_row, receipt = successor
            self.store.accept(next_row, receipt)
            self.workspace.runs[next_row["id"]] = next_row

    def _successor(self, row, *, sequence=None, at=None):
        previous = row.get("scheduling")
        if not previous:
            return
        settings = advance(previous)
        if not settings:
            return
        identity = ["repeat/1", settings["series"], settings["occurrence"]]
        id = digest(canonical(identity))[7:39]
        collision = 0
        while self.store.submission(id):
            # Turn IDs also belong to accepted user submissions and closed
            # drafts. Only an actual successor can satisfy a recovery check.
            existing = self.workspace.runs.get(id, {}).get("scheduling") or {}
            if (existing.get("series") == settings["series"]
                    and existing["occurrence"] >= settings["occurrence"]):
                return
            collision += 1
            id = digest(canonical([*identity, collision]))[7:39]
        for key in ("final", "target_met", "routes", "selection_reason"):
            settings.pop(key, None)
        timestamp = at or now()
        # Keep the immediate successor's deterministic receipt even if downtime
        # means that receipt now represents a later occurrence.
        settings = catch_up(settings, timestamp)
        sequence = sequence if sequence is not None else self.store.sequence()
        settings["top_order"] = self._next_top() if settings["priority"] == "top" else sequence
        next_row = {k: row[k] for k in (
            "chat_id", "agent", "bindings", "models", "text", "title", "public_search", "documents",
            "input_documents", "included_run", "workspace_ref", "workspace_pin", "config_pin", "shared",
            "program", "search_tool", "egress", "classification")}
        if "web_search_provider" in row:
            next_row["web_search_provider"] = row["web_search_provider"]
        next_row.update(id=id, sequence=sequence, status="queued", created_at=timestamp.isoformat(), answer=None,
                        target_invocation_id=None, scheduling=settings,
                        fingerprint=digest(canonical([id, row["fingerprint"], settings["release_at"]])))
        self._set_window(next_row, timestamp)
        return next_row, {"id": id, "chat_id": row["chat_id"], "invocation_id": id,
                          "state_root_id": self.store.root_id, "disposition": "queued"}

    def _publish(self, rows, arrivals=()):
        """Publish a set of pending turns only after the owner commits them all."""
        if not rows and not arrivals:
            return
        self._idle = None
        self.store.publish(rows, arrivals)
        for row in rows:
            self._future_starts.pop(row["id"], None)
            self.workspace.runs[row["id"]] = self._view(row)
        for row, _ in arrivals:
            self.workspace.runs[row["id"]] = row

    def _awake(self):
        return (row for key, row in self.workspace.runs.items() if key not in self._future_starts)

    def _missing_input(self, row, parent):
        prior = parent.get("scheduling") or {}
        if prior.get("repeat"):
            settings = row["scheduling"]
            pin = settings.get("included_occurrence")
            if pin is not None and pin != prior["occurrence"]:
                return "The selected occurrence was skipped. Choose a completed reply."
            if pin is None and prior.get("missed"):
                # Old receipts did not record the number. The current
                # shift is certain if it was already due at first receipt
                # or finished before the original follow-up was accepted.
                original = self.workspace.runs.get(settings.get("series"), row)
                done = parse_time(parent.get("finished_at"))
                if (parse_time(parent["created_at"]) < parse_time(prior["release_at"])
                        and (not done or done > parse_time(original["created_at"]))):
                    return "Cannot verify the original occurrence. Choose a completed reply."
        if parent["status"] in {"failed", "cancelled"}:
            return "Previous exchange unavailable"
        return None

    def _retire_links(self, activating, closed, at):
        # Dependencies always point to earlier acceptances. Walk them in
        # order once, including sleeping calendar turns and indirect links.
        # Never rewrite started graphs or release their outstanding effects.
        changes = {r["id"]: r for r in (*activating, *closed)}
        links = (row for row in self.workspace.runs.values()
                 if row.get("shared") and row.get("included_run") and row.get("scheduling")
                 and row["status"] in {"queued", "blocked"} and not row.get("started_at"))
        retired = set()
        for saved in sorted(links, key=lambda r: r["sequence"]):
            row = changes.get(saved["id"], saved)
            parent = row["included_run"]
            error = self._missing_input(row, changes.get(parent) or self.workspace.runs[parent])
            if not error:
                continue
            if row["status"] in {"failed", "cancelled"}:
                row["scheduling"]["remaining"] = 0
                continue
            # Every repeat of this follow-up requires that same reply.
            # Record one failure instead of spawning impossible successors.
            row = dict(row, scheduling=dict(row["scheduling"], remaining=0))
            failed = self._outcome(row, "failed", at, {"error": error})
            changes[row["id"]] = failed
            retired.add(row["id"])
            closed.append(failed)
        if retired:
            activating[:] = [r for r in activating if r["id"] not in retired]
            self.dispatcher.wake()

    def _expire(self, at):
        # Revisit every due row, including dependents and paused work. An
        # edit or control removes its entry at publication. On rollback the
        # next sweep still sees the old unactivated row in workspace.runs.
        future = self._future_starts
        if future and min(future.values()) <= at:
            self._future_starts = {key: due for key, due in future.items() if due > at}
        activating, closed = [], []
        for row in self._awake():
            if not row.get("shared") or row["status"] not in {"queued", "blocked"}:
                continue
            s = row.get("scheduling")
            if not s:
                continue
            if s["cancelled"]:
                closed.append(self._outcome(row, "cancelled", at, {}))
                continue
            was_planned = planned(row)
            if was_planned:
                if parse_time(s["release_at"]) > at:
                    continue
                occurrence = s["occurrence"]
                s = dict(catch_up(s, at))
                if s["occurrence"] != occurrence:
                    # A delayed occurrence-specific control must not act
                    # on the newer shift now represented by this receipt.
                    s["revision"] += 1
                    self._check_links = True
                # A future occurrence's execution allowance starts once on becoming
                # due on this host. Explicit wall limits are never extended.
                row = dict(row, scheduling=s)
                self._set_window(row, at)
            # A started turn can have a settled reply still awaiting graph
            # delivery. Its next fresh request must pass the send gate again.
            stop = parse_time(s.get("stop_sending_at"))
            send_closed = stop and not row.get("started_at") and (stop <= at or _elapsed(s, "send_clock"))
            if parse_time(row["cutoff"]) <= at or _elapsed(s) or send_closed:
                closed.append(self._outcome(row, "failed", at, {"error": "Invocation deadline expired before dispatch"}))
            elif was_planned:
                activating.append(row)
        if self._check_links or closed:
            self._retire_links(activating, closed, at)
        arrivals = []
        if closed:
            sequence = self.store.sequence()
            for row in closed:
                successor = self._successor(row, sequence=sequence + len(arrivals), at=at)
                if successor:
                    arrivals.append(successor)
        self._publish(activating + closed, arrivals)
        self._check_links = False
        for row in activating:
            if row["id"] in self.dispatcher.jobs:
                self.dispatcher.remove(row["id"])
        return {row["chat_id"] for row, _ in arrivals}

    def _project_steer(self, row):
        target = self.workspace.runs[row["target_invocation_id"]]
        if ((row.get("scheduling") or {}).get("explicit") and target["status"] not in OPEN | {"reconciliation"}
                and not self.runtime.records.get("workspace/steer/" + row["id"])):
            self.store.finish_steer(row, "undelivered")
            return
        super()._project_steer(row)

    def _pump(self):
        with self.workspace.lock:
            if self.workspace.closing:
                return
            at = now()
            observations = self.dispatcher.router.observations
            if self._idle:
                since, until, count, generation, clock = self._idle
                if (since <= at < until and len(self.workspace.runs) == count
                        and (clock is None or clock.remaining())
                        and observations.generation == generation and not self.dispatcher.unavailable):
                    return
                self._idle = None
            self._project_requests()
            for steer in self.store.pending_steers():
                self._project_steer(steer)
            self._expire(at)
            blocked_chats = {r["chat_id"] for r in self.store.pending_steers()}
            self.dispatch_blocked = bool(self.dispatcher.recovery.barrier() or self.workspace._legacy_blocked_run())
            # A scheduled head may have become due while a later, independent
            # turn is already running in the same conversation.
            active = {self.workspace.runs[id]["chat_id"]: id for id in self.tasks}
            heads = set(active)
            following = {}
            future_turns = set(self._future_starts)
            programs = {}
            ready = []
            newly_ready = {}
            pin = self.pin
            statuses = OPEN | {"reconciliation", "blocked"}
            # The single writer assigns every shared turn a unique sequence.
            pending = (r for r in self._awake() if r.get("shared") and r["status"] in statuses)
            for row in sorted(pending, key=lambda row: row["sequence"]):
                id, chat = row["id"], row["chat_id"]
                # A dependency on a later start is not ready either. Neither
                # should exclude an independent, currently runnable exchange.
                if planned(row) or row.get("included_run") in future_turns:
                    future_turns.add(id)
                if row["status"] in {"reconciliation", "blocked"}:
                    if id not in future_turns:
                        active.pop(chat, None)
                        heads.add(chat)
                    continue
                if id in self.tasks:
                    continue
                legacy = row["scheduling"].get("legacy", False)
                key = (row["agent"], legacy)
                if key not in programs:
                    factory = program_ref if legacy else managed_program_ref
                    programs[key] = factory(row["agent"]).model_dump(mode="json")
                if row["config_pin"] != pin or row["program"] != programs[key]:
                    if id in self.dispatcher.jobs:
                        self.dispatcher.remove(id)
                    self._save(row, status="blocked", error="The saved configuration or program changed")
                    if id not in future_turns:
                        active.pop(chat, None)
                        heads.add(chat)
                    continue
                if planned(row):
                    s = row["scheduling"]
                    if ((self.dispatcher.router.needs_forecast and s["priority"] in {"high", "top"})
                            or (s["priority"] == "top" and not s["paused"])):
                        self._register(row)
                    self._future_starts[id] = parse_time(row["scheduling"]["release_at"])
                    continue
                if id in future_turns:
                    continue
                if chat in heads:
                    owner = active.pop(chat, None)
                    s = row["scheduling"]
                    if (owner and s["priority"] == "top" and not s["paused"] and chat not in blocked_chats
                            and row.get("included_run") in (None, owner)):
                        following[owner] = id, s["top_order"]
                    continue
                heads.add(chat)
                if (chat in blocked_chats or self.dispatch_blocked or self.dispatcher.unavailable
                        or row["scheduling"]["paused"]):
                    continue
                if row.get("included_run"):
                    prior = self.workspace.runs[row["included_run"]]
                    if prior["status"] in OPEN:
                        continue
                    label = self._input_label(row["classification"], prior)
                    if label != row["classification"]:
                        row = dict(row, classification=label)
                        newly_ready[id] = row
                # Start aging only at an eligible chat head. A future start,
                # paused turn or pending dependency cannot earn service.
                s = row["scheduling"]
                if not row.get("started_at") and not s.get("admission_wait"):
                    wait = {"ready_at": at.isoformat(), "since": at.isoformat(), "credit": 0.0}
                    row = dict(row, scheduling=dict(s, admission_wait=wait))
                    newly_ready[id] = row
                ready.append(row)
                # The next turn may already be due in this same pass.
                # A fast first answer need not wait for another host poll
                # to discover its immediate Top successor.
                active[chat] = id

            for owner in self.tasks:
                self.dispatcher.followup(owner, following.get(owner))
            claimed = [dict(row, status="claimed") for row in self.admission.select(ready, at)]
            # Persist the first readiness of deferred heads together with
            # actual claims. Never rewrite the backlog on a polling tick.
            for row in claimed:
                newly_ready.pop(row["id"], None)
            self._publish([*claimed, *newly_ready.values()])
            for row in claimed:
                self._register(row)
                self.dispatcher.followup(row["id"], following.get(row["id"]))
                self.dispatcher.top_callback(row["id"])
                self.tasks[row["id"]] = asyncio.create_task(self._drive(row))
            self.dispatcher.releases.watch(self.wake, self._scheduled_starts())
            if (not self.tasks and not blocked_chats and not self.dispatch_blocked and not self.dispatcher.unavailable
                    and (future_turns or self.admission.deferred)):
                self._idle_until_change(at, observations.generation)

    def _scheduled_starts(self):
        for key, start in self._future_starts.items():
            row = self.workspace.runs[key]
            s = row["scheduling"]
            order = s["top_order"] if s["priority"] == "top" and not s["paused"] else None
            job = self.dispatcher.jobs.get(key)
            prior = self.workspace.runs.get(row.get("included_run"))
            ready = not prior or prior["status"] == "completed"
            yield start, order, job.forecast_request if job and ready else None

    def _idle_until_change(self, at, generation):
        # Skip idle polling of an unchanged calendar. A new arrival, a
        # control, an account observation or the next timer ends the shortcut.
        # Actual dispatch always takes the full path, including pin checks.
        until = min(self._future_starts.values(), default=None)
        clock = None
        for row in self._awake():
            if row["status"] not in OPEN | {"blocked", "reconciliation"}:
                continue
            if planned(row):
                due = parse_time(row["scheduling"]["release_at"])
            else:
                wait = self.admission.deferred.get(row["id"])
                if not wait or wait.reason != "unknown account availability":
                    return
                cutoff = parse_time(row["cutoff"])
                due = min(cutoff, parse_time(row["scheduling"].get("stop_sending_at")) or cutoff)
                s = row["scheduling"]
                timer = _clock(s, "send_clock") or _clock(s)
                if timer and (clock is None or timer.monotonic_cutoff_ns < clock.monotonic_cutoff_ns):
                    clock = timer
            until = min(due, until or due)
        if until and until > at:
            if self.dispatcher.router.needs_forecast:
                self.dispatcher.router.prepare_forecast(self.dispatcher.forecast(at))
            self._idle = at, until, len(self.workspace.runs), generation, clock

    async def _drain(self):
        # Let running graphs finish immediately available steps. Withdraw
        # waiting tickets now, and any new stalled steps after a policy pass.
        if self.dispatcher:
            self.dispatcher.draining = True
            self.dispatcher.releases.watch(self.wake)
        for id, task in list(self.tasks.items()):
            if any(t.job.id == id for t in self.dispatcher.waiting.values()):
                task.cancel()
        await super()._drain()
        if self.dispatcher:
            self.dispatcher.closing = True
            await self.dispatcher.router.stop_monitor()
        if self._uncertain_write:
            return
        for id, row in list(self.workspace.runs.items()):
            if row.get("shared") and row["status"] == "claimed":
                self._save(row, status="queued")
