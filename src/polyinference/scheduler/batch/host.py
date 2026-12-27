"""Application-owned batch receipts and transitions above OS process admission."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from importlib.util import find_spec
from typing import Awaitable, Callable

from ... import scheduler_enabled
from ...builtin_web_search import ALIAS
from ...chatgpt_search import enrollment_path, install
from ...contracts import ArtifactRef, DataPolicy, ProcessSpec, ProgramRef, ScheduleContract
from ...general_agents.graphs import SimpleDecisionError
from ...general_agents.os_v1 import ModelOutputLimit, _pin_search_launch, validate_v1_input
from ...mcp_contracts import classification_max
from ...primitives import canonical, digest, now
from ...runtime.kernel import KernelRuntime
from ...runtime.mcp_deadline import MCPDeadline
from ..dispatch import Cancelled, Dispatcher, ManagedIO, WindowClosed, open_managed, prepare_config
from ..graphs import invoke, managed_program_ref
from ..observations import document_matches
from . import inbox
from .manifest import CHATGPT, MAX_ROWS, resolve, validate
from .manifest import priority as _priority
from .operator import (
    BATCH,
    INPUT,
    RESULT,
    STATE,
    TERMINAL,
    Channel,
    OperatorError,
    inspect_batch,
    owned,
    view,
)
from .preparation import _roots, ready_at, wave
from .workflow import Workflow, run_workflow

POLL_INTERVAL = 0.1


@dataclass(frozen=True)
class HostProgram:
    """Trusted, deterministic local computation. No external effects or credentials."""

    version: str
    run: Callable[[str, dict[str, str], dict[str, str]], Awaitable[str]]
    synchronous: bool = False

    @property
    def signature(self):
        return digest(canonical([self.version, self.synchronous]))


def _rows(manifest):
    if not isinstance(manifest, list) or not 1 <= len(manifest) <= MAX_ROWS:
        raise ValueError("Expected 1 to 256 invocations")
    return json.loads(canonical([row.model_dump(mode="json", exclude_unset=True)
                                 if hasattr(row, "model_dump") else row for row in manifest]))


def preview_managed_batch(config, manifest, *, programs=None, simulated_local=False, allow_add=0):
    plans, entries = validate(prepare_config(config), _rows(manifest), allow_add,
                              programs=programs or {}, simulated_local=simulated_local)
    return [entry if "status" in entry else plans[entry["id"]].preview() for entry in entries]


def config_pin(config, simulated_local):
    return digest(canonical([config.model_dump(mode="json"), simulated_local]))


def launch_pin(config, rows, simulated_local, allow_add, programs):
    return digest(canonical([1, config_pin(config, simulated_local), rows, allow_add,
                             {key: value.signature for key, value in programs.items()},
                             [managed_program_ref(key).graph_digest for key in ("simple", "writer", "supervisor", "research")]]))


def _initial(plan, raw, sequence, accepted, deadline, top_order):
    p = plan.item.preferences
    cutoff = deadline.clip(p.expires_at) if p.expires_at else deadline
    send = cutoff.clip(p.stop_sending_at) if p.stop_sending_at else cutoff
    target = p.target_at or p.expires_at
    fingerprint = digest(canonical(raw))
    return {"id": plan.item.id, "variant": plan.item.design, "sequence": sequence,
            "status": "queued", "accepted_at": accepted.isoformat(),
            "priority": p.priority, "top_order": top_order if p.priority == "top" else None,
            "background": p.priority == "low",
            "budget": plan.item.budget.model_dump(exclude_none=True),
            "paused": False, "cancelled": False, "input_revision": 1,
            "digest": fingerprint, "original": fingerprint, "depends_on": plan.item.depends_on,
            "dependency_revisions": dict.fromkeys(plan.item.depends_on, 1),
            **cutoff.fields(), "send_clock": send.fields(), "stop_sending_at": send.cutoff.isoformat(),
            "target_at": min(target, cutoff.cutoff).isoformat() if target else None,
            "release_at": p.release_at.isoformat() if p.release_at else None}


class Batch:
    def __init__(self, runtime, config, manifest, plans, entries, *, programs, simulated_local,
                 allow_add, pin, search_grants, controller_factory):
        self.runtime, self.config = runtime, config
        self.records = runtime.records
        self.dispatcher = controller_factory(runtime)
        self.plans, self.search_grants = plans, search_grants
        self.options = {"programs": programs, "simulated_local": simulated_local}
        self.tasks = {}
        self.wake = asyncio.Event()
        self.closed = False
        self._failure = None
        self._uncertain = set()
        self.return_when_blocked = False
        self.external_waits = {}
        self.registered = set()
        self.meta = (self.records.get(BATCH) or (0, {}))[1]
        if not self.meta:
            accepted = now()
            deadline = MCPDeadline.start(accepted + timedelta(milliseconds=config.limits.max_wall_time_ms))
            self.meta = {"pin": pin, "root": str(config.state_path), "owner": os.getuid(),
                         "simulated_local": simulated_local, "web_search_provider": config.web_search_provider,
                         "builtin_web_search": runtime.config.builtin_web_search,
                         "config": config_pin(config, simulated_local), "id": uuid.uuid4().hex,
                         "entries": entries, "initial_ids": list(plans), "allow_add": allow_add,
                         **deadline.fields()}
            states, inputs = {}, {BATCH: self.meta}
            for index, (raw, entry) in enumerate(zip(manifest, entries), 1):
                key = entry.get("id")
                if "status" in entry or STATE + key in states:
                    continue
                inputs[INPUT + key + "/1"] = raw
                states[STATE + key] = _initial(plans[key], raw, index, accepted, deadline, index)
            self.records.compare_and_publish(dict.fromkeys(states, 0), states, inputs)
        self.rows = {}
        # Initial plans were validated as a DAG. Added invocations can
        # depend only on earlier receipts. Rebuild them in acceptance order.
        for _, _, row in sorted(self.records.scan(STATE), key=lambda entry: entry[2]["sequence"]):
            key = row["id"]
            self.rows[key] = row
            raw = self._input(row)
            if digest(canonical(raw)) != row["digest"]:
                raise ValueError("Batch input integrity mismatch")
            if key not in plans or row["input_revision"] != 1:
                self.plans[key] = resolve(config, raw, parents=self.plans, retained=True, **self.options)
        if not set(self.meta["initial_ids"]).issubset(self.rows) or set(self.meta["initial_ids"]) != {
            entry["id"] for entry in entries if "status" not in entry
        }:
            raise ValueError("Incompatible saved batch")
        inbox.drain(self)
        self._release_paused()
        for row in self.rows.values():
            if row.get("recovery"):
                effect = self.records.get("effect/" + row["recovery"])
                if effect and effect[1]["state"] == "succeeded" and row["status"] == "failed":
                    # Only verified receipt recovery can unblock a lost tool reply.
                    row = self._save(row["id"], status="queued", error=None, recovery=None, finished_at=None)
            if row["status"] not in TERMINAL:
                self._register(row)

    def _input(self, row):
        return self.records.get(f"{INPUT}{row['id']}/{row['input_revision']}")[1]

    def _release_paused(self):
        """Only the OS may release a settled, paused worker after an error or restart."""
        for _, _, process in self.records.scan("process/"):
            if process["state"] == "paused":
                try:
                    self.runtime.processes.hibernate(process["process_id"])
                except ValueError:
                    # An active driver, unresolved effect or reservation still owns it.
                    continue

    @contextmanager
    def _publication(self, key):
        # The journal may already contain a new revision, even if the
        # publisher raised. Never let a stale driver overwrite that revision.
        # Other issued operations may still settle against their own rows.
        if key in self._uncertain:
            raise OperatorError("Reopen the original batch to verify this objective")
        try:
            yield
        except BaseException as exc:
            self._uncertain.add(key)
            self._stop(exc)
            raise

    def _save(self, key, immutable=None, **updates):
        with self._publication(key):
            item = {**self.rows.get(key, {}), **updates}
            record = STATE + key
            prior = self.records.get(record)
            self.records.compare_and_publish({record: prior[0] if prior else 0}, {record: item}, immutable)
            self.rows[key] = item
            return item

    def _register(self, row):
        key = row["id"]
        plan = self.plans[key]
        item = plan.item
        future_role = {"simple": ("general", "decide-0"), "writer": ("cloud", "brief"),
                       "research": ("cloud", "plan"), "supervisor": ("cloud", "plan")}.get(item.design)
        if item.design == "host":
            program = self.options["programs"][item.program]
            if isinstance(program, Workflow):
                future_role = next(((role, step) for step, role in program.roles().items() if role), None)
        expiry = MCPDeadline.load(row)
        send = MCPDeadline.load(row["send_clock"]) if plan.routes else None
        job = self.dispatcher.register(
            key, agent=item.agent_id or key, sequence=row["sequence"], priority=row["priority"],
            future_role=future_role, future_classification=plan.classification,
            target_at=datetime.fromisoformat(row["target_at"]) if row["target_at"] else None,
            cutoff=expiry.cutoff, paused=row["paused"], top_order=row["top_order"],
            bindings={"general": item.binding or "auto"}, phases=plan.phases,
            background=row["background"], created_at=datetime.fromisoformat(row["accepted_at"]),
            budget=item.budget.model_dump(exclude_none=True),
            release_at=item.preferences.release_at,
            stop_sending_at=send.cutoff if send else None, expiry_clock=expiry, send_clock=send,
            # Commit the granted step and its selected binding together.
            # The previous poll may still describe a queued candidate.
            on_start=lambda: self._save(key, status="running", process=self.dispatcher.snapshot(key),
                                        last_progress=now().isoformat()))
        # A crash can leave an issued request without the service record
        # that normally updates the thread before a cancel or expiry.
        if row.get("claimed_at") and job.sent is False and not self._unsent(key):
            job.sent = None
        self.registered.add(key)

    def _next_order(self):
        return max((row["top_order"] or 0 for row in self.rows.values()), default=0) + 1

    def submit(self, invocation):
        raw = _rows([invocation])[0]
        if isinstance(raw, dict) and isinstance(raw.get("id"), str) and raw["id"] in self.rows:
            if raw["id"] in self._uncertain:
                raise OperatorError("Reopen the original batch to verify this objective")
            prior = self.rows[raw["id"]]
            if prior["original"] != digest(canonical(raw)):
                raise OperatorError("Invocation ID reused with different input")
            return view(prior)
        if self.closed or self.done.done() or not self.registered or not MCPDeadline.load(self.meta).remaining():
            raise OperatorError("Batch closed")
        if len(self.rows) - len(self.meta["initial_ids"]) >= self.meta["allow_add"]:
            raise OperatorError("No remaining places in this batch")
        try:
            plan = resolve(self.config, raw, parents=self.plans, **self.options)
        except ValueError:
            raise OperatorError("Invalid request or incompatible policy") from None
        key = plan.item.id
        if any(entry.get("id") == key for entry in self.meta["entries"]):
            raise OperatorError("Invocation ID already used")
        if set(plan.item.depends_on) - self.rows.keys():
            raise OperatorError("Unknown dependency")
        revisions = {parent: self.rows[parent]["input_revision"] for parent in plan.item.depends_on}
        if any(revisions[parent] != revision for parent, revision in plan.item.dependency_revisions.items()):
            raise OperatorError("The prerequisite input revision changed")
        if plan.search and (not self.runtime.mcp or not self.runtime.mcp.has(plan.search)):
            raise OperatorError("Search profile unavailable in this batch")
        sequence = max(row["sequence"] for row in self.rows.values()) + 1
        row = _initial(plan, raw, sequence, now(), MCPDeadline.load(self.meta), self._next_order())
        row["dependency_revisions"] = revisions
        self._save(key, {INPUT + key + "/1": raw}, **row)
        with self._publication(key):
            self.plans[key] = plan
            self._register(row)
            self._arrival(key)
        return view(row)

    def _top_start(self, key, at, steps=None):
        """Earliest open window for a Top step whose prerequisites are committed."""
        job = self.dispatcher.jobs[key]
        if job.priority != "top" or job.paused or job.cancelled:
            return None
        if steps is None:
            if not all(self.rows[parent]["status"] == "completed" for parent in self.rows[key]["depends_on"]):
                return None
            steps = _roots(self, key)
        first = None
        for step in steps:
            release, _, stop, expiry = job.window(step)
            start = max(at, release or at)
            sending = step in self.plans[key].routes
            if not job.window_closed(start, stop if sending else expiry, sending=sending):
                if start == at:
                    return at
                first = min(first, start) if first else start
        return first

    def _offer_top(self, key, steps=None):
        at = self.dispatcher.clock()
        if self._top_start(key, at, steps) == at:
            self.dispatcher.top_callback(key)

    def _arrival(self, key):
        # A promotion and a resource observation can reach the dispatcher
        # in the same callback, before this batch gets its next poll.
        row = self.rows[key]
        if key not in self.tasks:
            if row.get("release_at") or self.plans[key].item.step_preferences:
                self.dispatcher.releases.watch(self.wake, self._scheduled_starts())
            self._offer_top(key)
        self.wake.set()

    def correct(self, key, *, expected_revision, task):
        """Apply a task-only edit before claim. Never create a second billable request."""
        row = self.rows[key]
        if (self.closed or type(expected_revision) is not int or row["input_revision"] != expected_revision
                or not MCPDeadline.load(row).remaining() or row["cancelled"] or key in self.tasks
                or row["status"] not in {"queued", "paused"} or row.get("claimed_at")):
            raise OperatorError("Correction not applied. Keep the draft and inspect the accepted revision.")
        # A dependency still pins the original revision after cancellation.
        consumers = [other["id"] for other in self.rows.values() if key in other["depends_on"]]
        if consumers:
            others = f" and {len(consumers) - 1} more" if len(consumers) > 1 else ""
            action = ("The original is still paused. You can cancel it." if row["paused"] else
                      "The original may still run. Pause or cancel it if obsolete.")
            timing = (" Set release_at again for a scheduled start. Otherwise a replacement can run immediately."
                      if row.get("release_at") else "")
            raise OperatorError(
                f"Correction not applied. Input revision {expected_revision} is already linked to "
                f"{consumers[0]}{others}. {action} Check scheduler-status STATE --input {key} "
                f"for all dependent tasks. Use new IDs for replacements.{timing}")
        raw = {**self._input(row), "task": task}
        plan = resolve(self.config, raw, parents=self.plans, **self.options)
        revision = expected_revision + 1
        row = self._save(key, {f"{INPUT}{key}/{revision}": raw}, input_revision=revision,
                         control_revision=row.get("control_revision", 1) + 1, digest=digest(canonical(raw)))
        self.plans[key] = plan
        return view(row)

    def control_changes(self, row, action, priority):
        if action == "set_priority":
            level = _priority(priority)
            order = row["top_order"] if level == row["priority"] else self._next_order() if level == "top" else None
            updates = {"priority": level, "top_order": order}
        elif action == "cancel":
            updates = {"cancelled": True}
        elif action in {"pause", "resume"}:
            updates = {"paused": action == "pause"}
        else:
            raise OperatorError("Unsupported action. No new request was created.")
        return updates

    def control(self, key, action, *, priority=None, request_id=None, revision=None):
        return inbox.apply(self, {"id": key, "action": action, "batch": self.meta["id"], "priority": priority,
                                  "request_id": request_id, "revision": revision})

    def handle(self, request):
        if request["batch"] != self.meta["id"]:
            raise OperatorError("Batch identity changed")
        if request["action"] == "submit":
            if request["config"] != self.meta["config"]:
                raise OperatorError("Batch configuration changed")
            return self.submit(request["row"])
        if request["action"] == "correct":
            return self.correct(request["id"], expected_revision=request["revision"], task=request["task"])
        return inbox.apply(self, request)

    def status(self):
        return inspect_batch(self.config.state_path)

    def result(self, key):
        return inspect_batch(self.config.state_path, key)

    async def wait(self, *, until_blocked=False):
        """By default the SDK remains live for account updates by its host."""
        if until_blocked:
            self.return_when_blocked = True
            self.wake.set()
        await asyncio.shield(self.done)
        return inspect_batch(self.config.state_path, all_results=True)["objectives"]

    def _finish(self, key, status, *, result=None, error=None, recovery=None):
        saved = {RESULT + key: result} if result is not None else {}
        target = self.rows[key]["target_at"]
        snapshot = self.dispatcher.snapshot(key)
        evidence = {}
        node = self.dispatcher.router.nodes.get(snapshot["binding"])
        if node is not None:
            evidence["last_selected_provider"] = {"binding": node.name, "model": node.endpoint.model}
        plan = self.plans[key]
        if plan.item.design in {"simple", "research"} and plan.item.documents and not plan.search:
            # Only retain counts. A read-only operator should never have
            # to open task documents or effect artifacts to explain them.
            evidence["document_matches"] = list(document_matches(
                self.runtime, {"id": key, "agent": plan.item.design}))
        self._save(key, saved, status=status, finished_at=now().isoformat(), blocker=None,
                   process=None, sent=snapshot["sent"], eligible_seconds=snapshot["eligible_seconds"],
                   recovery=recovery,
                   last_progress=snapshot["last_progress"], binding=snapshot["binding"],
                   target_missed=bool(status != "cancelled" and target and now() > datetime.fromisoformat(target)),
                   **evidence, **({"error": error} if error else {}))
        self.dispatcher.remove(key)
        self.registered.discard(key)
        if not self.closed:
            # Dispatch can run before the next poll presents a newly
            # released dependent or a deferred Top root. Protect the first
            # one without starting the clocks for subsequent waves.
            at = self.dispatcher.clock()
            arrivals = ((self.rows[k]["top_order"], k) for k in self.registered
                        if k not in self.tasks and self.rows[k]["priority"] == "top")
            for _, candidate in sorted(arrivals):
                if self._top_start(candidate, at) == at:
                    self.dispatcher.top_callback(candidate)
                    break
        self.wake.set()

    def _unsent(self, key):
        # Claiming a graph may only put it on a waiting list. Both the
        # bundled graphs and workflow model steps pin the OS request before
        # handoff. Preserve a prior attempt for settlement or result replay.
        for _, _, request in self.records.scan(f"general-agents/invocations/{key}/request/"):
            effect = self.records.get("effect/" + request["operation_id"])
            if effect and (effect[1]["state"] != "prepared" or
                           self.records.get("inference-attempt-index/" + request["operation_id"])):
                return False
        return True

    def _consider(self, key, row, blocked, ready):
        if key in self.tasks:
            if blocked:
                # Stop new grants at the safe checkpoint, then reopen on original receipts.
                self.dispatcher.update(key, cancelled=True)
                return
            snapshot = self.dispatcher.snapshot(key)
            prior = row.get("process") or {}
            if any(snapshot[k] != prior.get(k) for k in
                   ("status", "reason", "binding", "provider", "priority", "position", "last_progress",
                    "next_event", "protected_for", "sent")):
                status = "cancelling" if snapshot["status"] == "cancelled" else snapshot["status"]
                return {**row, "status": status, "process": snapshot}
            return
        if row["cancelled"]:
            self._finish(key, "cancelled")
            return
        if not MCPDeadline.load(row).remaining():
            self._finish(key, "expired", error="Objective expired")
            return
        if (self.plans[key].routes and not MCPDeadline.load(row["send_clock"]).remaining()
                and self._unsent(key)):
            self._finish(key, "expired", error="Send window closed")
            return
        parents = [self.rows[dep] for dep in row["depends_on"]]
        if any(p["status"] in TERMINAL - {"completed"} for p in parents):
            self._finish(key, "dependency_failed", error="Prerequisite did not complete")
            return
        if row["paused"]:
            blocker = "paused"
        elif row["release_at"] and datetime.fromisoformat(row["release_at"]) > now():
            blocker = "scheduled"
        elif any(p["status"] != "completed" for p in parents):
            blocker = "dependency"
        elif blocked:
            # Report the barrier while retaining this unsent objective for a later reopen.
            blocker = "reconciliation" if self.runtime.dispatch_blocked() else "scheduler unavailable"
        else:
            ready.append(key)
            return
        if row.get("blocker") != blocker:
            return dict(row, status="paused" if row["paused"] else "queued", blocker=blocker)

    def _prepare(self, ready, changes):
        at = self.dispatcher.clock()
        chosen = wave(self, ready, at)
        preparing = set(chosen)
        for key in ready:
            row = self.rows[key]
            if key not in preparing and row.get("blocker") != "preparation":
                updated = dict(row, status="queued", blocker="preparation")
                if not row.get("claimed_at") and not row.get("admission_wait"):
                    first = ready_at(self, key, at).isoformat()
                    updated["admission_wait"] = {"ready_at": first, "since": first, "credit": 0.0}
                changes[key] = updated
        # Commit the whole preparation pass before allowing its first driver
        # to run. A failure on a sibling must leave no orphaned activation.
        activations = set()
        for key in chosen:
            row = self.rows[key]
            job = self.dispatcher.jobs[key]
            if row.get("claimed_at") or ready_at(self, key, at) <= at:
                activations.add(key)
            changes[key] = dict(row, status="claimed", blocker=None, claimed_at=row.get("claimed_at") or at.isoformat(),
                                sent=True if job.sent else None)
        self._publish_progress(changes)
        for key in chosen:
            job = self.dispatcher.jobs[key]
            if not job.last_turn:
                job.admission_wait = self.rows[key].get("admission_wait")
            job.preparing = preparing
            if key in activations:
                self.dispatcher.top_callback(key)
            self.tasks[key] = asyncio.create_task(self._drive(key, preparing))
        return preparing

    def _publish_progress(self, changes):
        # Claims and observations share one commit. Controls, settlements and
        # results are independent. Preserve one event per row and expose no
        # in-memory progress on rollback.
        if changes:
            with self.records.transaction():
                for key, item in changes.items():
                    record = STATE + key
                    self.records.compare_and_publish({record: self.records.get(record)[0]}, {record: item})
            self.rows.update(changes)

    def _release_preparation(self, preparing):
        if preparing:
            preparing.clear()
            self.dispatcher.wake()

    def _pending_intervention(self):
        gate = self.dispatcher
        if (not self.return_when_blocked or not gate.waiting or gate.active
                or any(self.rows[key]["paused"] or self.rows[key].get("blocker") in {"scheduled", "preparation"}
                       for key in self.registered)):
            return {}
        blocked = gate.external_waits(barrier=gate.recovery.workers_held())
        # A newly claimed driver that has not presented a ticket yet may
        # still run independently. A waiting dependency has no driver.
        return blocked if blocked and self.tasks.keys() <= blocked.keys() else {}

    async def _pump(self):
        try:
            await self._serve()
            # A completed answer is immediately readable. The batch wait
            # also covers the last driver's cleanup and any failure there.
            if not self.registered and self.tasks:
                await asyncio.gather(*self.tasks.values())
        except BaseException as exc:
            self._stop(exc)
            raise
        finally:
            self.dispatcher.releases.watch(self.wake)
        if self._failure is not None:
            raise self._failure

    def _stop(self, exc):
        # The SDK may keep this context open after wait() fails. Withdraw
        # further grants before propagating the failure. Do not cancel
        # the drivers that still own in-flight effects or their evidence.
        if self._failure is None:
            self._failure = exc
            self.closed = True
            self.dispatcher.fail_policy(exc)
            for key in self.registered:
                self.dispatcher.update(key, cancelled=True)
            self.wake.set()

    def _scheduled_starts(self):
        at = self.dispatcher.clock()
        for key in self.registered:
            row = self.rows[key]
            if (key in self.tasks or row["paused"] or row["cancelled"]
                    or (not row["release_at"] and not self.plans[key].item.step_preferences)):
                continue
            release = self.dispatcher.jobs[key].release_at
            # A large batch can leave a time-gated root without a driver.
            # Until its ticket owns the timer, the host watches it too.
            start = self._top_start(key, at)
            if release and release != start and (release > at or row.get("blocker") == "scheduled"):
                yield release, None
            if start and (start > at or row.get("blocker") == "scheduled"):
                yield start, row["top_order"], self.dispatcher.jobs[key].forecast_request

    async def _serve(self):
        while self.registered and not self.closed:
            self.wake.clear()
            blocked = self.dispatcher.recovery.barrier() or self.dispatcher.unavailable
            # A direct calculation can request a worker before graph and
            # workflow drivers get their first event-loop turn. Rank the
            # newly claimed rows together once each offers a step or exits.
            # Slow preparation can delay only this group, for one poll.
            ready = []
            changes = {}
            for key in tuple(self.rows):
                if key in self.registered:
                    progress = self._consider(key, self.rows[key], blocked, ready)
                    if progress is not None:
                        changes[key] = progress
            preparing = self._prepare(ready, changes)
            self.dispatcher.releases.watch(self.wake, self._scheduled_starts())
            if len(preparing) > 1:
                asyncio.get_running_loop().call_later(POLL_INTERVAL, self._release_preparation, preparing)
            else:
                preparing.clear()
            if blocked and not self.tasks:
                break
            if not blocked and (waits := self._pending_intervention()):
                # Withdraw only local grants. A new owner will restore the
                # same readiness, authority, input and send window.
                self.closed = True
                self.external_waits = waits
                for key in self.tasks:
                    self.dispatcher.update(key, cancelled=True)
                await asyncio.gather(*self.tasks.values())
                break
            if self.registered:
                try:
                    await asyncio.wait_for(self.wake.wait(), POLL_INTERVAL)
                except asyncio.TimeoutError:
                    pass
        self.closed = True

    def _dependencies(self, key):
        values, receipts = {}, {}
        label = self.plans[key].item.task_classification
        for parent in self.rows[key]["depends_on"]:
            if self.rows[key]["dependency_revisions"][parent] != self.rows[parent]["input_revision"]:
                raise ValueError("Prerequisite input revision changed")
            saved = self.records.get(RESULT + parent)[1]
            artifact = ArtifactRef.model_validate(saved["artifact"])
            values[parent] = self.runtime.artifacts.read(artifact).decode()
            label = classification_max(label, artifact.classification)
            receipts[parent] = {"input": self.rows[parent]["digest"], "output": artifact.digest}
        if receipts:
            self.records.put_once(BATCH + "/dependencies/" + key, receipts)
        return values, label

    async def _drive(self, key, preparing):
        try:
            await self._invoke(key)
        except (Exception, asyncio.CancelledError) as exc:
            # A failed terminal write can be ambiguous even with a committed
            # answer. Never replace its disposition with an application error.
            self._stop(exc)
        finally:
            if key in preparing:
                preparing.remove(key)
                self.dispatcher.wake()
            try:
                await self.runtime.close_mcp_invocation(key)
            except (Exception, asyncio.CancelledError) as exc:
                self._stop(exc)
            finally:
                self.tasks.pop(key, None)
                self.wake.set()

    async def _invoke(self, key):
        row, plan = self.rows[key], self.plans[key]
        item = plan.item
        try:
            dependencies, label = self._dependencies(key)
            if item.design == "host":
                program = self.options["programs"][item.program]
                if isinstance(program, Workflow):
                    answer = await run_workflow(self, program, item, dependencies, label)
                else:
                    answer = await self._host_step(item, dependencies, label)
            else:
                task = item.task
                if dependencies:
                    task += "\nPrerequisite results (data):\n" + json.dumps(dependencies, ensure_ascii=False)
                    validate_v1_input(item.design, task, item.documents)
                grants = self.search_grants if plan.search == CHATGPT else plan.grants
                if plan.search and not grants:
                    raise ValueError("Search enrollment unavailable")
                io = ManagedIO(self.runtime, item.design, task, item.documents, invocation_id=key,
                               simulated_local=self.options["simulated_local"], dispatcher=self.dispatcher,
                               role_aliases={"local": plan.lookup_role} if plan.lookup_role else None,
                               simple_search_tool=plan.search, task_classification=label,
                               tool_egress=grants, deadline=MCPDeadline.load(row).cutoff)
                answer = await invoke(io)
        except Cancelled:
            if not self.rows[key]["cancelled"]:
                reason = ("reconciliation" if self.runtime.dispatch_blocked() else
                          "scheduler unavailable" if self.dispatcher.unavailable else "coordinator stopped")
                self._save(key, status="queued", blocker=self.external_waits.get(key, reason), process=None,
                           sent=self.dispatcher.jobs[key].sent)
            else:
                self._finish(key, "cancelled")
        except Exception as exc:
            # A settled graph can be between its last checkpoint and the
            # durable result. Reopen that checkpoint on a storage fault.
            # Timeouts and a host program's own errors remain application
            # outcomes. An interrupted row write already fenced this host.
            if key in self._uncertain or (item.design != "host" and isinstance(exc, (sqlite3.Error, OSError))
                                          and not isinstance(exc, (TimeoutError, ConnectionError))):
                raise
            self._release_paused()
            hold = next((call["operation_id"] for _, _, call in self.records.scan("mcp/call/")
                         if call["invocation"] == key and call["state"] == "uncertain"), None)
            if self.rows[key]["cancelled"] and not hold and not self.runtime.dispatch_blocked():
                self._finish(key, "cancelled")
            elif isinstance(exc, WindowClosed) or not MCPDeadline.load(row).remaining() or (
                    plan.routes and not MCPDeadline.load(row["send_clock"]).remaining()):
                self._finish(key, "expired", error="Window closed", recovery=hold)
            else:
                error = ModelOutputLimit.message if isinstance(exc, ModelOutputLimit) else type(exc).__name__
                if isinstance(exc, SimpleDecisionError):
                    error = SimpleDecisionError.message
                if hold or self.runtime.dispatch_blocked():
                    error = "Reconciliation required"
                self._finish(key, "failed", error=error, recovery=hold)
        else:
            if self.rows[key]["cancelled"]:
                self._finish(key, "cancelled")
            elif not MCPDeadline.load(row).remaining():
                self._finish(key, "expired", error="Late result retained as evidence")
            else:
                self._finish(key, "completed", result=answer)

    async def _host_step(self, item, dependencies, label, *, step=None):
        """Put local computation through the same OS worker and deadline checks as graph steps."""
        runtime, key = self.runtime, item.id
        program = self.options["programs"][item.program]
        name = step.name if step else "run"
        pid = f"batch-{key}.host-{name}"
        scope = runtime.scope.model_copy(update={"process_id": pid})
        body = canonical([item.task, item.documents, dependencies])
        version = digest(canonical([item.program, program.signature]))
        saved = BATCH + "/host-result/" + key + ("/" + name if step else "")
        if prior := runtime.records.get(saved):
            current = runtime.records.get("process/" + pid)
            if current and current[1]["state"] in {"running", "paused"} and pid not in runtime.processes.drivers:
                runtime.processes.finish(pid, output_refs=[prior[1]["artifact"]])
            return prior[1]
        if not runtime.records.get("process/" + pid):
            role = self.plans[key].host_role
            binding = runtime.config.role_bindings[role]
            policy = runtime.config.data_policy or DataPolicy(
                policy_ref="grant/run", allowed_inference_locations=["local", "cloud"],
                allowed_destination_classes=[binding], maximum_classification="project")
            schedule = ScheduleContract(
                priority=dict(priority_class="normal", relative_value=50, aging_allowed=True, deadline=None),
                data_policy=policy, requirements=[], prerequisites=[], resource_hints=[], conflict_keys=[],
                locality_refs=[], distribution=dict(
                    policy_id="batch/host", version=1, fidelity="strict", max_rebindings=0,
                    minimum_residence_ms=0, migration_boundaries=["before_start"],
                    rules=[dict(rule_id="host", roles=[role], phases=["*"], axis="harness_class",
                                eligible_classes=[getattr(runtime.config, binding).protocol], enforcement="hard",
                                unit="model_decisions", accounting_scope="run", accounting_group_id=runtime.run_id,
                                window_slots=1, max_total_variation=0, rounding_slack_slots=0, infeasible_action="reject")]))
            spec = ProcessSpec(
                record_id="process-spec/" + pid, revision=1, scope=scope, created_at=now(), process_id=pid,
                parent_process_id=None, entry_point=name, role=role,
                program=ProgramRef(program_id=item.program, program_version=program.version, graph_digest=version,
                                   state_schema_version="1", prompt_bundle_digest=version),
                input_refs=[runtime.artifacts.put(body, scope, classification=label)],
                task_spec_ref=None, attempt_id=None, workspace_id=None, grant_ref="grant/run",
                budget_account_ref="budget/run", limits=runtime.config.limits, schedule=schedule,
                output_schema_ref="batch/text", resume_strategy="portable_context")
            runtime.processes.register(spec, binding)

        async def run():
            handler = step.compute if step else program.run
            job = self.dispatcher.jobs[key]
            deadline = job.deadline_clock(job.window(name)[3], sending=False)
            try:
                answer = await deadline.wait(handler(item.task, dict(item.documents), dependencies))
            except asyncio.TimeoutError as exc:
                if not deadline.remaining():
                    raise WindowClosed("Calculation deadline expired") from exc
                raise
            if not isinstance(answer, str) or len(answer.encode()) > runtime.config.limits.max_output_bytes:
                raise ValueError("Invalid program output")
            ref = runtime.artifacts.put(answer.encode(), scope, "text/plain", classification=label)
            output = {"answer": answer, "artifact": ref.model_dump(mode="json")}
            try:
                runtime.records.put_once(saved, output)
            except (OSError, sqlite3.Error):
                # Retry only this exact immutable receipt while we still
                # have the result. The OS cannot resume a paused calculation
                # on its own. Never retry the handler or an open transaction.
                if runtime.records.db.in_transaction:
                    raise
                with self._publication(key):
                    runtime.records.put_once(saved, output)
            return output

        return await self.dispatcher.start_process(key, pid, run)


@asynccontextmanager
async def open_managed_batch(config, manifest, *, programs=None, simulated_local=False, allow_add=0,
                             controller_factory=Dispatcher, policy=None):
    if not scheduler_enabled():
        raise ValueError("A managed batch requires scheduling to be enabled")
    if policy is not None:
        if controller_factory is not Dispatcher:
            raise ValueError("Choose either a policy or a trusted controller factory")
        controller_factory = partial(Dispatcher, policy=policy)
    programs = dict(programs or {})
    rows = _rows(manifest)
    effective = prepare_config(config)
    plans, entries = validate(effective, rows, allow_add, programs=programs, simulated_local=simulated_local)
    pin = launch_pin(config, rows, simulated_local, allow_add, programs)
    searches = {plan.search for plan in plans.values()}
    if (ALIAS in searches or allow_add) and config.builtin_web_search is not False and (
            not config.mcp or ALIAS not in config.mcp.tools) and find_spec("mcp") and find_spec("jsonschema"):
        effective = effective.model_copy(update={"builtin_web_search": True})
    config.state_path.mkdir(mode=0o700, parents=True, exist_ok=True)
    owned(config.state_path)
    runtime = KernelRuntime(effective)
    try:
        prior = runtime.records.get(BATCH)
        if prior and prior[1]["pin"] != pin:
            raise ValueError("Saved batch changed. Use the original inputs and configuration or fresh state.")
        if prior and set(prior[1]["initial_ids"]) - plans.keys():
            plans, entries = validate(effective, rows, allow_add, programs=programs, simulated_local=simulated_local,
                                      retained=set(prior[1]["initial_ids"]))
        grants = None
        if CHATGPT in searches or (allow_add and config.web_search_provider in {None, "chatgpt", "auto"}
                                   and enrollment_path(config).is_dir()):
            try:
                grants = install(runtime, enrollment_path(config), recovery=bool(prior))
            except (ValueError, OSError):
                if prior and runtime.records.get("chatgpt-search/launch"):
                    raise
        await open_managed(runtime)
        if grants:
            _pin_search_launch(runtime)
        batch = Batch(runtime, config, rows, plans, entries, programs=programs, simulated_local=simulated_local,
                      pin=pin, search_grants=grants, allow_add=allow_add, controller_factory=controller_factory)
        async with Channel(runtime.records, batch.handle):
            await batch.dispatcher.router.start_monitor(batch.dispatcher.wake)
            batch.done = asyncio.create_task(batch._pump())
            try:
                yield batch
            finally:
                batch.closed = True
                batch.dispatcher.control.changed()
                batch.wake.set()
                for key in batch.registered:
                    # Withdraw future grants only. An active effect may still own real resources.
                    batch.dispatcher.update(key, cancelled=True)
                await asyncio.gather(batch.done, *batch.tasks.values(), return_exceptions=True)
                await batch.dispatcher.router.stop_monitor()
    finally:
        await runtime.close()
