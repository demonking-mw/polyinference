"""Single-coordinator process gate shared by interactive and batch hosts.

Wait before taking residency. A grant covers just one step. Completion hands
the seat back to the policy before a graph can request its next step. The OS
still checks grants, accounts, permits, process residency and physical slots.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from heapq import nsmallest
from time import perf_counter
from typing import Callable

from ..ports import RecordConflict
from ..primitives import now
from ..runtime.mcp_deadline import MCPDeadline
from ..runtime.processes import ResidentCapacityFull
from .managed import ManagedIO
from .observations import PROJECTED_WAITS, TOP_HOLD, step_estimates
from .parking import Parking
from .policy import (
    AGING_LIMIT,
    PRIORITIES,
    Candidate,
    FeedbackPolicy,
    Policy,
    after_step,
    priority_level,
    relief_order,
    shared_slack,
)
from .port import LeaseEnded, ProcessControl
from .recovery import Recovery
from .replies import recover_replies
from .routing import Router, RouteRequest, prepare_config
from .timing import eligible_seconds, parse_time

__all__ = ["Cancelled", "Dispatcher", "ManagedIO", "open_managed", "prepare_config"]

# A new Top graph or a returning Top result has a few event-loop callbacks
# before its next ticket or publication. Let those run before synchronous
# setup for a lower priority step. No worker, account or route is held.
TOP_CALLBACK_SECONDS = 0.05
# Returning a reply can involve several durable journal writes. Allow
# extra time only if a competing ordinary step can still meet its target.
TOP_RETURN_SECONDS = 0.16
# Give a scheduled synchronous call the last lane just before release.
# Look farther ahead only to save an explicit, achievable soft target.
TOP_GUARD_SECONDS = 15
TOP_TARGET_LOOKAHEAD = 60


class Releases:
    """One host alarm. Let a due Top arrival reach the next selection."""

    def __init__(self):
        self.alarm = None
        self.first_top = None
        self.projections = []
        self.until = None

    def watch(self, wake, starts=()):
        # The host already checks dependencies, pins and activation. These
        # times only wake its loop. An alarm never creates a process ticket.
        if self.alarm:
            self.alarm.cancel()
            self.alarm = None
        self.wake = wake
        self.until = self.first_top = earliest = None
        self.top = []
        projections = []
        for start, order, *model in starts:
            if earliest is None or start < earliest:
                earliest = start
            if order is not None:
                self.top.append((start, order))
                if model and model[0] and model[0].start == start:
                    projections.append((start, order, model[0]))
                if self.first_top is None or start < self.first_top:
                    self.first_top = start
        self.projections = nsmallest(16, projections, key=lambda item: item[:2])
        if earliest is not None:
            delay = max(0, (earliest - now()).total_seconds())
            self.alarm = asyncio.get_running_loop().call_later(delay, wake.set)

    def due(self, at):
        if self.first_top is None or self.first_top > at:
            return None
        # A worker, quota or observation wake can beat the calendar timer.
        # Use the earliest Top order among all starts missed during a stall.
        self.wake.set()
        return min(order for start, order in self.top if start <= at)

    def delay(self, contender, order):
        if order is None or contender.level == 4 and contender.top_order <= order:
            return 0
        at = perf_counter()
        if self.until is None:
            self.until = at + TOP_CALLBACK_SECONDS
        return max(0, self.until - at)


class Cancelled(Exception):
    """Cancellation acknowledged at an operation boundary."""


class WindowClosed(TimeoutError):
    """A required step missed its authorized window."""


async def open_managed(runtime):
    await runtime.open(managed_contract={"host": "batch", "version": 1})
    await recover_replies(runtime)


def _earliest(*values):
    return min(v for v in values if v is not None)


@dataclass
class Objective:
    id: str
    agent: str
    sequence: int
    priority: str
    cutoff: datetime
    top_order: int
    created: datetime
    target_at: datetime | None = None
    release_at: datetime | None = None
    stop_sending_at: datetime | None = None
    paused: bool = False
    cancelled: bool = False
    background: bool = False
    bindings: dict = field(default_factory=dict)
    approved: dict = field(default_factory=dict)
    phases: dict = field(default_factory=dict)
    budget: dict = field(default_factory=dict)
    on_start: Callable | None = None
    feedback: int = 0
    burst: float = 0
    last_turn: int = 0
    wait: float = 0
    eligible: float = 0
    last_progress: datetime | None = None
    reason: str = "Waiting for a ready step"
    binding: str | None = None
    next_event: datetime | None = None
    position: int | None = None
    duration: float = 1
    sent: bool | None = False
    decision: object | None = None
    future_role: tuple[str, str] | None = None
    future_classification: str = "project"
    forecast_request: RouteRequest | None = None
    preparation_until: datetime | None = None
    first_route_claimed: bool = False
    policy_ms: float | None = None
    preparing: set[str] = field(default_factory=set, repr=False)
    admission_wait: dict | None = None
    step_waits: dict = field(default_factory=dict)
    top_followup: tuple[str, int] | None = None
    expiry_clock: MCPDeadline | None = None
    send_clock: MCPDeadline | None = None

    @property
    def level(self):
        return priority_level(self.priority, self.feedback)

    def phase(self, step):
        return {**self.phases.get("*", {}), **self.phases.get(step, {})}

    def window(self, step):
        data = self.phase(step)
        lower = max(filter(None, (self.release_at, data.get("not_before"))), default=None)
        end = _earliest(self.cutoff, data.get("expires_at"))
        stop = _earliest(end, self.stop_sending_at, data.get("stop_sending_at"))
        return lower, data.get("target_at") or self.target_at, stop, end

    def deadline_clock(self, cutoff, *, sending):
        """Apply an earlier step limit to the host's original elapsed allowance."""
        clock = self.send_clock if sending and self.send_clock else self.expiry_clock
        if clock is None or cutoff >= clock.cutoff:
            return clock
        # Shift both ends by the same interval. Starting a new clock at
        # dispatch could extend the original grant after wall-clock rollback.
        earlier_us = (clock.cutoff - cutoff) // timedelta(microseconds=1)
        return MCPDeadline(cutoff, clock.domain, clock.monotonic_cutoff_ns - earlier_us * 1000)

    def window_closed(self, at, cutoff, *, sending):
        clock = self.deadline_clock(cutoff, sending=sending)
        return at >= cutoff or (clock is not None and not clock.remaining())

    def request(self, pid, role, step, *, classification="project", input_tokens=0, locations=()):
        start, target, stop, end = self.window(step)
        phase = self.phase(step)
        binding = self.bindings.get(role)
        if phase.get("locations"):
            locations = tuple(loc for loc in phase["locations"] if not locations or loc in locations)
            if not locations:
                raise ValueError("Conflicting inference location constraints")
        if role in self.approved:
            choices = tuple(self.approved[role])
            if phase.get("bindings"):
                choices = tuple(b for b in choices if b in phase["bindings"])
            if not choices:
                raise ValueError("No permitted destination for this role")
            phase["bindings"] = choices
        return RouteRequest(
            process_id=pid, objective_id=self.id, role=role, phase=step,
            binding=None if binding == "auto" else binding,
            scheduled=self.release_at is not None, background=self.background,
            reserve_eligible=self.priority in {"high", "top"},
            classification=classification, input_tokens=input_tokens, priority=self.level,
            locations=locations, start=start, target=target,
            cutoff=stop, expires=end, **self.budget,
            **{k: phase[k] for k in ("models", "bindings", "bracket", "effort", "output_tokens",
                                     "tools", "modalities", "output_format", "session") if k in phase},
        )


