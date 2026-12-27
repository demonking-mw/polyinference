"""Select lightweight chat heads before constructing resident graph drivers."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import NamedTuple

from .controls import FIRST
from .policy import AGING_LIMIT, Candidate, FeedbackPolicy, priority_level
from .routing import RouteRequest
from .timing import eligible_seconds, parse_time


def _rank(row, at, turns):
    s = row["scheduling"]
    wait = s.get("admission_wait")
    target = parse_time(s.get("target_at"))
    return FeedbackPolicy.key(Candidate(
        row["id"], row["chat_id"], row["sequence"], priority_level(s["priority"]), s["top_order"],
        eligible_seconds(wait, at) if wait else 0, (target - at).total_seconds() if target else None,
        turns.get(row["chat_id"], 0), 0,
    ))


class Deferral(NamedTuple):
    reason: str
    wake_at: datetime | None
    binding: str | None


class Admission:
    """Limit concurrent graph construction without creating a FIFO admission barrier.

    Immediate work has its own bounded queue. Under calendar pressure inspect
    the first model route of fresh turns before materialising a graph. A
    waiting estimate can postpone construction, never reject or authorize a
    request. Running and recovering graphs always use the real process gate.
    """

    def __init__(self, host):
        self.host = host
        self.deferred = {}
        self.pending_top = False
        self.at = None
        self.plan = None
        self.decisions = {}
        self.blocked = {}

    def _probe(self, row):
        s = row["scheduling"]
        role, phase = FIRST[row["agent"]]
        binding = row["models"][role]["binding"]
        approved = tuple(s.get("approved", {}).get(role, ()))
        level = priority_level(s["priority"])
        target = s.get("target_at")
        scheduled = bool(s.get("release_at"))
        requirements = (role, phase, binding, approved, row["classification"], level, s["background"], scheduled)
        if requirements in self.blocked:
            return self.blocked[requirements]
        expiry = parse_time(row["cutoff"])
        cutoff = min(expiry, parse_time(s.get("stop_sending_at")) or expiry)
        key = requirements, target, cutoff, expiry
        if key not in self.decisions:
            if not self.plan:
                gate = self.host.dispatcher
                self.plan = gate.router.plan(future=gate.forecast(self.at))
            request = RouteRequest(
                objective_id=row["id"], process_id="preview", role=role, phase=phase,
                binding=None if binding == "auto" else binding, bindings=approved,
                locations=() if role == "general" else (role,), classification=row["classification"],
                scheduled=scheduled, priority=level, background=s["background"],
                target=parse_time(target), cutoff=cutoff, expires=expiry,
            )
            choice = self.plan.choose(request)
            wait = None
            if choice.state == "wait":
                # Preserve the actual resource wake, never a caller-specific
                # expiry. If *all* choices are unavailable, a different
                # target cannot free a device or a quota window.
                candidates = choice.candidates
                wake = next((c.wake_at for c in candidates if c.binding == choice.binding), None)
                wait = Deferral(choice.reason, wake, choice.binding)
                if not any(c.state == "run" for c in candidates):
                    self.blocked[requirements] = wait
            self.decisions[key] = wait
        return self.decisions[key]

    def select(self, rows, at):
        self.deferred.clear()
        self.pending_top = False
        if not rows:
            return []
        owner = self.host
        workers = owner.config.max_workers
        rows.sort(key=lambda row: _rank(row, at, owner.dispatcher._agent_turns))
        # A process cannot earn worker turns if an endless stream of Top
        # releases prevents its graph from reaching the process gate.
        if rows[0]["scheduling"]["priority"] == "top":
            aged = [(eligible_seconds(s["admission_wait"], at), i) for i, row in enumerate(rows)
                    if (s := row["scheduling"]).get("admission_wait") and s["priority"] != "top"]
            if aged:
                age, index = max(aged, key=lambda pair: pair[0])
                if age >= AGING_LIMIT:
                    rows.insert(0, rows.pop(index))
        if owner.workspace.adapters:
            # Custom adapters can bypass graph admission. Retain their
            # original host concurrency contract.
            return rows[:max(0, workers - len(owner.tasks))]

        # Waiting steps holding no worker or issue permission cannot occupy
        # the last launch slot for a different account. Keep enough of each
        # wave visible to the process policy to use independent resources.
        active = [owner.workspace.runs[key] for key in owner.tasks
                  if owner.workspace.runs[key]["scheduling"].get("release_at")]
        gate = owner.dispatcher
        limit = max(4, workers * 2)
        calendar = sum(bool(r["scheduling"].get("release_at")) for r in rows)
        if len(active) + calendar <= limit:
            return rows

        stalled = {t.job.id for t in gate.waiting.values()
                   if t.job.paused or t.decision and t.decision.state == "wait"}
        preparing = {row["id"] for row in active} - stalled
        space = max(0, limit - len(preparing))
        # A parked read and the tickets behind its pool can fill the wave
        # without occupying a worker. Keep up to one independent driver per
        # worker visible, but don't prepare more searches on that basis.
        tool_waits = {t.job.id for t in gate.waiting.values() if t.pool}
        tool_waits.update(t.job.id for t in gate.active.values() if t.pid in gate.parking.waiting)
        independent_slots = workers - len(owner.tasks.keys() - stalled - tool_waits)

        self.at = at
        chosen = []
        self.decisions = {}
        self.blocked = {}
        self.plan = None
        # Keep a wave of unstarted Top heads even when the previous wave's
        # drivers are still collecting results. A presented step must still
        # win a worker and a route before it can run.
        top_slots = max(0, workers - sum(r["scheduling"]["priority"] == "top" and r["id"] not in stalled
                                        and not r.get("started_at") for r in active))
        # A resource can recover before the next host poll. Present enough
        # of its oldest scheduled Top contenders for the first dispatch,
        # including quota renewals and newly verified accounts. Aliases
        # sharing both the pool and account share these speculative places.
        represented = defaultdict(list)
        nodes = owner.dispatcher.router.nodes
        # An ordinary turn has to reach the process gate before it can earn
        # service during a continuous Top wave. Keep one contender visible,
        # even if the current holder has the only usable model slot.
        contender = any(r["scheduling"]["priority"] == "top" for r in rows)
        contended = {"physical pool busy", "account concurrency"}
        for ticket in owner.dispatcher.waiting.values():
            job = ticket.job
            if (job.level < 4 and not job.paused and not job.cancelled
                    and (not ticket.decision or ticket.decision.state != "wait"
                         or ticket.decision.reason in contended)):
                contender = False
            if job.release_at and job.level == 4 and not job.paused and ticket.decision:
                node = nodes[ticket.decision.binding]
                represented[node.pool, node.account].append(job.top_order)
        skipped = set()
        for row in rows:
            s = row["scheduling"]
            scheduled = bool(s.get("release_at"))
            top = s["priority"] == "top"
            role = FIRST[row["agent"]][0]
            route = role, row["models"][role]["binding"]
            independent = independent_slots > 0 and not row.get("search_tool")
            offer = contender and not top
            if scheduled and space <= 0 and not (top and top_slots > 0 or independent or offer):
                self.pending_top |= top
                skipped.add(route)
                continue
            # A newer arrival on the same route cannot use a separate
            # immediate queue to jump older contenders outside this wave,
            # unless they need the held tool and it can run independently.
            if not scheduled and route in skipped and not (independent or offer):
                continue
            prior = owner.workspace.runs.get(row.get("included_run"))
            # The actual driver must report a missing dependency even if
            # every provider is down. A satisfied dependency is just a new
            # first step for the purpose of the capacity check.
            if not row.get("started_at") and not s.get("legacy") and (not prior or prior["status"] == "completed"):
                wait = self._probe(row)
                if wait:
                    node = nodes[wait.binding]
                    orders = represented[node.pool, node.account]
                    seats = min(workers, node.endpoint.max_inflight, node.limits.max_inflight or workers)
                    represented_top = sum(order < s["top_order"] for order in orders) >= seats
                    if (not (offer and wait.reason in contended)
                            and (not scheduled or not top or represented_top)):
                        self.pending_top |= scheduled and top
                        self.deferred[row["id"]] = wait
                        continue
                    if top:
                        orders.append(s["top_order"])
            chosen.append(row)
            if not top:
                contender = False
            independent_slots -= 1
            if scheduled:
                space -= 1
                if top:
                    top_slots -= 1
        self.plan = None
        self.decisions.clear()
        return chosen
