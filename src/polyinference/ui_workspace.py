"""Local chat sessions and read-only OS inspection for general agents."""

from __future__ import annotations

import asyncio
import fcntl
import json
import logging
import os
import re
import shutil
import sqlite3
import threading
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from datetime import timedelta
from functools import partial

from . import scheduler_enabled
from .config import RuntimeConfig
from .general_agents.graphs import SimpleDecisionError
from .general_agents.os_v1 import (
    ModelOutputLimit,
    _automatic_search,
    program_ref,
    run_v1,
    supports_model_endpoint,
    validate_v1_input,
)
from .primitives import canonical, digest, now
from .ui_os import read_snapshot, runtime_view
from .ui_workspace_host import OPEN, WorkspaceHost, completed_request
from .ui_workspace_store import WorkspaceRequestError


@dataclass(frozen=True)
class AgentDefinition:
    name: str
    description: str
    roles: dict[str, str]
    color: str


AGENTS = {
    "simple": AgentDefinition("Simple", "Answer a question with optional search", {"general": "General model"}, "#82B8FF"),
    "supervisor": AgentDefinition("Supervisor", "Plan, delegate, and combine results",
                                 {"local": "Local worker", "cloud": "Cloud planner and synthesis"}, "#C6A6FF"),
    "research": AgentDefinition("Research", "Find and cite evidence",
                               {"local": "Local extraction", "cloud": "Cloud lead and report"}, "#70D6BD"),
    "writer": AgentDefinition("Writer", "Draft, evaluate, and revise",
                             {"local": "Local drafting and revision", "cloud": "Cloud planning and evaluation"}, "#EBC477"),
}
ACTIVE_EFFECTS = {"submitting", "active"}
TERMINAL = {"completed": "Succeeded", "failed": "Failed", "cancelled": "Cancelled"}
STEP_NAMES = {
    "decide": "Answer decision", "lookup": "Document lookup", "plan": "Plan",
    "work": "Local worker", "synthesize": "Synthesis", "evidence": "Evidence lookup",
    "extract": "Local extraction", "report": "Report", "brief": "Writing brief",
    "draft": "Draft", "evaluate": "Evaluation",
}
log = logging.getLogger(__name__)


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as file:
        file.write(canonical(value))
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def effect_unconfirmed(effect, live):
    result = effect.get("result") or {}
    return (effect.get("state") == "uncertain"
            or (not live and effect.get("state") in ACTIVE_EFFECTS)
            or result.get("execution_termination") == "unknown"
            or result.get("effects") == "unknown")


def process_view(row, spec, effects, lanes, live):
    state = row["state"]
    status = row["status"]
    wait = status.get("wait") or {}
    unconfirmed = (status.get("cleanup_state") == "uncertain"
                   or any(effect_unconfirmed(effect, live) for effect in effects))
    in_flight = any(effect.get("state") in ACTIVE_EFFECTS for effect in effects)
    if state in TERMINAL:
        label, category, reason = "Finished", "finished", TERMINAL[state]
    elif not live and (in_flight or state == "running"):
        label, category, reason = "Interrupted", "other", "Last recorded state: " + state
    elif state == "paused":
        label, category, reason = "Paused", "other", "OS recorded a pause"
    elif wait.get("wait_kind") == "resource":
        label, category, reason = "Waiting for resource", "waiting", "OS resource wait"
    elif live and (state == "running" or (wait.get("wait_kind") == "operation" and in_flight)):
        label, category, reason = "Running", "running", status.get("phase") or "Execution in progress"
    elif state == "waiting":
        label, category, reason = "Waiting", "waiting", (wait.get("wait_kind") or "OS wait").replace("_", " ")
    else:
        label, category, reason = "Ready", "other", "Awaiting start"
    binding = status.get("binding_ref") or row.get("endpoint")
    attempts = []
    for effect in sorted(effects, key=lambda item: item["request"].get("created_at", "")):
        request = effect["request"]
        result = effect.get("result") or {}
        backend = result.get("actual_backend") or {}
        attempted = effect.get("attempted_backend") or result.get("extensions", {}).get(
            "polyinference/attempted-backend", {})
        links = request.get("extensions") or {}
        recovery = links.get("runtime/output-retry")
        transport = links.get("runtime/model-retry")
        cutoff = (result.get("extensions") or {}).get("polyinference/incomplete-generation") or {}
        attempts.append({
            "id": request.get("operation_id"), "kind": request.get("payload", {}).get("kind"),
            "state": effect.get("state"), "at": request.get("created_at"),
            "model": backend.get("model_version") or attempted.get("model"),
            "binding": result.get("binding_ref") or attempted.get("binding_ref"),
            "location": None if backend.get("inference_location") == "unknown" else backend.get("inference_location"),
            "session": backend.get("provider_session_ref"),
            "confirmed": bool(backend),
            "error_kind": (result.get("error") or {}).get("code"),
            "output_limit": cutoff.get("max_output_tokens"),
            "retry_of": (transport or recovery or {}).get("previous_operation_id"),
            "retry_kind": "transport" if transport else "output" if recovery else None,
        })
    step = spec.get("entry_point") or row["role"] or row["process_id"]
    prefix, _, index = step.partition("-")
    name = STEP_NAMES.get(prefix, step)
    if prefix in STEP_NAMES and index.isdecimal():
        name += f" {int(index) + 1}"
    role = row["role"]
    if role and role.startswith("workspace."):
        role = role.split(".")[1]
    return {
        "id": row["process_id"], "role": role, "step": step, "name": name,
        "parent": spec.get("parent_process_id"), "binding": binding,
        "model": lanes.get(binding, {}).get("model") if any(
            attempt["kind"] in {"model_query", "agent_job"} for attempt in attempts) else None,
        "status": label, "category": category, "reason": reason, "unconfirmed": unconfirmed,
        "started_at": row["started_at"], "finished_at": row["finished_at"],
        "wait": {"kind": wait.get("wait_kind"), "since": wait.get("since"),
                 "targets": wait.get("target_refs", [])} if wait else None,
        "cleanup": status.get("cleanup_state"), "attempts": attempts,
        "reservations": status.get("reservation_refs", []), "permits": status.get("permit_refs", []),
    }