@dataclass
class Ticket:
    job: Objective
    pid: str
    step: str
    future: asyncio.Future
    ready_at: datetime
    request: RouteRequest | None = None
    pool: str | None = None
    admitted: datetime | None = None
    decision: object | None = None
    credit: float = 0
    since: datetime | None = None
    replay: bool = False
    accounted: bool = False
    retry_at: datetime | None = None
    wait_estimate: tuple[datetime, datetime] | None = None
    protected_for: str | None = None
    started: bool = False
    revoked: bool = False
    yield_requested: bool = False
    top_at_entry: int = 0
    blocked: bool = False
    prior_service: float = 0

    def earned(self, at):
        return self.credit + (max(0, (at - self.since).total_seconds()) if self.since else 0)

    @property
    def sending(self):
        return not self.replay and bool(self.request or self.pool)

    @property
    def deadline(self):
        _, _, stop, expiry = self.job.window(self.step)
        return stop if self.sending else expiry

    def expired(self, at):
        return self.job.window_closed(at, self.deadline, sending=self.sending)

    def candidate(self, at, agent_turns):
        job = self.job
        target = job.window(self.step)[1]
        slack = (target - at).total_seconds() - job.duration if target else None
        p75 = 0
        if target and self.request and self.decision and self.decision.binding:
            p75 = next((c.recent_p75_seconds or 0 for c in self.decision.candidates
                        if c.binding == self.decision.binding), 0)
        continuation = bool(job.last_turn and (not job.last_progress or self.ready_at >= job.last_progress))
        return Candidate(self.pid, job.agent, job.sequence, job.level, job.top_order,
                         self.earned(at), slack,
                         agent_turns.get(job.agent, 0), job.last_turn, job.eligible, p75, continuation)


