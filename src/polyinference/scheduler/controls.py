"""Local, revision-checked workspace controls. No model requests in preview or monitoring."""

from __future__ import annotations

from copy import deepcopy
from datetime import timedelta
from heapq import nsmallest

from pydantic import ValidationError

from ..contracts import ArtifactRef
from ..general_agents.os_v1 import validate_v1_input
from ..mcp_contracts import classification_max
from ..primitives import canonical, digest, now
from ..runtime.mcp_deadline import MCPDeadline
from ..ui_workspace_host import OPEN
from ..ui_workspace_store import WorkspaceRequestError
from .graphs import managed_program_ref
from .observations import after_reply, attempts_by_objective, details, document_matches, routes
from .policy import PRIORITIES, priority_level
from .routing import Router, RouteRequest
from .routing.config import TIERS, model_tier
from .timing import (
    TIMING_FIELDS,
    Schedule,
    advance,
    catch_up,
    eligible_seconds,
    has_successor,
    parse_time,
    revised_timing,
    series_preview,
    wait_end,
)

FIRST = {"simple": ("general", "decide-0"), "supervisor": ("cloud", "plan"),
         "research": ("cloud", "plan"), "writer": ("cloud", "brief")}
MAX_SCHEDULED = 4096
MAX_WAITING = 64


def _schedule(data):
    try:
        return Schedule.model_validate(data.get("scheduling") if data.get("scheduling") is not None else {})
    except ValidationError as exc:
        error = exc.errors(include_input=False)[0]
        field = ".".join(map(str, error["loc"]))
        raise ValueError(f"{field or 'Schedule'}: {error['msg']}") from None


def planned(row):
    settings = row.get("scheduling") or {}
    return settings.get("release_at") and not settings.get("activated")


def workspace_label(label, pin):
    """An adapter's authorized workspace can narrow a route, never widen it."""
    if pin is None:
        return label
    if label == "public":
        raise ValueError("Public search requires a standalone message without a workspace")
    try:
        return classification_max(label, pin.get("classification", "project"))
    except (KeyError, TypeError):
        raise ValueError("Invalid workspace classification") from None


def _visible(settings):
    return {key: settings.get(key) for key in (
        "priority", "target_at", "release_at", "expires_at", "stop_sending_at", "revision",
        "repeat", "interval_minutes", "count", "until_cancelled", "remaining", "missed", "occurrence", "timezone",
        "input_revision", "target_met", "included_occurrence")}