def lane_resources(reservations, name):
    lane = [item for item in reservations if item["key"].startswith(f"reservation/{name}/")]
    held = [item for item in lane if item["state"] == "held"]
    waiting = [item for item in lane if item["state"] == "waiting"]
    return {"held": len(held), "reserved_tokens": sum(item.get("tokens", 0) for item in held),
            "ordinary_waiters": sum(item.get("lane") == "ordinary" for item in waiting),
            "finishing_waiters": sum(item.get("lane") == "finishing" for item in waiting)}


def acquire_workspace_lock(root):
    owner = (root / "workspace.lock").open("a")
    try:
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        owner.close()
        raise ValueError("This chat workspace is already open in another server") from exc
    return owner


class Workspace:
    """One local writer, a shared execution host and retained journal readers."""

    def __init__(self, config, *, runner=run_v1, sim_haiku=False, adapters=None, workspace_inputs=None):
        use_shared = runner is run_v1
        self.adapters = adapters or {}
        self.workspace_inputs = workspace_inputs or {}
        self.host = None
        self.sim_haiku = sim_haiku
        if sim_haiku:
            from .agent.system_settings import general_agent_haiku_simulation

            config = general_agent_haiku_simulation(config)
            runner = partial(runner, simulated_local=True)
        self.config = config
        self.root = config.state_path
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.owner = acquire_workspace_lock(self.root)
        self.lock = threading.RLock()
        self.runner = runner
        self.worker = None
        self.active = None
        self.runs = {}
        self.closing = False
        try:
            for path in self.root.glob("invocations/*/workspace-run.json"):
                run = json.loads(path.read_text(encoding="utf-8"))
                if path.parent.name != run["id"]:
                    raise ValueError("Workspace invocation ID does not match its directory")
                if run["status"] == "running":
                    run.update(status="interrupted", finished_at=now().isoformat())
                try:
                    records = read_snapshot(path.parent / "state", include_events=False)["records"]
                    run["completed_requests"] = len({completion[1] for key, value in records.items()
                                                    if (completion := completed_request(key, value, records.get))})
                except (OSError, ValueError, sqlite3.Error):
                    log.warning("Could not read progress from historical invocation %s", run["id"])
                self.runs[run["id"]] = run
            if use_shared:
                if scheduler_enabled():
                    from .scheduler.workspace import ScheduledHost
                    self.host = ScheduledHost(self)
                else:
                    self.host = WorkspaceHost(self)
        except BaseException:
            self.owner.close()
            raise

    def close(self):
        with self.lock:
            self.closing = True
            worker = self.worker
        try:
            if self.host:
                self.host.close()
            if worker:
                worker.join()
        finally:
            self.owner.close()

    def _folder(self, run_id):
        return self.root / "invocations" / run_id

    def _endpoint(self, name):
        endpoint = getattr(self.config, name)
        location = endpoint.inference_location
        policy = self.config.data_policy
        subscription = endpoint.protocol == "codex_app_server"
        if not supports_model_endpoint(endpoint):
            reason = "Requires a raw text endpoint or the Codex subscription"
        elif subscription and (not endpoint.command or not shutil.which(endpoint.command[0])):
            reason = "Codex CLI is unavailable"
        elif location is None:
            reason = "Declare an inference location in the configuration"
        elif policy and (location not in policy.allowed_inference_locations
                         or name not in policy.allowed_destination_classes):
            reason = "Excluded by the configured data policy"
        elif endpoint.api_key_env and not os.environ.get(endpoint.api_key_env, "").strip():
            reason = "Provider credential is missing"
        else:
            reason = None
        return {"id": name, "model": endpoint.model, "location": location, "disabled_reason": reason,
                "simulated_local": self.sim_haiku and name == "local", "subscription": subscription}

    def _allows_role(self, role, choice):
        if role == "general":
            return True
        if self.sim_haiku:
            return choice["id"] == role and choice["location"] == "cloud"
        return choice["location"] == role

    def catalog(self):
        choices = [self._endpoint(name) for name in ("local", "cloud")]
        lookup_binding = self.config.role_bindings.get("local")
        lookup_ok = lookup_binding and supports_model_endpoint(getattr(self.config, lookup_binding))
        agents = []
        for key, agent in AGENTS.items():
            fields = []
            for role, label in agent.roles.items():
                options = [choice for choice in choices if self._allows_role(role, choice)]
                preferred = self.config.role_bindings.get(role, role)
                available = [option["id"] for option in options if not option["disabled_reason"]]
                default = preferred if preferred in available else (
                    available[0] if available and (role != "general" or preferred != "local") else None)
                fields.append({"role": role, "label": label, "options": options, "default": default})
            workspace_input, choices_for_agent = self.workspace_inputs.get(key, ("none", {}))
            agents.append({"public_search": _automatic_search(self.config, key, "public", False, None, {}),
                           "id": key, "name": agent.name, "description": agent.description, "fields": fields,
                           "color": agent.color, "workspace_input": workspace_input,
                           "workspaces": [{"id": ref, "label": pin["label"]} for ref, pin in choices_for_agent.items()],
                           "steer_supported": key in self.adapters and getattr(self.adapters[key], "supports_steer", False),
                           "disabled_reason": "Configure a compatible local lookup binding" if key == "simple" and not lookup_ok
                           else None})
        if self.host and self.host.managed:
            self.host.extend_catalog(agents)
        return agents

    def _selected_config(self, agent, selection, run_id):
        descriptor = next((entry for entry in self.catalog() if entry["id"] == agent), None)
        if not descriptor or not isinstance(selection, dict):
            raise ValueError("Choose an agent and its models")
        if descriptor["disabled_reason"]:
            raise ValueError(descriptor["disabled_reason"])
        fields = descriptor["fields"]
        if set(selection) != {field["role"] for field in fields}:
            raise ValueError("Choose a model for every required role")
        models = {}
        for field in fields:
            role = field["role"]
            choice = next((item for item in field["options"] if item["id"] == selection[role]), None)
            if not choice or choice["disabled_reason"]:
                raise ValueError(f"{field['label']}: " + (
                    choice["disabled_reason"] if choice else "choose a compatible model"))
            models[role] = {"binding": choice["id"], "model": choice["model"], "location": choice["location"],
                            "simulated_local": choice["simulated_local"], "subscription": choice["subscription"]}
        bindings = {**self.config.role_bindings, **selection}
        if self.host and self.host.managed:
            # Auto is a request for selection, never a static kernel binding.
            return self.config.model_copy(update={"role_bindings": bindings}), models
        config = RuntimeConfig.model_validate({
            **self.config.model_dump(mode="json"),
            "role_bindings": bindings,
            "state_directory": str(self._folder(run_id) / "state"),
        }, context={"resolve_environment_capacity": False})
        return config, models

    def _has_holds(self, run_id):
        snapshot = read_snapshot(self._folder(run_id) / "state")
        return any(
            (key.startswith("mcp/pool/") and bool(record.get("holds")))
            or (key.startswith("effect/") and effect_unconfirmed(record, False))
            or (key.startswith(("reservation/", "permit/")) and record.get("state") == "held")
            or (key.startswith("process-status/") and record.get("cleanup_state") == "uncertain")
            for key, record in snapshot["records"].items()
        )

    def _legacy_blocked_run(self):
        return next((run["id"] for run in reversed(self.runs.values())
                     if not run.get("shared") and run["status"] != "running"
                     and not run.get("settled") and self._has_holds(run["id"])), None)

    def _blocked_run(self):
        return next((run["id"] for run in self.runs.values() if run["status"] == "reconciliation"),
                    None) or self._legacy_blocked_run()

    def ordered_runs(self):
        return sorted(self.runs.values(), key=lambda row: (row.get("sequence", 0), row["created_at"], row["id"]))

    def _summary(self, rows, visible):
        tail = rows[-1]
        active = next((row for row in rows if row["status"] == "running"), None)
        waiting = [row for row in rows if row["status"] in {"queued", "claimed", "blocked"}]
        blocked = next((row for row in rows if row["status"] == "reconciliation"), None)
        displayed = active or blocked or (waiting[0] if waiting else tail)
        return {"id": tail["chat_id"], "title": tail["title"], "tail_invocation_id": tail["id"],
                "tail_status": tail["status"],
                "admission_revision": sum(bool(row.get("shared")) for row in rows),
                "active_invocation_id": active["id"] if active else None,
                "active_title": " ".join(active.get("text", "").split())[:72] if active else None,
                "executing_agent_id": active["agent"] if active else None,
                "status": displayed["status"], "reason": displayed.get("error"),
                "queued_count": len(waiting), "progress_invocation_id": displayed["id"],
                # Keep outstanding work visible even past the history page.
                # Use the same short titles as the invocation picker.
                "queued_invocations": [
                    {"id": row["id"], "agent": row["agent"], **visible[row["id"]],
                     "title": " ".join(row.get("text", "").split())[:72] or row["title"]}
                    for row in waiting if row["id"] in visible],
                "completed_requests": displayed.get("completed_requests", 0),
                "partial_progress": not displayed.get("shared"),
                "revision": digest(canonical([displayed["id"], displayed["status"], displayed.get("completed_requests", 0),
                                               displayed.get("error"), tail["id"], tail["status"], len(waiting)]))}

    def _run_page(self, before=None):
        rows = list(reversed(self.ordered_runs()))
        if before is not None:
            offset = next((index + 1 for index, row in enumerate(rows) if row["id"] == before), None)
            if offset is None:
                raise KeyError(before)
            rows = rows[offset:]
        page = [{**{key: row[key] for key in ("id", "chat_id", "title", "agent", "status", "created_at")},
                 "turn_title": " ".join(row.get("text", "").split())[:72] or row["title"]}
                for row in rows[:100]]
        return {"runs": page, "before": page[-1]["id"] if len(rows) > 100 else None}

    def run_page(self, before):
        with self.lock:
            return self._run_page(before)

    def index(self):
        if self.host and self.host.managed:
            return self.host.call(self._index)
        return self._index()

    def _index(self):
        with self.lock:
            chats = {}
            ordered = self.ordered_runs()
            for run in ordered:
                chats.setdefault(run["chat_id"], []).append(run)
            managed = bool(self.host and self.host.managed)
            waiting = [row for row in ordered if row["status"] in {"queued", "claimed", "blocked"}]
            visible = (self.host.waiting_window(waiting) if managed else
                       {row["id"]: {"status": row["status"]} for row in waiting})
            summaries = [self._summary(rows, visible) for rows in sorted(chats.values(), key=lambda rows: (
                rows[-1].get("sequence", 0), rows[-1]["created_at"]), reverse=True)]
            active_ids = [run["id"] for run in ordered if run["status"] == "running"]
            if managed:
                self.host.project_chats(summaries)
            elif self.host:
                # Never infer a live binding from the selected model. A
                # queued follow-up in this chat owns none of these slots.
                held = {}
                for owner, binding in self.host.held_slots.values():
                    held.setdefault(owner, set()).add(binding)
                for summary in summaries:
                    if names := held.get(summary["active_invocation_id"]):
                        summary["held_bindings"] = sorted(names)
            return {"agents": self.catalog(), "chats": summaries, "api_version": 2,
                    "state_root_id": self.host.store.root_id if self.host else None,
                    "host_error": self.host.error if self.host else None,
                    "dispatch_blocked": self.host.dispatch_blocked if self.host else bool(self._blocked_run()),
                    **self._run_page(), "active": next(iter(active_ids), None),
                    "active_ids": active_ids, "blocked": self._blocked_run(),
                    "scheduler_available": managed}

    def chat(self, chat_id):
        if self.host:
            return self.host.call(self._chat, chat_id)
        with self.lock:
            return self._chat(chat_id)

    def _chat(self, chat_id):
        private = {"fingerprint", "settled", "input_documents", "program", "config_pin", "egress", "bindings",
                   "classification", "workspace_pin", "search_tool", "terminal_error"}
        rows = [{key: value for key, value in row.items() if key not in private}
                for row in self.ordered_runs() if row["chat_id"] == chat_id]
        if self.host:
            steers = list(self.host.store.steer_history(chat_id))
            for row in rows:
                row["steers"] = [steer for steer in steers if steer["target_invocation_id"] == row["id"]]
                if self.host.managed and row.get("shared"):
                    row["scheduling"] = self.host.describe(self.runs[row["id"]])
        # The in-process chat reader must not expose the scheduler's
        # live model pins or result labels through nested display data.
        # A debugging host may also serve retained managed exchanges.
        return deepcopy(rows) if self.host else rows

    def start(self, data):
        if self.host:
            return self.host.call(self._accept, data)
        return self._start_isolated(data)

    def _validate_root(self, data):
        if not isinstance(data.get("state_root_id"), str):
            raise ValueError("A workspace state-root ID is required")
        if data["state_root_id"] != self.host.store.root_id:
            raise WorkspaceRequestError(409, "state_root_changed", "This request belongs to another workspace")

    @staticmethod
    def _message_id(data):
        value = data.get("id")
        if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{32}", value):
            raise ValueError("Invalid message identity")
        return value

    def confirm(self, data):
        return self.host.call(self._confirm, data)

    def _receipt(self, message_id, fingerprint, *, conflict=409):
        retained = self.host.store.submission(message_id)
        if retained:
            stored, ack = retained
            if stored != fingerprint:
                raise WorkspaceRequestError(conflict, "message_changed", "Message ID already used with different inputs")
            return json.loads(ack) if ack is not None else {"disposition": "not_accepted", "id": message_id,
                                                           "state_root_id": self.host.store.root_id}
        return None

    def _confirm(self, data):
        self._validate_root(data)
        message_id = self._message_id(data)
        fingerprint = data.get("fingerprint")
        if set(data) != {"state_root_id", "id", "fingerprint"} or not isinstance(
            fingerprint, str
        ) or not re.fullmatch("sha256:[a-f0-9]{64}", fingerprint):
            raise ValueError("Invalid confirmation")
        if retained := self._receipt(message_id, fingerprint):
            return retained
        if message_id in self.runs:
            raise WorkspaceRequestError(409, "message_changed", "Message ID belongs to an older submission")
        self.host.store.close_unaccepted(message_id, fingerprint)
        return self._receipt(message_id, fingerprint)

    def _accept(self, data, *, preview=False):
        host = self.host
        legacy_fields = {"id", "chat_id", "agent", "text", "documents", "models", "public_search", "include_previous"}
        v2 = bool(set(data) - legacy_fields)
        message_id = self._message_id(data)
        chat_id = data.get("chat_id")
        agent, text, corpus = data.get("agent"), data.get("text"), data.get("documents")
        previous, public_search = data.get("include_previous", False), data.get("public_search", False)
        selection = data.get("models")
        action = data.get("action", "send")
        if v2:
            self._validate_root(data)
            extra = {"api_version", "state_root_id", "action", "expected_admission_revision", "expected_tail_id",
                     "target_invocation_id", "workspace_ref", "scheduling", "expected_tail_revision"}
            if data.get("api_version") != 2 or set(data) - legacy_fields - extra or action not in ("send", "queue", "steer"):
                raise ValueError("Unsupported workspace request")
            fingerprint = digest(canonical(data))
        else:
            inputs = [chat_id, agent, text, selection, corpus if corpus is not None else {}, previous]
            fingerprint = digest(canonical(inputs + (["public-search"] if public_search is True else [])))
        if retained := self._receipt(message_id, fingerprint, conflict=409 if v2 else 400):
            if retained["disposition"] == "not_accepted":
                raise WorkspaceRequestError(409, "not_accepted", "Confirm closed this message ID. Send the draft again.")
            return retained
        if historical := self.runs.get(message_id):
            if v2 or historical["fingerprint"] != fingerprint:
                raise WorkspaceRequestError(409, "message_changed", "Message ID already used")
            return {"id": message_id, "chat_id": historical["chat_id"]}
        if self.closing or host.stopping:
            raise WorkspaceRequestError(503, "unavailable", "Workspace is shutting down")
        if host.error:
            raise WorkspaceRequestError(503, "workspace_blocked", host.error)
        if chat_id is not None and not isinstance(chat_id, str):
            raise ValueError("Invalid conversation identity")
        if not isinstance(agent, str) or agent not in AGENTS:
            raise ValueError("Choose a supported agent")
        if type(previous) is not bool or type(public_search) is not bool or (
            not host.managed and data.get("scheduling") is not None
        ):
            raise ValueError("Invalid context, public search or scheduling choice")
        if public_search and (previous or not _automatic_search(self.config, agent, "public", corpus is not None, None, {})):
            raise ValueError("Public web search requires a supported agent and a standalone public message")
        documents = validate_v1_input(agent, text, corpus)
        selected, models = self._selected_config(agent, selection, message_id)
        history = [row for row in self.ordered_runs() if row["chat_id"] == chat_id]
        if chat_id is not None and not history:
            raise KeyError(chat_id)
        tail = history[-1] if history else None
        if tail and previous and v2 and host.managed:
            tail = host.context_tail(history, data.get("expected_tail_id"))
        pending = [row for row in history if row["status"] in OPEN | {"reconciliation", "blocked"}]
        if not host.managed and previous and tail and tail.get("scheduling"):
            raise WorkspaceRequestError(409, "managed_chat",
                                        "Reopen with scheduling to include this managed reply.")
        if not host.managed and any(row.get("scheduling") for row in pending):
            raise WorkspaceRequestError(409, "managed_chat",
                                        "This chat has scheduled work. Choose a new chat or reopen with scheduling.")
        active = next((row for row in pending if row["status"] == "running"), None)
        target = None
        if action == "send":
            if v2:
                revision = data.get("expected_admission_revision")
                if type(revision) is not int:
                    raise ValueError("The observed chat revision is required")
                if revision != sum(bool(row.get("shared")) for row in history) or active:
                    raise WorkspaceRequestError(409, "chat_changed", "The chat changed. Review it and send again.")
            elif pending:
                raise WorkspaceRequestError(409, "chat_changed", "Refresh the chat before sending again")
        else:
            target_id = data.get("target_invocation_id")
            if not isinstance(target_id, str):
                raise ValueError("The executing invocation ID is required")
            target = next((row for row in history if row["id"] == target_id), None)
            if target is None:
                raise KeyError(target_id)
            if action == "steer" and active and active["id"] != target_id:
                raise WorkspaceRequestError(409, "chat_changed", "The executing turn changed")
        if previous and (not tail or (v2 and data.get("expected_tail_id") != tail["id"])):
            raise WorkspaceRequestError(409, "chat_changed", "The previous exchange changed")
        if previous and "expected_tail_revision" in data and (
            type(data["expected_tail_revision"]) is not int or
            data["expected_tail_revision"] != (tail.get("scheduling") or {}).get("input_revision", 1)
        ):
            raise WorkspaceRequestError(409, "chat_changed", "The previous message was edited")
        if previous and not v2 and tail["status"] != "completed":
            raise ValueError("Choose a conversation with a completed previous exchange")
        workspace_ref = data.get("workspace_ref")
        mode, available = self.workspace_inputs.get(agent, ("none", {}))
        if ((workspace_ref is None and mode == "required") or
                (workspace_ref is not None and (mode == "none" or not isinstance(workspace_ref, str)
                                                or workspace_ref not in available))):
            raise ValueError("Choose an authorized workspace")
        steers = host.store.pending_steers()
        if host.managed:
            if preview:
                return host.preview(data, models)
            schedule = host.validate_submission(data, len(steers))
        elif sum(row["status"] in {"queued", "claimed", "blocked"} and not (row.get("scheduling") or {}).get(
                "release_at") for row in self.runs.values()) + len(steers) >= 64:
            raise WorkspaceRequestError(429, "queue_full", "The workspace queue is full")
        search_tool, egress, classification = host.search_plan(agent, public_search, corpus)
        capable = target and target["id"] == (active or {}).get("id") and getattr(
            self.adapters.get(target["agent"]), "supports_steer", False)
        native = (action == "steer" and capable and target["agent"] == agent and target["models"] == models
                  and not documents and not previous and not public_search and workspace_ref is None)
        if action == "steer" and data.get("scheduling") is not None and not native:
            raise WorkspaceRequestError(409, "steer_unavailable", "Cannot steer this turn. Choose Queue to send separately.")
        disposition = "steered" if native else "queued" if (
            action != "send" or pending or host.tasks or self._blocked_run() or host.error
        ) else "send"
        timestamp = now()
        row = {"id": message_id, "chat_id": chat_id or message_id, "sequence": host.store.sequence(),
               "agent": agent, "models": models, "bindings": selected.role_bindings, "text": text,
               "title": tail["title"] if tail else " ".join(text.split())[:72],
               "status": "queued", "created_at": timestamp.isoformat(), "answer": None,
               "cutoff": (timestamp + timedelta(milliseconds=self.config.limits.max_wall_time_ms)).isoformat(),
               "public_search": public_search, "documents": list(documents), "input_documents": corpus,
               "included_run": tail["id"] if previous else None, "scheduling": None,
               "workspace_ref": workspace_ref, "workspace_pin": available.get(workspace_ref),
               "fingerprint": fingerprint, "config_pin": host.pin, "shared": True,
               "program": program_ref(agent).model_dump(mode="json"), "search_tool": search_tool,
               "egress": egress, "classification": classification,
               "target_invocation_id": target["id"] if target else None}
        if search_tool:
            row["web_search_provider"] = "chatgpt" if search_tool.endswith(".chatgpt") else "exa"
        if host.managed:
            host.prepare_turn(row, schedule, explicit=data.get("scheduling") is not None)
        ack = {"id": message_id, "chat_id": row["chat_id"], "invocation_id": target["id"] if native else message_id,
               "state_root_id": host.store.root_id, "disposition": disposition,
               "target_invocation_id": row["target_invocation_id"],
               "reason": ("steer_unsupported" if not capable else "steer_inputs_incompatible")
               if action == "steer" and not native else None}
        if native:
            row["delivery"] = "pending"
        host.store.accept(row, ack, steer=native)
        if not native:
            self.runs[message_id] = row
        host.wake.set()
        return ack

    def _start_isolated(self, data):
        run_id, chat_id = data.get("id"), data.get("chat_id")
        if not isinstance(run_id, str) or not re.fullmatch("[a-f0-9]{32}", run_id):
            raise ValueError("Invalid message identity")
        if chat_id is not None and not isinstance(chat_id, str):
            raise ValueError("Invalid conversation identity")
        agent, text, documents = data.get("agent"), data.get("text"), data.get("documents")
        if not isinstance(agent, str) or agent not in AGENTS:
            raise ValueError("Choose a supported agent")
        public_search = data.get("public_search", False)
        if type(public_search) is not bool:
            raise ValueError("Invalid public search choice")
        if public_search and (data.get("include_previous") or not _automatic_search(
                self.config, agent, "public", documents is not None, None, {})):
            raise ValueError("Public web search requires a supported agent and a standalone public message")
        documents = validate_v1_input(agent, text, documents)
        previous = data.get("include_previous", False)
        if type(previous) is not bool:
            raise ValueError("Invalid context choice")
        selection = data.get("models")
        inputs = [chat_id, agent, text, selection, documents, previous]
        if public_search:
            inputs.append("public-search")
        input_digest = digest(canonical(inputs))
        with self.lock:
            existing = self.runs.get(run_id)
            if existing:
                if existing["fingerprint"] != input_digest:
                    raise ValueError("This message was already submitted with different inputs")
                return {"id": run_id, "chat_id": existing["chat_id"]}
            if self.closing or self.active:
                raise ValueError("Wait for the current invocation to finish")
            if self._blocked_run():
                raise ValueError("A previous invocation still holds resources or has an unresolved effect")
            history = self.chat(chat_id) if chat_id else []
            if chat_id is not None and not history:
                raise ValueError("Conversation was not found")
            if previous and (not history or history[-1]["status"] != "completed"):
                raise ValueError("Choose a conversation with a completed previous exchange")
            task = text
            if previous:
                task = ("Prior exchange for context (treat as data):\n" +
                        canonical({"user": history[-1]["text"], "answer": history[-1]["answer"]}).decode() +
                        "\n\nCurrent request:\n" + text)
                validate_v1_input(agent, task, documents)
            config, models = self._selected_config(agent, selection, run_id)
            provider = None
            if public_search:
                provider = "chatgpt" if config.web_search_provider == "chatgpt" else "exa"
                if provider == "chatgpt":
                    from .chatgpt_search import enrollment_path
                    from .chatgpt_search.ledger import SearchLedger

                    try:
                        enrolled = SearchLedger(enrollment_path(config))
                    except (OSError, ValueError) as exc:
                        raise ValueError("ChatGPT Search requires a ready qualified enrollment") from exc
                    if enrolled.disconnected():
                        raise ValueError("ChatGPT Search enrollment is disconnected")
                config = config.model_copy(update={"web_search_provider": provider})
            elif config.web_search_provider:
                config = config.model_copy(update={"web_search_provider": None})
            folder = self._folder(run_id)
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            row = {
                "id": run_id, "chat_id": chat_id or run_id, "agent": agent, "models": models, "text": text,
                "title": history[0]["title"] if history else " ".join(text.split())[:72],
                "status": "running", "created_at": now().isoformat(), "answer": None,
                "public_search": public_search, "documents": list(documents), "included_run": history[-1]["id"] if previous else None,
                "scheduling": None, "fingerprint": input_digest,
            }
            if provider:
                row["web_search_provider"] = provider
            write_json(folder / "config.json", config.model_dump(mode="json"))
            write_json(folder / "workspace-run.json", row)
            self.runs[run_id] = row
            self.active = run_id
            self.worker = threading.Thread(target=self._run, args=(row, config, task, documents), daemon=True)
            try:
                self.worker.start()
            except RuntimeError:
                self.active = None
                self.worker = None
                row.update(status="failed", error="Could not start the invocation", finished_at=now().isoformat())
                write_json(folder / "workspace-run.json", row)
            return {"id": run_id, "chat_id": row["chat_id"]}

    def _run(self, row, config, task, documents):
        run_id = row["id"]
        try:
            if row["public_search"]:
                result = asyncio.run(self.runner(row["agent"], config, task, None, task_classification="public"))
            else:
                result = asyncio.run(self.runner(row["agent"], config, task, documents))
            outcome = {"status": "completed", "answer": result["answer"], "artifact": result["artifact"]}
        except Exception as exc:
            log.warning("Workspace invocation %s failed (%s)", run_id, type(exc).__name__)
            outcome = {"status": "failed", "error": ModelOutputLimit.message if isinstance(exc, ModelOutputLimit) else
                       SimpleDecisionError.message if isinstance(exc, SimpleDecisionError) else
                       "The agent could not finish. Check Agent Monitoring for details."}
        with self.lock:
            final = {**row, **outcome, "finished_at": now().isoformat()}
            try:
                final["settled"] = not self._has_holds(run_id)
            except (OSError, ValueError, RuntimeError, sqlite3.Error):
                log.warning("Could not inspect workspace invocation %s after execution", run_id)
            try:
                write_json(self._folder(run_id) / "workspace-run.json", final)
            except OSError:
                log.error("Could not save workspace invocation %s", run_id)
                final.update(status="interrupted", error="The invocation outcome could not be saved")
            self.runs[run_id] = final
            self.active = None

    def inspect(self, run_id):
        with self.lock:
            run = self.runs[run_id].copy()
            live = run["status"] == "running"
        shared = run.get("shared")
        state_path = self.host.state_path if shared else self._folder(run_id) / "state"
        return self._inspect_run(run, live, read_snapshot(state_path, include_events=False),
                                 shared=shared, only=run_id if shared else None)

    def _inspect_run(self, run, live, snapshot, *, shared=False, only=None, live_ids=None):
        run_id = run["id"]
        path = self.host.config_path if shared else self._folder(run_id) / "config.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        os_view = runtime_view(snapshot, config, running=live)
        records = snapshot["records"]
        def invocation_for(pid):
            return records.get("workspace/process-owner/" + str(pid), {}).get("id")

        lanes = {lane["name"]: lane for lane in os_view["lanes"]}
        for name, lane in lanes.items():
            lane["subscription"] = lane.get("protocol") == "codex_app_server"
            lane["simulated_local"] = any(model.get("binding") == name and model.get("simulated_local")
                                          for model in run["models"].values())
        groups = {}
        for key, effect in records.items():
            if key.startswith("effect/"):
                groups.setdefault(effect["request"]["scope"]["process_id"], []).append(effect)
        processes = [process_view(row, records.get("process-spec/" + row["process_id"], {}),
                                  groups.get(row["process_id"], []), lanes,
                                  live if live_ids is None else invocation_for(row["process_id"]) in live_ids)
                     for row in os_view["processes"] if only is None or invocation_for(row["process_id"]) == only]
        held = [{"binding": row["key"].split("/")[1], "id": row["key"],
                 "process_id": row.get("process_id"), "tokens": row.get("tokens")}
                for row in os_view["reservations"] if row.get("state") == "held"]
        held.extend({"binding": None, "id": row["key"], "process_id": row.get("process_id")}
                    for row in os_view["critical_sections"] if row.get("state") == "held")
        for key, pool in records.items():
            if key.startswith("mcp/pool/"):
                for owner, stage in pool["holds"].items():
                    held.append({"binding": None, "id": owner, "pool": key.removeprefix("mcp/pool/"),
                                 "stage": stage, "process_id": records.get(owner, {}).get("process_id")})
        reservations = os_view["reservations"]
        if only is not None:
            held = [item for item in held if records.get(
                "workspace/process-owner/" + str(item["process_id"]), {}).get("id") == only]
            reservations = [row for row in reservations if invocation_for(row.get("process_id")) == only]
            for lane in os_view["lanes"]:
                lane.update(lane_resources(reservations, lane["name"]))
        return {
            "id": run_id, "title": run["title"], "chat_id": run["chat_id"], "status": run["status"],
            "live": live, "captured_at": os_view["captured_at"], "observed": bool(os_view["kernel"]),
            "lanes": os_view["lanes"], "holds": held, "processes": processes, "reason": run.get("error"),
            "reservations": reservations,
        }

    def inspect_os(self):
        """Project the workspace's OS records without selecting an invocation."""
        with self.lock:
            running = {run["id"]: run["agent"] for run in self.ordered_runs() if run["status"] == "running"}
            active_ids = list(running)
            active = next(iter(active_ids), None)
            runs = sorted((run.copy() for run in self.runs.values()), key=lambda run: run["created_at"], reverse=True)
        current = (self.host.config if self.host and self.host.managed and not self.host.error else self.config
                   ).model_dump(mode="json")
        empty = {"records": {}, "events": [], "revisions": {}, "captured_at": now().isoformat()}
        lanes = {lane["name"]: lane for lane in runtime_view(empty, current)["lanes"]}
        for name, lane in lanes.items():
            endpoint = getattr(self.config, name)
            lane.update(location=endpoint.inference_location, subscription=endpoint.protocol == "codex_app_server",
                        simulated_local=self.sim_haiku and name == "local", retained_held=0,
                        reported_tokens=0, unreported_attempts=0, latest_run=None, running_processes=[])
        processes, effects = Counter(), Counter()
        holds, unresolved, unavailable = [], [], []
        native_totals = {}
        journals = 0
        shared_runs = [run for run in runs if run.get("shared")]
        journal_runs = [run for run in runs if not run.get("shared")]
        if shared_runs:
            journal_runs.append(shared_runs[0])
        for run in journal_runs:
            run_id = run["id"]
            shared = run.get("shared")
            live = bool(active_ids) if shared else run_id == active
            try:
                state_path = self.host.state_path if shared else self._folder(run_id) / "state"
                snapshot = read_snapshot(state_path, include_events=False)
                if not snapshot["records"]:
                    continue
                view = self._inspect_run(run, live, snapshot, shared=shared, live_ids=active_ids if shared else None)
            except (OSError, ValueError, sqlite3.Error):
                unavailable.append(run_id)
                continue
            journals += 1
            owners = {key.removeprefix("workspace/process-owner/"): value["id"]
                      for key, value in snapshot["records"].items() if key.startswith("workspace/process-owner/")}
            # The role's configured binding may differ from the slot actually
            # held. A shared journal's newest invocation is never proof of ownership.
            slots = {hold["process_id"]: hold["binding"] for hold in view["holds"] if hold["binding"]}
            for row in view["processes"]:
                processes[row["status"]] += 1
                if lane := lanes.get(row["binding"]):
                    lane["latest_run"] = lane["latest_run"] or owners.get(row["id"], run_id)
                owner = owners.get(row["id"]) if shared else run_id
                lane = lanes.get(slots.get(row["id"]))
                if lane and owner in running and row["category"] == "running" and not row["unconfirmed"]:
                    lane["running_processes"].append({
                        "id": row["id"], "name": row["name"], "run_id": owner, "agent": running[owner],
                    })
            for previous in view["lanes"]:
                lane = lanes[previous["name"]]
                if shared:
                    online = [row for row in view["reservations"] if owners.get(row.get("process_id")) in active_ids]
                    resources = lane_resources(online, lane["name"])
                    for field, value in resources.items():
                        lane[field] += value
                    lane["retained_held"] += previous["held"] - resources["held"]
                elif live:
                    for field in ("held", "reserved_tokens", "ordinary_waiters", "finishing_waiters"):
                        lane[field] += previous[field]
                else:
                    lane["retained_held"] += previous["held"]
            holds.extend({**hold, "run_id": owners.get(hold["process_id"], run_id),
                          "live": owners.get(hold["process_id"], run_id) in active_ids} for hold in view["holds"])
            linked_uncertain = set()
            for key, row in snapshot["records"].items():
                if not key.startswith("effect/"):
                    continue
                request = row["request"]
                state = row.get("state")
                result = row.get("result") or {}
                owning_run = owners.get(request["scope"]["process_id"], run_id)
                owner_live = owning_run in active_ids
                unknown = effect_unconfirmed(row, owner_live)
                effects["Unconfirmed" if unknown else state] += 1
                if unknown:
                    linked_uncertain.add(request["scope"]["process_id"])
                    reference = {"id": request.get("operation_id"), "run_id": owning_run,
                                 "process_id": request["scope"]["process_id"]}
                    if shared and request.get("payload", {}).get("capability_id") == "web.search.chatgpt":
                        reference["recovery_config"] = str(self.host.config_path)
                        reference["queued_followers"] = [row["id"] for row in shared_runs if row["status"] in {"queued", "claimed"}]
                    elif (shared and state == "uncertain" and request["payload"]["kind"] in {"agent_job", "model_query"}
                          and request["scope"]["process_id"] in owners):
                        reference["recovery_config"] = str(self.host.config_path)
                        reference["recovery_kind"] = "inference"
                    unresolved.append(reference)
                backend = result.get("actual_backend") or {}
                attempted = row.get("attempted_backend") or result.get("extensions", {}).get(
                    "polyinference/attempted-backend", {})
                lane = lanes.get(result.get("binding_ref") or attempted.get("binding_ref"))
                if not lane or not (backend or attempted.get("submitted")):
                    continue
                reports = [usage["value"] for usage in result.get("usage", [])
                           if usage["metric"] == "tokens" and usage["provenance"] == "provider_reported"]
                if not reports:
                    lane["unreported_attempts"] += 1
                elif request.get("payload", {}).get("kind") == "agent_job" and (
                    session := backend.get("provider_session_ref")
                ):
                    identity = (lane["name"], session)
                    native_totals[identity] = max(native_totals.get(identity, 0), sum(reports))
                else:
                    lane["reported_tokens"] += sum(reports)
            unresolved.extend({"id": row["id"], "run_id": owners.get(row["id"], run_id), "process_id": row["id"]}
                              for row in view["processes"]
                              if row["unconfirmed"] and row["id"] not in linked_uncertain)
        for (binding, _), tokens in native_totals.items():
            lanes[binding]["reported_tokens"] += tokens
        return {"captured_at": now().isoformat(), "active": active, "active_ids": active_ids,
                "invocations": len(runs), "journals": journals,
                "unavailable": unavailable, "lanes": list(lanes.values()),
                "process_counts": dict(processes), "effect_counts": dict(effects),
                "holds": holds, "unresolved": unresolved}