class Dispatcher:
    """One event loop, one owner. No daemon or background thread on import."""

    def __init__(self, runtime, *, policy: Policy | None = None, clock=now, router=None):
        self.runtime = runtime
        self.records = runtime.records
        self.clock = clock
        self.policy = FeedbackPolicy() if policy is None else policy
        self.router = router or Router(runtime, clock=clock)
        self.jobs: dict[str, Objective] = {}
        self._forecast = None
        if isinstance(self.router, Router):
            self.router.handoff_state = self._handoff_state
        self.waiting: dict[str, Ticket] = {}
        self.active: dict[str, Ticket] = {}
        self.recovery = Recovery(runtime, unavailable=lambda: self.unavailable, active_ticket=self.active.get)
        self._timer = None
        self._scheduled = False
        self._failure = None
        # (Top arrival order for a starting driver, bounded wake time).
        # Returning results yield immediately to every ready Top request.
        self._top_callbacks: dict[str, tuple[int | None, float | None]] = {}
        self.releases = Releases()
        self.draining = False
        self.closing = False
        self._order = 0
        self.last_latency_ms = 0.0
        self._agent_turns = {}
        self._top_grants = self._last_relief = 0
        self._turn = 0
        self.control = ProcessControl(self)
        self.recovery.restore_workers()
        self.parking = Parking(self)
        if (not self.control.manual and type(self.policy) is FeedbackPolicy
                and isinstance(self.router, Router) and getattr(runtime, "model_retries", None)):
            runtime.processes.retry_waiter = True
            runtime.model_retries.checkpoint = self._retry_checkpoint
        runtime.process_control = self.control
        for key, _, row in self.records.scan("scheduler/agent/"):
            self._agent_turns[key.removeprefix("scheduler/agent/")] = row["turn"]
            self._turn = max(self._turn, row["turn"])

    def register(self, id, *, agent, sequence, cutoff, priority="auto", top_order=None, bindings=None,
                 target_at=None, release_at=None, stop_sending_at=None, paused=False, on_start=None,
                 phases=None, budget=None, background=None, created_at=None, future_role=None, approved=None,
                 future_classification="project", expiry_clock=None, send_clock=None):
        priority_level(priority)
        if id in self.jobs:
            raise ValueError("Duplicate scheduler objective")
        if any(value is not None and value.utcoffset() is None
               for value in (cutoff, target_at, release_at, stop_sending_at)):
            raise ValueError("Scheduling times require an explicit offset")
        self._order = max(self._order + 1, top_order or 0, sequence)
        job = Objective(id, agent, sequence, priority, cutoff, top_order or self._order,
                        created_at or self.clock(), target_at, release_at, stop_sending_at,
                        paused=paused, on_start=on_start, bindings=dict(bindings or {}),
                        expiry_clock=expiry_clock, send_clock=send_clock,
                        phases=phases or {}, budget=budget or {}, approved=dict(approved or {}),
                        background=priority == "low" if background is None else background)
        job.future_role = future_role
        job.future_classification = future_classification
        saved = self.records.get("scheduler/thread/" + id)
        if saved:
            facts = saved[1]
            job.last_turn = facts["turn"]
            job.feedback = facts["feedback"]
            job.burst = facts.get("burst", 0)
            job.wait = facts["wait"]
            job.eligible = facts.get("eligible", job.wait)
            job.last_progress = datetime.fromisoformat(facts["at"])
            job.duration = facts["duration"]
            job.sent = facts["sent"]
        # A predicted follow-up can already have a publication timer.
        # Registration is the single transition to a real driver. Give
        # that driver its own bounded turn even after a slow commit.
        self._top_callbacks.pop(id, None)
        self.jobs[id] = job
        self._refresh_prediction(job)
        self.control.changed()
        return job

    def update(self, id, *, priority=None, paused=None, cancelled=None, top_order=None, first_wait=None):
        job = self.jobs[id]
        if priority is not None:
            priority_level(priority)
            if priority == "top" and job.priority != "top":
                self._order = max(self._order + 1, top_order or 0)
                job.top_order = top_order or self._order
            job.priority = priority
        if paused is not None and job.paused != paused:
            job.paused = paused
            for ticket in (*self.waiting.values(), *self.active.values()):
                if ticket.job is job and (not ticket.started or ticket.admitted is None):
                    self._eligibility(ticket, first_wait=first_wait)
        if cancelled:
            job.cancelled = True
        if job.level != 4 or job.paused or job.cancelled:
            self._top_callbacks.pop(id, None)
        self._refresh_prediction(job)
        self.control.changed()
        self.wake()

    def remove(self, id):
        if any(t.job.id == id for t in (*self.waiting.values(), *self.active.values())):
            raise RuntimeError("Cannot forget an outstanding scheduler ticket")
        job = self.jobs.pop(id, None)
        if self._top_callbacks.pop(id, None) is not None:
            self.wake()
        if job and job.forecast_request:
            self._forecast = None
        self.control.changed()

    def pause_clocks(self, id, paused, previous=None):
        """Stage every unserved clock for the same commit as its control.

        These two adapters delimit the objective by a dot, which is forbidden
        in both invocation IDs and chat turn IDs. A graph may have waiting
        tickets without live drivers during recovery.
        """
        at = self.clock()
        for prefix in (f"batch-{id}.host-", f"ga-{id}."):
            for record, _, ready in self.records.scan("scheduler/ready/" + prefix):
                pid = record.removeprefix("scheduler/ready/")
                ticket = self.active.get(pid) or self.waiting.get(pid)
                if (ticket and ticket.started and ticket.admitted) or self.records.get("scheduler/service/" + pid):
                    continue
                scope = self.records.get("scheduler/scope/" + pid)
                if (scope and scope[1]["objective"] != id) or (ticket and ticket.job.id != id):
                    raise ValueError("Changed scheduler process ownership")
                revision, saved = self.records.get("scheduler/eligibility/" + pid) or (
                    0, {"credit": 0, "since": ready["at"]})
                prior = (previous or {}).get(pid, saved)
                credit = ticket.earned(at) if ticket else eligible_seconds(prior, at)
                resume = max(at, parse_time(ready["at"]))
                if ticket and ticket.started and ticket.retry_at:
                    resume = max(resume, ticket.retry_at)
                since = None if paused else resume.isoformat()
                yield pid, revision, {"ready_at": ready["at"], "credit": credit, "since": since}

    def _eligibility(self, ticket, *, restore=False, first_wait=None):
        """Keep accrued service credit while excluding time deliberately paused."""
        key = "scheduler/eligibility/" + ticket.pid
        saved = self.records.get(key)
        # The durable chat control already froze this clock. Sampling it
        # again here would add the commit latency to an unstarted ticket.
        staged = ticket.job.step_waits.get(ticket.pid) or first_wait
        if staged and parse_time(staged["ready_at"]) == ticket.ready_at:
            ticket.credit = staged["credit"]
            ticket.since = parse_time(staged["since"])
        elif restore:
            # Until the first process starts, a workspace pause/resume may
            # have committed while the recovered ticket had no live driver.
            # Older tickets without a matching chat-head clock keep their
            # original scheduler evidence.
            wait = ticket.job.admission_wait
            if wait and datetime.fromisoformat(wait["ready_at"]) == ticket.ready_at:
                ticket.credit = wait["credit"]
                ticket.since = datetime.fromisoformat(wait["since"]) if wait["since"] else None
            elif saved:
                ticket.credit = saved[1]["credit"]
                since = saved[1]["since"]
                ticket.since = datetime.fromisoformat(since) if since else None
            else:
                ticket.since = ticket.ready_at
        elif saved and ticket.job.paused == (saved[1]["since"] is None):
            # The batch owner already committed this clock and its receipt.
            ticket.credit = saved[1]["credit"]
            ticket.since = parse_time(saved[1]["since"])
        if ticket.job.paused == (ticket.since is None):
            return
        at = self.clock()
        ticket.credit = ticket.earned(at)
        ticket.since = None if ticket.job.paused else max(at, ticket.ready_at)
        self.records.compare_and_publish({key: saved[0] if saved else 0}, {key: {
            "credit": ticket.credit, "since": ticket.since.isoformat() if ticket.since else None,
        }})

    def snapshot(self, id):
        at = self.clock()
        job = self.jobs[id]
        # Match the accumulated per-step clocks in _complete. Parallel
        # branches need their own admission timestamps, and replayed
        # service has already contributed to the durable thread totals.
        ticket = waiting = None
        wait, eligible = job.wait, job.eligible
        for group in (self.active, self.waiting):
            for step in group.values():
                if step.job is not job:
                    continue
                if group is self.active:
                    ticket = ticket or step
                else:
                    waiting = waiting or step
                if not step.accounted:
                    until = step.admitted or at
                    wait += max(0, (until - step.ready_at).total_seconds() - step.prior_service)
                    eligible += step.earned(until)
        status, reason = ("running", job.reason) if ticket else ("waiting", job.reason)
        if job.cancelled or job.paused:
            status = ("cancelling" if ticket else "cancelled") if job.cancelled else (
                "pausing" if ticket else "paused")
            reason = "Waiting for a safe checkpoint" if ticket else "Stopped at a safe checkpoint"
        elif self.unavailable and not ticket:
            reason = "Scheduler unavailable. Reopen with the pinned policy"
        elif job.release_at and job.release_at > at:
            status, reason = "scheduled", "Waiting for the scheduled start"
        elif ticket and ticket.yield_requested:
            reason = "Preemption requested at the next safe checkpoint"
        elif ticket and job.level < 4 and any(t.job.level == 4 and not t.job.paused
                                               for t in self.waiting.values()):
            reason = "Yielding at the next safe checkpoint for Top work"
        start, finish = step_estimates(self, job, ticket, waiting, at)
        current = ticket or waiting
        choice = current.decision if current and current.request and not current.replay else None
        route = getattr(self.router, "nodes", {}).get(choice.binding) if choice else None
        provider = ({"binding": route.name, "model": route.endpoint.model,
                     "location": route.endpoint.inference_location, "selected": bool(ticket)}
                    if route else None)
        return dict(status=status, reason=reason, priority=job.priority, effective_priority=PRIORITIES[job.level],
                    binding=job.binding, position=None if ticket else job.position, sent=job.sent, provider=provider,
                    last_progress=job.last_progress.isoformat() if job.last_progress else None,
                    next_event=job.next_event.isoformat() if job.next_event else None,
                    protected_for=waiting.protected_for if waiting and not ticket and reason == TOP_HOLD else None,
                    wait_seconds=round(wait, 3), eligible_seconds=round(eligible, 3),
                    estimated_start=start, estimated_finish=finish,
                    policy_ms=job.policy_ms)

    def wake(self):
        if not self.waiting or self._scheduled:
            return
        self._scheduled = True
        asyncio.get_running_loop().call_soon(self._pump)

    @property
    def unavailable(self):
        return self._failure is not None or self.control.expired

    def fail_policy(self, exc):
        self._failure = type(exc).__name__
        self.control.changed()

    def external_waits(self, *, barrier):
        """Explain the whole ready set, or return None if any driver can progress.

        One-shot owners must give up the writer for offline reconciliation.
        A pending physical call, including a parked read, still needs its
        original driver. A timer on any alternative also merits another pass.
        """
        if self.active or self.control.manual:
            return None
        conflicts = self.recovery.conflicts() if self.waiting and not barrier else None
        blocked = {}
        for ticket in self.waiting.values():
            if barrier or (conflicts and conflicts(ticket.pid, ticket.pool)):
                blocked[ticket.job.id] = "reconciliation"
                continue
            reason = "unknown account availability"
            decision = ticket.decision
            if (not decision or decision.state != "wait" or ticket.job.reason != reason
                    or any(c.state == "wait" and c.reason != reason for c in decision.candidates)):
                return None
            blocked.setdefault(ticket.job.id, reason)
        return blocked

    def _pump(self):
        self._scheduled = False
        if self._timer:
            self._timer.cancel()
            self._timer = None
        started = perf_counter()
        considered = tuple(t.job for t in self.waiting.values())
        try:
            self._select()
        except (Exception, asyncio.CancelledError) as exc:
            # Preserve every receipt and unsent ticket. A failed controller
            # cannot authorize a start, including an offer awaiting residency.
            self.fail_policy(exc)
            if self.waiting:
                self._timer = asyncio.get_running_loop().call_later(0.05, self.wake)
        finally:
            self.last_latency_ms = (perf_counter() - started) * 1000
            for job in considered:
                job.policy_ms = round(self.last_latency_ms, 3)
            if self.draining:
                # A graceful shutdown may finish immediately runnable graph
                # steps. Leave stalled work unsent for the original owner.
                for ticket in self.waiting.values():
                    if not ticket.future.done():
                        ticket.future.cancel()

    def _handoff_state(self, request, at):
        """Re-read the control state at every physical attempt, even inside a step."""
        job = self.jobs.get(request.objective_id)
        if self.unavailable or (job and job.cancelled):
            return True, False, ()
        if job and job.window_closed(at, request.cutoff or job.cutoff, sending=True):
            return True, False, ()
        return False, not job or job.priority in {"high", "top"}, self.forecast(at)

    def _refresh_prediction(self, job):
        if not job.future_role or not (job.release_at or job.phase(job.future_role[1]).get("not_before")):
            return
        self._forecast = None
        job.forecast_request = None
        if job.priority not in {"high", "top"} or job.paused or job.cancelled or job.first_route_claimed:
            return
        role, step = job.future_role
        locations = () if role == "general" or job.phase(step).get("locations") else (role,)
        try:
            job.forecast_request = job.request("future-" + job.id, role, step,
                                               classification=job.future_classification, locations=locations)
        except ValueError:
            # An infeasible request cannot consume protected capacity. The
            # normal admission path reports its own validation error.
            pass

    def forecast(self, at, *, preview=False):
        if not getattr(self.router, "needs_forecast", True):
            return ()
        if self._forecast:
            since, release, requests = self._forecast
            if since <= at and (not release or at < release):
                return requests
        # A quota timer can wake an older ticket before the host has even
        # observed a release. Start the bounded handoff on that first poll,
        # even after a stall. A preview cannot spend the preparation time.
        # Once a ticket exists, use its actual qualifications. A dependency
        # or slow graph without a ready ticket cannot hold quota indefinitely.
        waiting = {t.job.id: t for t in self.waiting.values()
                   if t.request and t.job.future_role == (t.request.role, t.step) and not t.replay}
        demand = []
        for job in self.jobs.values():
            request = job.forecast_request
            if not request or not request.scheduled:
                continue
            if request.start > at:
                demand.append(request)
                continue
            ticket = waiting.get(job.id)
            review = min(at + timedelta(milliseconds=250), request.cutoff - timedelta(microseconds=1))
            if ticket:
                request = ticket.request.model_copy(update={"priority": job.level, "reserve_eligible": True})
            else:
                until = job.preparation_until or at + timedelta(seconds=1)
                if not preview:
                    job.preparation_until = until
                review = min(review, until)
            # This is a projected debit, never a change to the actual start,
            # authorization or cutoff. Only the original ticket can be issued.
            if review > at:
                demand.append(request.model_copy(update={"start": review}))
        requests = tuple(demand)
        release = min((r.start for r in requests), default=None)
        if not preview:
            self._forecast = at, release, requests
        return requests

    def future(self, at):
        return tuple(j.forecast_request for j in self.jobs.values()
                     if j.forecast_request and j.forecast_request.start > at)

    def _deadline_order(self, at, ready):
        if not isinstance(self.policy, FeedbackPolicy) or not any(c.slack is not None for c in ready):
            return self.policy.order(tuple(ready))
        demand = {}
        for candidate in ready:
            if candidate.slack is None:
                continue
            ticket = self.waiting[candidate.process_id]
            job = ticket.job
            due = (job.window(ticket.step)[1] - at).total_seconds()
            duration = job.duration
            resources = [("workers", self.runtime.config.max_workers)]
            # A previous wait identifies the slot this request is contending
            # for without making an extra placement or touching provider state.
            decision = ticket.decision
            if ticket.request and decision and decision.binding:
                node = getattr(self.router, "nodes", {}).get(decision.binding)
                chosen = next((c for c in decision.candidates if c.binding == decision.binding), None)
                if node and chosen:
                    resources.append((("pool", node.pool), chosen.capacity))
                    if chosen.account_capacity:
                        resources.append((("account", node.account), chosen.account_capacity))
                    duration = max(duration, chosen.recent_p75_seconds or 0)
            demand[ticket.pid] = due, duration, resources
        return self.policy.order(shared_slack(ready, demand))

    def followup(self, id, next_top):
        job = self.jobs.get(id)
        if job and job.top_followup != next_top:
            if job.top_followup:
                self._top_callbacks.pop(job.top_followup[0], None)
            job.top_followup = next_top

    def top_callback(self, id, *, returning=False):
        job = self.jobs[id]
        if job.level == 4 and isinstance(self.policy, FeedbackPolicy) and not job.paused and not job.cancelled:
            # Once the graph commits a ready successor, its original Top
            # order applies again. Never extend an already running timer
            # or turn a ready continuation back into a result notification.
            prior = self._top_callbacks.get(id)
            if prior is None:
                self._top_callbacks[id] = (None if returning else job.top_order, None)
            elif not returning and prior[0] is None:
                end = prior[1]
                if end is not None:
                    end = min(end, perf_counter() + TOP_CALLBACK_SECONDS)
                self._top_callbacks[id] = job.top_order, end

    def _callback_delay(self, contender, slack=None):
        # Start the clock only when a competing grant could take a worker.
        # An earlier Top may still be restoring its next process. A result
        # that is already returning never holds up another synchronous turn.
        at = until = perf_counter()
        for key, (order, end) in tuple(self._top_callbacks.items()):
            if end is not None and end <= at:
                del self._top_callbacks[key]
                continue
            if contender.level == 4 and (order is None or order >= contender.top_order):
                continue
            if end is None:
                end = at + (TOP_RETURN_SECONDS if order is None else TOP_CALLBACK_SECONDS)
                self._top_callbacks[key] = order, end
            if order is None and slack is not None and slack < end - at:
                # Reuse the original start, including time already spent on
                # this publication. Never rearm the timer on a second poll.
                end -= TOP_RETURN_SECONDS - TOP_CALLBACK_SECONDS
            until = max(until, end)
        return until - at

    def _protect_top(self, ticket, decision, plan, at, projections):
        """Hold only a contested last slot. A submitted effect is never interrupted."""
        if (not projections or not plan or self.draining or ticket.replay
                or ticket.job.level == 4 or ticket.earned(at) >= AGING_LIMIT):
            return None
        selected = next(c for c in decision.candidates if c.binding == decision.binding)
        busy = max(selected.estimated_seconds, selected.recent_p75_seconds or 0)
        target = ticket.job.window(ticket.step)[1]
        worker_full = self.parking.occupied() + 1 >= self.runtime.config.max_workers
        for start, _, forecast in projections:
            gap = (start - at).total_seconds()
            if gap > TOP_TARGET_LOOKAHEAD or gap >= busy:
                break
            if gap <= 0 or forecast.objective_id == ticket.job.id:
                continue
            if forecast.cutoff and start >= forecast.cutoff:
                continue
            service_budget = (forecast.target - start).total_seconds() if forecast.target else None
            early = gap > TOP_GUARD_SECONDS
            if early and (service_budget is None or service_budget <= 0):
                continue
            # Forecast only from currently eligible routes. Recheck the real
            # ticket on release, including its actual inputs and permissions.
            cost = plan.contested_seconds(selected.binding, forecast, worker_full=worker_full,
                                          service_budget=service_budget)
            if cost is None:
                continue
            resume = start + timedelta(seconds=cost)
            if forecast.expires and resume > forecast.expires:
                continue
            if early and not resume <= forecast.target < at + timedelta(seconds=busy + cost):
                # Compare actual clock instants. Subtracting fractional
                # release offsets can make a tie appear just late.
                continue
            finish = resume + timedelta(seconds=selected.estimated_seconds)
            if finish < ticket.deadline and (not target or target <= at or finish <= target):
                # The wake is the Top release. This ticket can only use
                # that lane once the protected step is expected to finish.
                ticket.wait_estimate = resume, finish
                ticket.protected_for = forecast.objective_id
                return start
        return None

    def _select(self):
        at = self.clock()
        delay = 0.25
        candidates = []
        delayed_top = []
        for pid, t in list(self.waiting.items()):
            job = t.job
            release = job.window(t.step)[0]
            stop = t.deadline
            job.position = None
            job.next_event = None
            t.protected_for = None
            if t.future.done() or job.cancelled or job.window_closed(at, stop, sending=t.sending):
                self.waiting.pop(pid)
                self.control.changed()
                if not t.future.done():
                    t.future.set_exception(Cancelled("Cancelled before dispatch") if job.cancelled
                                           else WindowClosed("Request window closed before dispatch"))
                continue
            delay = min(delay, (stop - at).total_seconds())
            if self.unavailable:
                job.reason = "Scheduler unavailable. Reopen with the pinned policy"
                continue
            if job.paused or (release and release > at) or (t.retry_at and t.retry_at > at):
                if not job.paused:
                    if t.started and t.retry_at and t.retry_at > at:
                        job.reason = "Waiting for the automatic model retry"
                    job.next_event = min((v for v in (release, t.retry_at) if v and at < v < stop), default=None)
                    if job.next_event:
                        delay = min(delay, (job.next_event - at).total_seconds())
                    # The calendar stops watching a driver after setup. Its
                    # first or later step can still have a future start.
                    if (job.level == 4 and t.request and not t.replay and release and at < release < stop
                            and (not t.retry_at or t.retry_at <= release)):
                        delayed_top.append((release, job.top_order, t.request.model_copy(update={
                            "priority": job.level, "reserve_eligible": True})))
                continue
            if t.retry_at:
                t.retry_at = None
                self.control.changed()
            if t.request and not t.started:
                t.request = t.request.model_copy(update={
                    "priority": job.level, "reserve_eligible": job.priority in {"high", "top"},
                })
            candidates.append(t.candidate(at, self._agent_turns))
        # Coalesce initial steps only while the whole ready set is waiting
        # for preparation. A live arrival competes against *all* presented
        # tickets, including earlier Top work with a slow batch sibling.
        if candidates and not self.control.manual and all(
                self.waiting[c.process_id].job.preparing for c in candidates):
            for item in candidates:
                self.waiting[item.process_id].job.reason = "Waiting for other initial steps in the same batch"
        elif candidates:
            order = self._deadline_order(at, candidates)
            rescue = set()
            if type(self.policy) is FeedbackPolicy:
                order, rescue = relief_order(candidates, order, self._top_grants, self._last_relief,
                                             lambda pid: self.waiting[pid].top_at_entry)
            if len(order) != len(candidates) or set(order) != {c.process_id for c in candidates}:
                raise ValueError("Policy must order each ready process exactly once")
            ready = tuple(self.waiting[p].request for p in order if self.waiting[p].request)
            future = self.forecast(at)
            due = self.releases.due(at) if isinstance(self.policy, FeedbackPolicy) else None
            blocked = self.recovery.barrier()
            conflicts = self.recovery.conflicts()
            plan = self.router.plan(ready=ready, future=future) if hasattr(self.router, "plan") else None
            projections = self.releases.projections
            if delayed_top:
                projections = nsmallest(16, [*projections, *delayed_top], key=lambda item: item[:2])
            for pid in order:
                ticket = self.waiting[pid]
                job = ticket.job
                if self.control.manual and self.control.permitted != pid:
                    job.reason = "Awaiting a policy decision"
                    continue
                if blocked:
                    job.reason = "Waiting for reconciliation of an unresolved operation"
                    continue
                if conflicts(pid, ticket.pool):
                    job.reason = "Waiting for MCP reconciliation"
                    continue
                if self.parking.occupied() >= self.runtime.config.max_workers:
                    job.reason = "Waiting for a worker checkpoint"
                    continue
                if (self._top_callbacks or due is not None) and not self.draining and pid not in rescue:
                    target = job.window(ticket.step)[1]
                    slack = (target - at).total_seconds() - job.duration if target else None
                    preparing = self._callback_delay(job, slack)
                    remaining = max(self.releases.delay(job, due),
                                    preparing if preparing < (ticket.deadline - at).total_seconds() else 0)
                    if remaining > 0:
                        delay = min(delay, remaining)
                        job.reason = "Waiting for Top graph progress"
                        continue
                if ticket.pool:
                    saved = self.records.get("mcp/pool/" + ticket.pool)
                    occupied = sum(t.pool == ticket.pool for t in self.active.values())
                    if saved and max(len(saved[1]["holds"]), occupied) >= saved[1]["capacity"]:
                        job.reason = "Waiting for tool pool " + ticket.pool
                        continue
                if ticket.request:
                    request = ticket.request
                    decision = plan.choose(request) if plan else self.router.choose(
                        request, ready=tuple(r for r in ready if r is not request), future=future)
                    job.decision = decision
                    job.reason = decision.reason
                    if decision.wake_at and at < decision.wake_at < ticket.deadline:
                        job.next_event = decision.wake_at
                    if decision.binding:
                        job.duration = next((c.estimated_seconds for c in decision.candidates
                                             if c.binding == decision.binding), job.duration)
                    if decision.state == "wait":
                        ticket.decision = decision
                        if plan and decision.reason in PROJECTED_WAITS:
                            ticket.wait_estimate = plan.estimate_quota(request, decision)
                        if decision.wake_at:
                            delay = min(delay, (decision.wake_at - at).total_seconds())
                        continue
                    if decision.state != "run":
                        error = TimeoutError if decision.state == "expired" else ValueError
                        ticket.future.set_exception(error(decision.reason))
                        self.waiting.pop(pid)
                        continue
                    if (pid not in rescue and type(self.policy) is FeedbackPolicy
                            and (release := self._protect_top(ticket, decision, plan, at, projections))):
                        ticket.decision = decision
                        job.reason = TOP_HOLD
                        job.next_event = release
                        delay = min(delay, (release - at).total_seconds())
                        continue
                    try:
                        if plan:
                            if plan.claim(request, decision) is False:
                                job.reason = "Route availability changed before dispatch"
                                delay = 0
                                continue
                        else:
                            self.router.claim(request, decision, future=future)
                    except (ValueError, RecordConflict) as exc:
                        # A stale route or mismatched immutable input is local
                        # to this process. Do not poison the entire host.
                        self.router.settle(request)
                        ticket.future.set_exception(exc)
                        self.waiting.pop(pid)
                        continue
                    ticket.decision = decision
                    job.binding = decision.binding
                    if job.future_role == (request.role, ticket.step):
                        # The ledger now carries the provisional claim. Drop
                        # the forecast on every other compatible account.
                        job.first_route_claimed = True
                        self._refresh_prediction(job)
                else:
                    job.reason = "Running tool or host step"
                self.waiting.pop(pid)
                ticket.admitted = at
                self.active[pid] = ticket
                if job.level == 4 and not ticket.replay:
                    self._top_grants += 1
                job.position = None
                job.next_event = None
                ticket.future.set_result(ticket)
                self.control.changed()
                if pid in rescue:
                    self._last_relief = self._top_grants
                    # Recompute the order before offering any additional worker.
                    delay = 0
                    break
            # Queue ranks describe the remaining waiters. A grant or a
            # rejection in this same pass has already left the queue.
            if self.waiting:
                pending = (self.waiting[pid] for pid in order if pid in self.waiting)
                for position, step in enumerate(pending, 1):
                    if step.job.position is None:
                        step.job.position = position
        if self.waiting:
            if self._timer:
                self._timer.cancel()
            self._timer = asyncio.get_running_loop().call_later(max(0.005, delay), self.wake)

    @asynccontextmanager
    async def admit(self, id, pid, step, *, request=None, pool=None, pins=None):
        if self.closing:
            raise asyncio.CancelledError
        if pid in self.active or pid in self.waiting:
            raise RuntimeError("Process already has a scheduling ticket")
        job = self.jobs[id]
        release = job.window(step)[0]
        immutable = dict(pins or {})
        stop = job.window(step)[2]
        self.recovery.bind(pid, id, job.agent, stop, immutable=immutable,
                           send_clock=job.deadline_clock(stop, sending=True))
        if request and hasattr(self.router, "authority"):
            immutable.update(self.router.authority(request))
        key = "scheduler/ready/" + pid
        saved = self.records.get(key)
        if saved:
            ready = datetime.fromisoformat(saved[1]["at"])
        elif job.admission_wait:
            ready = datetime.fromisoformat(job.admission_wait["ready_at"])
            if release:
                ready = max(ready, release)
        else:
            ready = max(self.clock(), release or self.clock())
        if not saved:
            immutable[key] = {"at": ready.isoformat()}
        if immutable:
            self.records.compare_and_publish({}, {}, immutable)
        ticket = Ticket(job, pid, step, asyncio.get_running_loop().create_future(),
                        ready, request, pool)
        ticket.accounted = bool(saved and self.records.get("scheduler/service/" + pid))
        ticket.top_at_entry = self._top_grants
        ticket.retry_at = self.control.restore_wait(pid)
        process = self.records.get("process/" + pid)
        ticket.replay = bool(process and process[1]["state"] == "completed")
        if request and process and hasattr(self.router, "_replay"):
            ticket.replay = self.router._replay(request)
        self._eligibility(ticket, restore=True)
        job.admission_wait = None
        self._top_callbacks.pop(id, None)
        if job.top_followup:
            # The previous reply led to another step in this graph. The
            # following turn still has to wait for the answer.
            self._top_callbacks.pop(job.top_followup[0], None)
        self.waiting[pid] = ticket
        if job.forecast_request and request:
            self._forecast = None
        job.preparing.discard(id)
        self.control.changed()
        self.wake()
        try:
            await ticket.future
            while job.paused and not job.cancelled:
                await self._defer(ticket)
            if ticket.revoked:
                raise Cancelled("Policy activation was not committed")
            if job.cancelled:
                raise Cancelled("Cancelled before dispatch")
            yield ticket
            # The host checks objective expiry at publication. A tighter
            # step expiry must fence the result before a dependent can use
            # it, even when the OS has already settled the physical call.
            end = job.phase(step).get("expires_at")
            if end and end < job.cutoff and job.window_closed(self.clock(), end, sending=False):
                raise WindowClosed("Step expired before delivery")
        finally:
            if self.waiting.pop(pid, None) and not ticket.future.done():
                # A retry is shielded from its driver's cancellation. Do not
                # leave its separate waiter detached from the owning graph.
                ticket.future.cancel()
            if job.forecast_request and request:
                self._forecast = None
            if self.active.pop(pid, None):
                if ticket.request:
                    self.router.settle(ticket.request)
                self._complete(ticket)
            self.control.changed()
            self.wake()

    async def _retry_checkpoint(self, request, result, owner, not_before):
        """An OS retry cannot monopolize a worker across settled provider calls."""
        pid = request.scope.process_id
        ticket = self.active.get(pid)
        if (not ticket or not ticket.started or not ticket.request or ticket.replay
                or self.closing or self.runtime.closing or ticket.job.cancelled
                or self.runtime.dispatch_blocked()):
            return
        # Give the calendar and newly promoted chats a chance to present their tickets.
        await asyncio.sleep(0)
        delayed = not_before and not_before > self.clock()
        if not (delayed or self.waiting or len(self.active) > 1 or ticket.job.paused
                or self._top_callbacks or self.releases.first_top):
            return
        processes = self.runtime.processes
        if self.active.get(pid) is not ticket or not processes.handover_retry(request, result, owner):
            return
        at = self.clock()
        ticket.prior_service += max(0, (at - ticket.admitted).total_seconds())
        ticket.credit = ticket.earned(ticket.admitted)
        ticket.since = None if ticket.job.paused else max(at, not_before or at)
        ticket.top_at_entry = self._top_grants
        if result.actual_backend or result.extensions.get("polyinference/attempted-backend", {}).get("submitted"):
            ticket.job.sent = True
        await self._defer(ticket, not_before=not_before)
        while True:
            if ticket.job.cancelled or self.closing or self.runtime.closing or ticket.expired(self.clock()):
                raise Cancelled("Retry stopped before worker reactivation")
            if ticket.job.paused:
                await self._defer(ticket)
                continue
            try:
                processes.reattach_retry(pid, result.operation_id, owner)
                return
            except ResidentCapacityFull:
                await self._defer(ticket, retry=True)

    async def _defer(self, ticket, retry=False, not_before=None):
        """Give up the logical seat and provisional claim while nonresident."""
        self.active.pop(ticket.pid)
        if ticket.request:
            self.router.settle(ticket.request)
            job = ticket.job
            if job.future_role == (ticket.request.role, ticket.step):
                job.first_route_claimed = False
                self._refresh_prediction(job)
        if self.closing:
            raise asyncio.CancelledError
        ticket.retry_at = self.clock() + timedelta(milliseconds=50) if retry else not_before
        ticket.admitted = None
        ticket.future = asyncio.get_running_loop().create_future()
        self.waiting[ticket.pid] = ticket
        self.control.changed()
        self.wake()
        await ticket.future

    def _complete(self, ticket):
        job, at = ticket.job, self.clock()
        process = self.records.get("process/" + ticket.pid)
        if not process or process[1]["state"] in {"ready", "running"}:
            return
        key = "scheduler/service/" + ticket.pid
        if self.records.get(key):
            return
        service = ticket.prior_service + max(0, (at - ticket.admitted).total_seconds())
        job.wait += max(0, (ticket.admitted - ticket.ready_at).total_seconds() - ticket.prior_service)
        job.eligible += ticket.earned(ticket.admitted)
        effect = self.records.get("effect/ga-effect-" + ticket.pid)
        if ticket.request and effect:
            result = effect[1].get("result") or {}
            attempted = result.get("extensions", {}).get("polyinference/attempted-backend", {})
            if result.get("actual_backend") or attempted.get("submitted"):
                job.sent = True
        if not ticket.replay:
            blocked = bool(ticket.pool) and self.parking.blocked(ticket)
            job.feedback, job.burst = after_step(job.feedback, job.burst, service=service, blocked=blocked)
        job.duration = max(0.001, service)
        job.last_progress = at
        self._turn += 1
        job.last_turn = self._agent_turns[job.agent] = self._turn
        agent_key = "scheduler/agent/" + job.agent
        thread_key = "scheduler/thread/" + job.id
        facts = {"turn": self._turn, "at": at.isoformat(), "wait": job.wait, "feedback": job.feedback,
                 "duration": job.duration, "sent": job.sent, "eligible": job.eligible, "burst": job.burst}
        expected = {k: (self.records.get(k) or (0,))[0] for k in (agent_key, thread_key)}
        self.records.compare_and_publish(expected, {agent_key: {"turn": self._turn}, thread_key: facts},
                                         {key: {"turn": self._turn, "objective": job.id}})
        if ticket.request and ticket.started:
            self.top_callback(job.id, returning=True)
            if job.top_followup and isinstance(self.policy, FeedbackPolicy):
                # A queued chat head can become runnable when the graph
                # publishes this answer. Give publication one bounded chance
                # to present it. No model claim or admission moves between turns.
                key, order = job.top_followup
                self._top_callbacks.setdefault(key, (order, perf_counter() + TOP_CALLBACK_SECONDS))
        elif job.level == 4 and ticket.started and effect and effect[1]["state"] == "succeeded":
            # A document read must return through the graph before its
            # consuming model step is visible. No broker or read remains
            # active. Let this Top continuation compete in its original order.
            payload = effect[1]["request"]["payload"]
            if payload.get("effect_class") == "read" and payload.get("capability_id") == "sources.lookup." + job.id:
                self.top_callback(job.id)

    async def _start(self, id, process_id, perform):
        job = self.jobs[id]
        ticket = self.active[process_id]
        while True:
            if self.closing:
                raise asyncio.CancelledError
            if job.cancelled:
                raise Cancelled("Cancelled before process start")
            if self.unavailable:
                await self._defer(ticket)
                continue
            if job.paused:
                await self._defer(ticket)
                continue
            if ticket.expired(self.clock()):
                raise WindowClosed("Deadline expired waiting for OS residency")
            try:
                if job.on_start:
                    # Reserve the worker before reporting that this step is
                    # running. start() rechecks authority and reuses residency.
                    # A failed publication leaves a recoverable, unsent OS
                    # process with no driver capable of issuing the operation.
                    self.runtime.processes.admit(process_id)
                    try:
                        job.on_start()
                    except BaseException as exc:
                        self.fail_policy(exc)
                        raise
                driver = self.runtime.processes.start(process_id, perform)
                ticket.started = True
                self.control.changed()
                break
            except LeaseEnded as exc:
                # The lease can expire between selection and the OS guard.
                # No driver has started, so the next owner can retry this step.
                raise Cancelled("Lease ended before process start") from exc
            except ResidentCapacityFull:
                job.reason = "Waiting for OS residency"
                await self._defer(ticket, retry=True)
        if (ticket.request or ticket.pool) and job.sent is False:
            job.sent = None
        return await driver

    async def start_process(self, invocation_id, process_id, perform):
        process = self.records.get("process/" + process_id)
        if not process:
            raise ValueError("Register the OS process before requesting service")
        spec = self.records.get(process[1]["spec_ref"])[1]
        pool = None
        if self.runtime.mcp:
            catalog = self.runtime.mcp.config
            for alias in process[1]["capabilities"]:
                if alias in catalog.tools:
                    pool = catalog.servers[catalog.tools[alias].server].pool
        async with self.admit(invocation_id, process_id, spec["entry_point"], pool=pool):
            return await self._start(invocation_id, process_id, perform)