class WorkspaceControls:
    def extend_catalog(self, agents):
        routes = self.dispatcher.router.nodes if self.dispatcher else {}
        for agent in agents:
            if agent["workspace_input"] == "required":
                agent["public_search"] = False
            for field in agent["fields"]:
                options = field["options"]
                for name in sorted(set(getattr(self.config, "routes", {})) - {"local", "cloud"}):
                    choice = self.workspace._endpoint(name)
                    if self.workspace._allows_role(field["role"], choice):
                        options.append(choice)
                for choice in options:
                    route = routes.get(choice["id"])
                    if route:
                        choice["billing"] = route.billing
                        choice["tier"] = TIERS.get(route.route.bracket)
                        if model_tier(route.endpoint) == 0:
                            choice["disabled_reason"] = "Terra excluded from managed inference"
                options[:] = [o for o in options if o.get("disabled_reason") != "Terra excluded from managed inference"]
                available = [o for o in options if not o.get("disabled_reason")]
                if available:
                    options.append({"id": "auto", "model": "Auto", "location": "eligible providers",
                                    "disabled_reason": None, "simulated_local": False, "subscription": False})
                    field["default"] = "auto"

    def check(self, data):
        self.workspace._validate_root(data)
        if self.store.submission(self.workspace._message_id(data)):
            raise WorkspaceRequestError(409, "message_changed", "Use a fresh message ID for preview")
        return self.workspace._accept(data, preview=True)

    def _approved(self, agent):
        descriptor = next(a for a in self.workspace.catalog() if a["id"] == agent)
        return {
            field["role"]: [o["id"] for o in field["options"] if o["id"] != "auto" and not o["disabled_reason"]]
            for field in descriptor["fields"]
        }

    def _check_queue_revision(self, data):
        # A queued head may now be running. That is still the same chat.
        # An intervening admission changes the visible order and needs review.
        if data.get("action") == "queue" and "expected_admission_revision" in data:
            expected = data["expected_admission_revision"]
            # The original v2 client reused its new-chat zero on Queue.
            # Only Send interpreted that field. Queue still pins its target
            # and, when including a previous exchange, the actual tail.
            if "scheduling" not in data and type(expected) is int and expected == 0:
                return
            count = sum(bool(row.get("shared")) for row in self.workspace.runs.values()
                        if row["chat_id"] == data.get("chat_id"))
            if type(expected) is not int or expected != count:
                raise WorkspaceRequestError(409, "chat_changed", "The chat changed. Review it and queue again.")

    def _pin_input(self, data, schedule, at):
        prior = self.workspace.runs.get(data.get("expected_tail_id")) if data.get("include_previous") else None
        settings = (prior.get("scheduling") or {}) if prior else {}
        expected = schedule.included_occurrence
        if not settings.get("repeat"):
            if expected is not None:
                raise ValueError("included_occurrence requires a linked recurring reply")
            return schedule
        # A receipt can move to a later turn without changing its text or
        # chat position. Older clients can omit the number only while the
        # receipt still unambiguously refers to its original occurrence.
        current = settings["occurrence"]
        if ((expected is None and settings.get("missed")) or (expected is not None and expected != current)
                or planned(prior) and catch_up(settings, at)["occurrence"] != current):
            raise WorkspaceRequestError(409, "chat_changed", "The selected occurrence changed. Review the latest reply.")
        return schedule.model_copy(update={"included_occurrence": current})

    def preview(self, data, models):
        self._check_queue_revision(data)
        at = now()
        settings = self._pin_input(data, _schedule(data), at)
        occurrence = self._occurrence(settings, at, data["id"])
        release = parse_time(occurrence.get("release_at"))
        expiry = self._expiry(occurrence, at)
        stop = min(parse_time(occurrence.get("stop_sending_at")) or expiry, expiry)
        choices = []
        router = self.dispatcher.router if self.dispatcher else Router(self.config)
        future = self.dispatcher.forecast(at, preview=True) if self.dispatcher else ()
        approved = self._approved(data["agent"])
        prior = self.workspace.runs.get(data.get("expected_tail_id")) if data.get("include_previous") else None
        _, catalog = self.workspace.workspace_inputs.get(data["agent"], ("none", {}))
        label = workspace_label("public" if data.get("public_search") else "project",
                                catalog.get(data.get("workspace_ref")))
        label = self._input_label(label, prior)
        for role, model in models.items():
            binding = model["binding"]
            locations = () if role == "general" else ("cloud" if self.workspace.sim_haiku else role,)
            phase = FIRST[data["agent"]][1] if role != "local" else {
                "supervisor": "work-0", "research": "extract-0", "writer": "draft-0"
            }.get(data["agent"], "decide-0")
            decision = router.choose(RouteRequest(
                objective_id=data["id"], process_id="preview", role=role, phase=phase,
                bindings=tuple(approved[role]),
                binding=binding if binding != "auto" else None, priority=priority_level(settings.priority),
                scheduled=release is not None, start=release,
                background=settings.priority == "low",
                target=parse_time(occurrence.get("target_at")), expires=expiry, cutoff=stop,
                classification=label, locations=locations,
                input_tokens=(len(data["text"].encode()) + 3) // 4,
            ), future=future)
            for item in routes(router, decision):
                unavailable = self.workspace._endpoint(item["id"])["disabled_reason"]
                choices.append({**item, "role": role,
                                "eligible": not unavailable and item["state"] in {"run", "wait"},
                                "reason": f"{role} · {item['billing']} · bracket {item['bracket']} · "
                                          f"{unavailable or item['reason']}"})
        return {"message": "Configured routes only. Shared quotas and spending limits apply. "
                + "Credentials, full inputs and capacity are checked again at dispatch. "
                + ("Pending reply restrictions can narrow these choices. " if prior and prior["status"] in OPEN else "")
                + ("Includes public search. " if data.get("public_search") else "")
                + ("Scheduled High or Top can use protected quota." if settings.priority in ("high", "top")
                   and settings.release_at else "No protected quota requested."),
                "routes": choices, "scheduling": settings.model_dump(mode="json", exclude_none=True),
                "window": {**{key: occurrence.get(key) for key in ("release_at", "target_at", "stop_sending_at")},
                           "expires_at": expiry.isoformat(), "missed": occurrence.get("missed", 0),
                           **series_preview(occurrence, expiry=lambda run: self._expiry(run, at))}}

    @staticmethod
    def _occurrence(settings, at, id):
        occurrence = catch_up(settings.initial(id, 0), at)
        for key in ("stop_sending_at", "expires_at"):
            if occurrence.get(key) and parse_time(occurrence[key]) <= at:
                raise ValueError("The request window has already closed")
        return occurrence

    def validate_submission(self, data, steers):
        self._check_queue_revision(data)
        requested = _schedule(data)
        if data.get("action") == "steer" and requested.model_fields_set - {"priority"}:
            raise ValueError("A steering correction cannot start a scheduled task")
        at = now()
        self._occurrence(requested, at, data["id"])
        if data.get("chat_id") in self._expire(at):
            raise WorkspaceRequestError(409, "chat_changed", "A repeat was added. Review the latest chat.")
        requested = self._pin_input(data, requested, at)
        # A series owns one calendar slot from acceptance until its last
        # occurrence settles. Activation, pause and restart do not move it
        # into the ordinary queue or open a hole for its successor.
        waiting, calendar = steers, 0
        for row in self.workspace.runs.values():
            if (row.get("scheduling") or {}).get("release_at"):
                if row["status"] in OPEN or row["status"] in {"blocked", "reconciliation"}:
                    calendar += 1
            elif row["status"] in {"queued", "claimed", "blocked"}:
                waiting += 1
        if requested.release_at and calendar >= MAX_SCHEDULED:
            raise WorkspaceRequestError(429, "queue_full", "The workspace calendar is full")
        if not requested.release_at and waiting >= MAX_WAITING:
            raise WorkspaceRequestError(429, "queue_full", "The workspace queue is full")
        return requested

    def _input_label(self, label, prior, *, verify=False):
        """The preceding user text and reply each carry their own restrictions."""
        if prior is None:
            return label
        if prior["status"] != "completed":
            if verify:
                raise ValueError("Previous exchange unavailable")
            return classification_max(label, prior.get("classification", "restricted"))
        try:
            ref = ArtifactRef.model_validate(prior["artifact"])
            if verify and (ref.scope.model_copy(update={"process_id": None}) != self.runtime.scope or
                           self.runtime.artifacts.read(ref) != prior["answer"].encode()):
                raise ValueError("Previous exchange changed")
            return classification_max(label, prior["classification"], ref.classification)
        except (ValueError, KeyError):
            if verify:
                raise
            # A malformed legacy record cannot promise a less restrictive
            # destination or prevent independent turns from being admitted.
            return "restricted"

    def prepare_turn(self, row, schedule, *, explicit):
        self._idle = None
        # In-process callers may reuse the same mapping for another chat
        # after acknowledgment. Keep the validated text references in our
        # own mapping so the live turn and its journal stay identical.
        if row["input_documents"] is not None:
            row["input_documents"] = dict(row["input_documents"])
        row["workspace_pin"] = deepcopy(row["workspace_pin"])
        label = workspace_label(row["classification"], row["workspace_pin"])
        prior = self.workspace.runs.get(row["included_run"])
        row["classification"] = self._input_label(label, prior)
        row["program"] = managed_program_ref(row["agent"]).model_dump(mode="json")
        settings = schedule.initial(row["id"], row["sequence"])
        settings = catch_up(settings, parse_time(row["created_at"]))
        settings.update(explicit=explicit, input_revision=1, approved=self._approved(row["agent"]))
        if prior:
            self._check_links = True
            if (prior.get("scheduling") or {}).get("repeat"):
                settings["included_occurrence"] = prior["scheduling"]["occurrence"]
        if schedule.priority == "top":
            settings["top_order"] = self._next_top()
        row["scheduling"] = settings
        self._set_window(row, parse_time(row["created_at"]))

    def _expiry(self, settings, at):
        start = max(parse_time(settings.get("release_at")) or at, at)
        cutoff = start + timedelta(milliseconds=self.config.limits.max_wall_time_ms)
        return min(cutoff, parse_time(settings.get("expires_at")) or cutoff)

    def _set_window(self, row, at):
        s = row["scheduling"]
        release = parse_time(s.get("release_at"))
        s["activated"] = not release or release <= at
        cutoff = self._expiry(s, at)
        row["cutoff"] = cutoff.isoformat()
        # A future occurrence can outlive this boot. Its elapsed allowance
        # starts on activation and travels with that occurrence alone.
        if s["activated"]:
            expiry = MCPDeadline.start(cutoff, recorded_at=at)
            s["expiry_clock"] = expiry.fields()
            stop = parse_time(s.get("stop_sending_at"))
            if stop and stop < cutoff:
                s["send_clock"] = expiry.clip(stop).fields()

    @staticmethod
    def waiting_window(rows):
        """Keep the agent index bounded. The full calendar lives in OS Monitoring."""
        def order(row):
            return (1, parse_time(row["scheduling"]["release_at"])) if planned(row) else (0, None)

        visible = {}
        for row in nsmallest(MAX_WAITING, rows, key=order):
            item = visible[row["id"]] = {"status": row["status"]}
            settings = row.get("scheduling") or {}
            if row["status"] == "blocked":
                continue
            if settings.get("cancelled"):
                item["status"] = "cancelling"
            elif settings.get("paused"):
                item["status"] = "paused"
            elif planned(row):
                item.update(status="scheduled", release_at=settings["release_at"])
        return visible

    def project_chats(self, summaries):
        series = {}
        recent = {}
        executing = {}
        if self.dispatcher:
            for step in self.dispatcher.active.values():
                if step.request and step.decision and step.started and not step.replay:
                    route = self.dispatcher.router.nodes.get(step.decision.binding)
                    if route:
                        executing[step.job.id] = f"{route.name} · {route.endpoint.model}"
        for row in self.workspace.runs.values():
            settings = row.get("scheduling") or {}
            if settings.get("repeat"):
                totals = series.setdefault(settings["series"], {"answers": 0, "calls": 0})
                totals["answers"] += int(row["status"] == "completed")
                totals["calls"] += row.get("completed_requests", 0)
                if row["status"] == "completed":
                    previous = recent.get(settings["series"])
                    if not previous or row["sequence"] > previous["sequence"]:
                        recent[settings["series"]] = row
        for summary in summaries:
            row = self.workspace.runs[summary["progress_invocation_id"]]
            if row.get("shared"):
                item = self.describe(row)
                if item.get("repeat"):
                    summary["series_totals"] = series.get(row["scheduling"]["series"])
                tail = self.workspace.runs[summary["tail_invocation_id"]]
                prior = recent.get((tail.get("scheduling") or {}).get("series"))
                if tail["status"] == "failed":
                    prior = self.workspace.runs.get(tail.get("included_run"))
                if prior and self._prior_occurrence(tail, prior):
                    summary["prior_occurrence"] = prior["id"]
                # The sidebar refreshes even when no monitor is visible.
                # Keep step metrics and detailed windows on the turn itself.
                summary["scheduling"] = {key: item[key] for key in (
                    "status", "reason", "priority", "effective_priority", "actions", "repeat", "occurrence",
                    "release_at", "interval_minutes", "revision", "input_revision",
                )}
                if row["id"] in executing:
                    summary["scheduling"]["provider"] = executing[row["id"]]
                elif item["status"] == "waiting" and (provider := item.get("provider")):
                    summary["scheduling"]["provider"] = f"Waiting for {provider['binding']} · {provider['model']}"
                if tail["id"] != row["id"] and tail["status"] in OPEN:
                    if tail.get("included_run") == row["id"]:
                        summary["scheduling"]["next_wait"] = "Follow-up needs this reply"
                    elif planned(tail):
                        summary["scheduling"]["next_wait"] = "Later turn has a scheduled start"
                summary["revision"] = digest(canonical([summary["revision"], item["revision"],
                                                        item["status"], item["reason"], item["binding"]]))

    @staticmethod
    def _prior_occurrence(tail, prior):
        if prior["status"] != "completed" or prior["chat_id"] != tail["chat_id"]:
            return False
        current = tail.get("scheduling") or {}
        earlier = prior.get("scheduling") or {}
        if tail["status"] == "failed":
            # A follow-up pinned to a missed shift cannot run. Once the same
            # receipt has a later answer, offer it for a fresh, explicit link.
            # The original follow-up and its failed pin are immutable.
            return (tail.get("included_run") == prior["id"] and not tail.get("started_at")
                    and earlier.get("repeat") and earlier.get("missed")
                    and current.get("included_occurrence") != earlier["occurrence"])
        # An automatic repeat can become the tail immediately after an answer.
        # Permit an explicit reference to that answer while the repeat is
        # still in the future or was withdrawn. Never change an existing pin.
        return (current.get("repeat") and current.get("series") == earlier.get("series")
                and current.get("occurrence", 0) > earlier.get("occurrence", 0)
                and (tail["status"] == "cancelled" or tail["status"] == "queued" and planned(tail)))

    def context_tail(self, history, expected):
        tail = history[-1]
        if expected != tail["id"]:
            for row in reversed(history[:-1]):
                if self._prior_occurrence(tail, row):
                    if row["id"] == expected:
                        return row
                    break
        return tail

    def _editable(self, row):
        if row["status"] != "queued" or row.get("started_at"):
            return False
        # Included references are fixed at acceptance. Cache them once
        # per arrival so listing the whole calendar remains linear.
        runs = self.workspace.runs
        if getattr(self, "_reference_count", None) != len(runs):
            self._references = {turn["included_run"] for turn in runs.values() if turn.get("included_run")}
            self._reference_count = len(runs)
        if row["id"] in self._references:
            return False
        # A recovered driver can already have pinned its input even if
        # the first process was still waiting for a model when it stopped.
        return planned(row) or not self.runtime.records.get(f"general-agents/invocations/{row['id']}/input")

    def _schedule_target(self, row, at):
        settings = row.get("scheduling") or {}
        if not settings.get("release_at"):
            return None
        if planned(row):
            if parse_time(settings["release_at"]) <= at:
                return None  # Let activation and coalescing resolve the occurrence first.
            if self._editable(row):
                return settings
        return advance(settings)

    def describe(self, row):
        settings = row.get("scheduling") or {"priority": "auto", "revision": 1}
        start = settings.get("release_at") if planned(row) else None
        status = row["status"]
        actions = []
        view = dict(status=status, reason=row.get("error"), sent=None if row.get("started_at") else False,
                    position=None, binding=None,
                    estimated_start=start, estimated_finish=None, wait_seconds=0, eligible_seconds=0,
                    last_progress=row.get("finished_at"), next_event=start,
                    effective_priority=PRIORITIES[priority_level(settings["priority"])])
        registered = self.dispatcher and not start and row["id"] in self.dispatcher.jobs
        if self.dispatcher and row.get("started_at") and not registered and not settings.get("final"):
            saved = self.runtime.records.get("scheduler/thread/" + row["id"])
            if saved:
                facts = saved[1]
                view.update(sent=facts["sent"] or None, last_progress=facts["at"], wait_seconds=facts["wait"],
                            eligible_seconds=facts.get("eligible", facts["wait"]),
                            effective_priority=PRIORITIES[priority_level(settings["priority"], facts["feedback"])])
        if status in OPEN:
            if registered:
                view.update(self.dispatcher.snapshot(row["id"]))
            else:
                view.update(reason="Waiting for the previous turn or a worker")
                admission = getattr(self, "admission", None)
                decision = admission and admission.deferred.get(row["id"])
                if decision:
                    wake = decision.wake_at
                    expiry = parse_time(row["cutoff"])
                    cutoff = min(expiry, parse_time(settings.get("stop_sending_at")) or expiry)
                    view.update(reason=decision.reason, status="waiting", next_event=(
                        wake.isoformat() if wake and now() < wake < cutoff else None))
                if row.get("included_run") and self.workspace.runs[row["included_run"]]["status"] in OPEN:
                    view.update(reason="Waiting for the included exchange")
                if self.dispatcher and self.dispatcher.unavailable:
                    view.update(reason="Scheduler unavailable. Reopen with the pinned policy")
            if self.dispatch_blocked:
                view["reason"] = "Waiting for reconciliation of an unresolved operation"
            if start:
                view.update(status="scheduled", reason="Waiting for the scheduled start", sent=False, next_event=start)
            if not settings.get("cancelled") and not self.error:
                actions = ["priority", "resume" if settings.get("paused") else "pause", "cancel"]
                if self._editable(row):
                    actions.append("edit")
                if target := self._schedule_target(row, now()):
                    actions.append("reschedule")
                    view["schedule_staged"] = bool(settings.get("pending_schedule"))
                    view["schedule_target"] = {key: target.get(key) for key in (
                        *TIMING_FIELDS, "occurrence", "remaining", "priority")}
                if has_successor(settings):
                    actions.append("cancel_series")
            if settings.get("paused") and view["status"] != "pausing":
                view.update(status="paused", reason="Paused before the next step",
                            estimated_start=None, estimated_finish=None, next_event=None)
            if self.error and not registered:
                view.update(status="blocked", reason=self.error, estimated_start=None, estimated_finish=None)
            target = parse_time(settings.get("target_at"))
            if target:
                finish = parse_time(view.get("estimated_finish"))
                if now() > target:
                    view["target_state"] = "Overdue"
                elif finish and finish > target:
                    view["target_state"] = "At risk"
        else:
            view.update(settings.get("final", {}))
            if row.get("included_run"):
                view.update(after_reply(row, self.workspace.runs.get(row["included_run"])))
            view.update(status=status, reason=row.get("error") or status.capitalize(), position=None,
                        estimated_start=None, estimated_finish=None, next_event=None)
            if status == "cancelled":
                # Older receipts may have treated a withdrawn target as a miss.
                view["target_met"] = None
        if not registered:
            # An offline expiry can end a turn before a new dispatcher sees
            # it. Preserve its step clock separately from its age at discovery.
            if not row.get("started_at") and (wait := settings.get("admission_wait")):
                at = wait_end(row, parse_time(row.get("finished_at")) or now())
                view.update(wait_seconds=round(max(0, (at - parse_time(wait["ready_at"])).total_seconds()), 3),
                            eligible_seconds=round(eligible_seconds(wait, at), 3))
            elif settings.get("paused") and settings.get("step_waits") and not settings.get("final"):
                wait = next(iter(settings["step_waits"].values()))
                at = wait_end(row, parse_time(row.get("finished_at")) or now())
                elapsed = max(0, (at - parse_time(wait["ready_at"])).total_seconds())
                view.update(wait_seconds=round(view["wait_seconds"] + elapsed, 3),
                            eligible_seconds=round(view["eligible_seconds"] + eligible_seconds(wait, at), 3))
        return {**{k: row[k] for k in ("id", "chat_id", "title", "cutoff", "created_at")},
                **_visible(settings), **view, "series_revision": settings.get("series_revision", 1),
                "actions": actions}

    def _subscription_status(self, at):
        # A single signed-in CLI can expose several model aliases. Show
        # its counters once and never serialize the account, command or URL.
        groups = {}
        if self.dispatcher:
            for node in self.dispatcher.router.nodes.values():
                if (node.endpoint.protocol != "codex_app_server" or node.billing != "subscription"
                        or model_tier(node.endpoint) == 0):
                    continue
                account = groups.setdefault(node.account, {"models": [], "state": "off"})
                account["models"].append(node.endpoint.model)
                if not node.limits.codex_plan:
                    continue
                plan = node.plan
                if not plan or not plan.observed <= at < plan.refresh:
                    account["state"] = "unknown"
                    continue
                account.update(state="limited" if plan.blocked_until(at) else "available",
                               observed_at=plan.observed.isoformat(),
                               windows=[[w.minutes, w.percent, w.reset.isoformat()] for w in plan.windows])
        return list(groups.values())

    def monitor(self):
        grouped = attempts_by_objective(self.dispatcher)
        at = now()
        items = []
        for row in reversed(self.workspace.ordered_runs()):
            if not row.get("shared"):
                continue
            prior = self.workspace.runs.get(row.get("included_run"))
            if prior and prior["status"] not in OPEN and not prior.get("finished_at"):
                prior = None  # Older records may have no reliable completion time.
            item = details(row, self.describe(row), grouped[row["id"]], at, previous=prior)
            if (self.dispatcher and row["agent"] in {"simple", "research"} and row.get("documents")
                    and not row.get("search_tool") and row["status"] in {"completed", "failed", "cancelled"}):
                # Terminal graph receipts are immutable. Read them once per
                # host and retain only counts, never the matching passages.
                if row["id"] not in self._document_matches:
                    self._document_matches[row["id"]] = document_matches(self.runtime, row)
                # An empty sequence means no consumed lookup was recorded.
                # Keep it distinct from [0] (a read found no matching text).
                item["document_matches"] = list(self._document_matches[row["id"]])
            if row["status"] == "failed":
                head = self.runtime.records.get("general-agents/invocations/" + row["id"] + "/graph/head")
                if head and head[1].get("rejected"):
                    item["outcome_detail"] = "The agent could not use the returned response to finish this task."
                elif row.get("error") == "Previous exchange unavailable":
                    item["outcome_detail"] = "No answer was available from the included exchange."
                elif item["attempts"] and not item["failures"] and not item["unsettled_attempts"]:
                    item["outcome_detail"] = "Provider attempts settled successfully. The task produced no usable answer."
            # A workspace title can contain the first sentence of the task.
            item["title"] = f"{row['agent'].capitalize()} · {row['id'][:8]}"
            job = self.dispatcher and self.dispatcher.jobs.get(row["id"])
            settings = row.get("scheduling") or {}
            item["routes"] = routes(self.dispatcher.router, job.decision) if job else settings.get("routes", [])
            item["selection_reason"] = job.decision.reason if job and job.decision else settings.get("selection_reason")
            items.append(item)
        subscriptions = self._subscription_status(at)
        return {"enabled": True, "items": items, **({"subscriptions": subscriptions} if subscriptions else {})}

    def _next_top(self):
        self.top_order += 1
        return self.top_order

    def _reschedule(self, row, data):
        if set(data) != {"state_root_id", "action", "id", "revision", "series_revision", "occurrence",
                         "effective_occurrence", "request_id", "scheduling"}:
            raise ValueError("A schedule edit requires the observed turn, series and first affected occurrence")
        request = self.workspace._message_id({"id": data["request_id"]})
        current = row.get("scheduling") or {}
        edits = current.get("schedule_edits", {})
        fingerprint = digest(canonical(data))
        if request in edits:
            if edits[request]["fingerprint"] != fingerprint:
                raise WorkspaceRequestError(409, "changed", "Schedule edit ID already used with different inputs.")
            return dict(edits[request]["receipt"])

        at = now()
        target = self._schedule_target(row, at) if row["status"] in OPEN and not current.get("cancelled") else None
        expected = {"revision": current.get("revision"), "series_revision": current.get("series_revision", 1),
                    "occurrence": current.get("occurrence"), "effective_occurrence": target and target["occurrence"]}
        if not target or any(type(data[k]) is not int or data[k] != v for k, v in expected.items()):
            raise WorkspaceRequestError(409, "changed", "The schedule changed. Review the latest run before saving.")
        requested = _schedule(data)
        if requested.model_fields_set - set(TIMING_FIELDS):
            raise ValueError("Only timing fields can be changed here")
        if not requested.release_at or requested.release_at <= at:
            raise ValueError("Choose a future start")
        staged = target["occurrence"] != current["occurrence"]
        if not staged and self.runtime.records.get(f"general-agents/invocations/{row['id']}/input"):
            raise WorkspaceRequestError(409, "changed", "The input is already claimed. Review the latest run.")
        if staged and requested.release_at <= parse_time(current["release_at"]):
            raise ValueError("The next occurrence must start after the retained run")
        timing = revised_timing(requested, target)
        updated = dict(target, **timing)
        if data["action"] == "preview_schedule":
            return {"message": "Only the schedule changes. Existing inputs and priority stay in place.",
                    "window": {**timing, "occurrence": updated["occurrence"],
                               "expires_at": self._expiry(updated, at).isoformat(),
                               **series_preview(updated, expiry=lambda run: self._expiry(run, at))}}

        settings = dict(current, revision=current["revision"] + 1, series_revision=expected["series_revision"] + 1)
        if staged:
            settings["pending_schedule"] = timing
        else:
            settings.update(timing)
        receipt = {"id": row["id"], "revision": settings["revision"], "series_revision": settings["series_revision"],
                   "message": f"Schedule updated from occurrence {target['occurrence']}."}
        # Commit the change and replay evidence in the same workspace row.
        # A successor takes the revised definition without copying the log.
        settings["schedule_edits"] = {**edits, request: {
            "fingerprint": fingerprint, "receipt": receipt, "at": at.isoformat(),
            "effective_occurrence": target["occurrence"], "prior": {k: target.get(k) for k in TIMING_FIELDS},
        }}
        saved = dict(row, scheduling=settings)
        if not staged:
            self._set_window(saved, at)
        self._publish([saved])
        if not staged and row["id"] in self.dispatcher.jobs:
            # Only planned High/Top forecasts can be registered at this point.
            self.dispatcher.remove(row["id"])
            self._register(saved)
        self.wake.set()
        return dict(receipt)

    def control(self, data):
        self.workspace._validate_root(data)
        if self.error or self.stopping:
            raise WorkspaceRequestError(503, "unavailable", "Scheduler unavailable")
        action = data.get("action")
        if action == "top":
            if set(data) != {"state_root_id", "action", "chat_id"}:
                raise ValueError("Top requires a chat ID")
            rows = [r for r in self.workspace.ordered_runs()
                    if r["chat_id"] == data["chat_id"] and r.get("shared") and r["status"] in OPEN
                    and not (r.get("scheduling") or {}).get("cancelled")]
            if not rows:
                raise WorkspaceRequestError(409, "too_late", "This chat has no outstanding work")
            changes = []
            for row in rows:
                s = dict(row["scheduling"])
                if s["priority"] != "top":
                    s.update(priority="top", revision=s["revision"] + 1, top_order=self._next_top())
                    changes.append({**row, "scheduling": s})
            self._publish(changes)
            for row in changes:
                self._signal(row)
            self.wake.set()
            count = len(rows)
            requests = "1 request" if count == 1 else f"{count} requests"
            return {"message": f"Top set for {requests} in this chat. A running step may finish first."}
        id = self.workspace._message_id(data)
        row = self.workspace.runs.get(id)
        if not row or not row.get("shared"):
            raise KeyError(id)
        if action in ("reschedule", "preview_schedule"):
            return self._reschedule(row, data)
        if set(data) - {"state_root_id", "action", "id", "revision", "text", "priority"}:
            raise ValueError("Unknown control field")
        item = self.describe(row)
        if type(data.get("revision")) is not int or data["revision"] != item["revision"] or action not in item["actions"]:
            raise WorkspaceRequestError(409, "changed", "The turn changed. Review the latest state before retrying.")
        s = dict(row["scheduling"], revision=item["revision"] + 1)
        changes = {}
        if action == "priority":
            priority_level(data.get("priority"))
            if data["priority"] == "top" and s["priority"] != "top":
                s["top_order"] = self._next_top()
            s["priority"] = data["priority"]
        elif action == "edit":
            text = data.get("text")
            validate_v1_input(row["agent"], text, row["input_documents"])
            if self.runtime.records.get("general-agents/invocations/" + id + "/input") or any(
                r.get("included_run") == id for r in self.workspace.runs.values()
            ):
                raise WorkspaceRequestError(409, "changed", "The input is already pinned. Send a separate request.")
            s["input_revision"] += 1
            changes.update(text=text, title=" ".join(text.split())[:72] if row["chat_id"] == id else row["title"])
            prior = {"revision": s["input_revision"] - 1, "text": row["text"], "fingerprint": row["fingerprint"]}
            self.runtime.records.put_once(f"scheduler/workspace-input/{id}/{prior['revision']}", prior)
        elif action in {"pause", "resume"}:
            s.update(paused=action == "pause")
            if not row.get("started_at") and (wait := s.get("admission_wait")):
                at = now()
                s["admission_wait"] = dict(wait, credit=eligible_seconds(wait, at),
                                           since=None if s["paused"] else at.isoformat())
            elif row.get("started_at"):
                # The workspace and the OS have separate durable stores.
                # Save the affected step clocks with the user's control.
                clocks = self.dispatcher.pause_clocks(id, s["paused"], s.get("step_waits"))
                s["step_waits"] = {pid: wait for pid, _, wait in clocks}
        else:
            s.update(cancelled=True, paused=False)
            if action == "cancel_series":
                s["remaining"] = 0
        updated = self._save(row, scheduling=s, **changes)
        self._signal(updated)
        if s["cancelled"] and id not in self.tasks:
            self._finish(updated, "cancelled")
        self.wake.set()
        paused = action == "pause" and self.describe(updated)["status"] == "paused"
        return {"message": {"pause": "Paused." if paused else "Pause requested at the next safe checkpoint.",
                            "resume": "Resumed.", "cancel": "Cancellation requested.",
                            "cancel_series": "Remaining occurrences cancelled.",
                            "edit": "Queued message updated.", "priority": "Priority updated."}[action],
                "id": id, "revision": s["revision"]}

    def _signal(self, row):
        s = row["scheduling"]
        if row["id"] in self.dispatcher.jobs:
            job = self.dispatcher.jobs[row["id"]]
            if job.admission_wait:
                job.admission_wait = s.get("admission_wait")
            job.step_waits = s.get("step_waits", {})
            self.dispatcher.update(row["id"], priority=s["priority"], paused=s["paused"],
                                   first_wait=None if row.get("started_at") else s.get("admission_wait"),
                                   cancelled=s["cancelled"], top_order=s["top_order"])
