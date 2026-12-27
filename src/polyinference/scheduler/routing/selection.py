"""Pure route qualification and deterministic selection over one capacity snapshot."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import cached_property
from math import ceil
from typing import get_args

from .codex_plan import RETRY
from .config import Node, model_tier
from .contracts import Candidate, Classification, Effort, RouteRequest
from .ledger import Capacity, Estimate, budget_block, reset

LABELS = get_args(Classification)
EFFORTS = get_args(Effort)


def closed(req, at):
    return bool((req.cutoff and at >= req.cutoff) or (req.expires and at >= req.expires))


def input_size(req, node, output):
    """Exact conservative byte bound for a V1 turn, or the caller's preview estimate."""
    if not req.prepared_inputs:
        return req.input_tokens
    base = next((size for name, size in req.prepared_inputs if name == node.name), None)
    if base is None:
        return None
    if not node.route.output_sizes or not output:
        return base
    budget = node.endpoint.reasoning_budget_for(output)
    return base + len(str(output)) + (len(str(budget)) if budget else 0)


def exclusion(node, req):
    if (req.binding and node.name != req.binding) or (req.bindings and node.name not in req.bindings):
        return "binding pin"
    if req.models and node.endpoint.model not in req.models:
        return "model restriction"
    return None


def qualify(config, node, req):
    return _qualify(config, node, req, output_limit(config, node, req))


def _qualify(config, node, req, output):
    route, endpoint = node.route, node.endpoint
    policy = config.data_policy
    if blocked := exclusion(node, req):
        return blocked
    if node.unavailable:
        return "provider client unavailable"
    if model_tier(endpoint) == 0:
        return "Terra excluded from managed inference"
    if req.bracket is not None and req.bracket != route.bracket:
        return "model bracket"
    if (route.roles and req.role not in route.roles) or (route.phases and req.phase not in route.phases):
        return "role or phase qualification"
    if req.locations and endpoint.inference_location not in req.locations:
        return "required placement"
    if policy and (node.name not in policy.allowed_destination_classes or
                   endpoint.inference_location not in policy.allowed_inference_locations):
        return "destination policy"
    if (LABELS.index(req.classification) > LABELS.index(route.maximum_classification) or
            policy and LABELS.index(req.classification) > LABELS.index(policy.maximum_classification)):
        return "input classification"
    if set(req.tools) - set(route.tools) or set(req.modalities) - set(route.modalities):
        return "required tools or modalities"
    if req.output_format not in route.formats or req.session and req.session not in route.sessions:
        return "output format or session"
    if node.billing == "metered" and not req.allow_metered:
        return "metered use forbidden"
    native = endpoint.protocol == "codex_app_server"
    if endpoint.protocol == "codex_proxy" or native and (endpoint.api_key_env or endpoint.inference_location != "cloud"):
        return "unsupported harness"
    if not native and endpoint.protocol != "anthropic" and not endpoint.supports_temperature:
        return "required generation settings unavailable"
    if req.effort and (not native or req.effort != endpoint.reasoning_effort):
        return "required reasoning effort"
    if native and (req.output_tokens or route.output_tokens or route.output_sizes):
        return "native output limit unsupported"
    size = input_size(req, node, output)
    if size is None:
        return "provider input preparation unavailable"
    pair = config.token_limits_for_binding(node.name)
    if pair and size > min(pair.input_tokens, config.limits.max_input_tokens_per_call):
        return "input exceeds local capacity"
    if req.prepared_inputs and size > config.request_byte_limit():
        return "provider request exceeds byte limit"
    if route.output_sizes and not output:
        return "no authorized output size"
    total = size + (output or 0)
    if route.context_tokens and total > route.context_tokens:
        return "context capacity"
    if route.verified_total_tokens and total > route.verified_total_tokens:
        return "verified total exceeded"
    if not node.limits.verified:
        return "account identity not verified"
    if any(w.unit == "tokens" for w in node.limits.windows) and not route.verified_total_tokens:
        return "token window needs a verified full-attempt bound"
    return None


def output_limit(config, node, req):
    pair = config.token_limits_for_binding(node.name)
    limits = (pair.output_tokens if pair else None, node.route.output_tokens, req.output_tokens)
    cap = min((limit for limit in limits if limit), default=None)
    if not node.route.output_sizes:
        return cap
    allowed = []
    for size in node.route.output_sizes:
        if cap is not None and size > cap:
            break
        bound = input_size(req, node, size)
        if bound is None or any(limit and bound + size > limit for limit in
                                (node.route.context_tokens, node.route.verified_total_tokens)):
            break
        if req.prepared_inputs and (bound > config.request_byte_limit() or
                pair and bound > min(pair.input_tokens, config.limits.max_input_tokens_per_call)):
            break
        allowed.append(size)
    if not allowed:
        return None
    index = 0 if req.priority == 1 else len(allowed) // 2 if req.priority == 2 else -1
    return allowed[index]


@dataclass
class Option:
    node: Node
    candidate: Candidate
    attempt: Estimate
    opportunity: float = 0
    contention: int = 0
    displaced: int = 0
    protects_target: bool = False
    recovery_at: datetime | None = None

    def block(self, state, reason, wake=None):
        self.candidate = self.candidate.model_copy(update={"state": state, "reason": reason, "wake_at": wake})
        return self


class Forecast:
    """Only quota is protected, never a physical seat or device."""

    def __init__(self):
        self.items = []
        self._cache = {}
        self._routes = {}

    def add(self, request, routes):
        # Protect the largest eligible debit, but any qualified binding
        # can make the account usable before the scheduled cutoff.
        self.items.append((request, max(bound for bound, _ in routes)))
        self._routes[request.objective_id, request.process_id] = routes

    @cached_property
    def owners(self):
        return frozenset(r.objective_id for r, _ in self.items)

    @cached_property
    def starts(self):
        self.items.sort(key=lambda entry: entry[0].start)
        return [r.start for r, _ in self.items]

    def prepare(self):
        # Both indexes are lazy so a standalone one-shot preview only
        # constructs what it needs.
        _ = self.starts, self.owners

    @cached_property
    def profiles(self):
        return set(self._routes.values())

    def projected(self, node, capacity, openings=None):
        """A scheduled release is not a debit while the account cannot serve it."""
        # One capacity snapshot belongs to exactly one planning pass.
        # Keep the live-owner projection separate from admission checks.
        key = self, openings is not None
        if key in capacity.forecasts:
            return capacity.forecasts[key]
        _, cooldown = capacity.health(node.account, node.limits)
        earliest = max(capacity.at, cooldown[0]) if cooldown else capacity.at
        floors = {}
        for routes in self.profiles:
            starts = []
            for bound, pool in routes:
                at = max(earliest, openings(node.account, pool)) if openings else earliest
                for window in node.limits.windows:
                    amount = bound if window.unit == "tokens" else 1
                    _, wake, _ = capacity.allowance(node.account, window, amount, 0,
                                                    revision=node.observation_revision)
                    at = max(at, wake, window.observed_at or at)
                starts.append(at)
            floors[routes] = min(starts)
        result = self
        if floors and self.starts[0] < max(floors.values()):
            # Reuse the calendar index on healthy accounts. A shifted
            # forecast belongs only to this capacity snapshot. Do not
            # resurrect past releases or age a debit before it can start.
            result = Forecast()
            for request, bound in self.items:
                if request.start <= capacity.at:
                    continue
                floor = floors[self._routes[request.objective_id, request.process_id]]
                if request.start < floor:
                    if closed(request, floor):
                        continue
                    request = request.model_copy(update={"start": floor})
                result.items.append((request, bound))
        capacity.forecasts[key] = result
        return result

    def protection(self, window, at, objective, *, since=None, projected=()):
        # The same forecast can span many rolling resets. Reuse a total
        # only while exactly the same future releases fall inside the window.
        first = bisect_right(self.starts, since or at)
        last = bisect_left(self.starts, reset(window, at))
        if since is not None and first < last:
            # At a projected wake, intervening protected calls may have
            # started already. Count them until their own window resets.
            first = bisect_right(self.starts, at, first, last, key=lambda start: reset(window, start))
        if first >= last:
            return 0, None
        cached = self._cache.get(window.unit)
        if not cached or cached[:2] != (first, last):
            units, processes = {}, {}
            for other, bound in self.items[first:last]:
                amount = bound if window.unit == "tokens" else 1
                units[other.objective_id] = units.get(other.objective_id, 0) + amount
                processes[other.objective_id, other.process_id] = amount
            cached = self._cache[window.unit] = first, last, sum(units.values()), units, processes
        _, _, total, units, processes = cached
        # A prepared ticket can appear both in the next host review and
        # as an earlier debit on this account. Replace only that process,
        # before capping protection, and keep other steps of its objective.
        total -= sum(processes.get(key, 0) for key in projected if key[0] != objective)
        while first < last:
            request = self.items[first][0]
            if request.objective_id != objective and (request.objective_id, request.process_id) not in projected:
                break
            first += 1
        release = self.starts[first] if first < last else None
        return total - units.get(objective, 0), release


def _resource_block(config, node, attempt, capacity):
    """Match the kernel's ordinary process ceilings before committing a binding."""
    if config.token_limits_for_binding(node.name):
        limit = node.endpoint.reserved_context_tokens
        if limit and attempt.tokens > limit:
            return "reject", "context reservation limit"
    for amount, used, process, run, reason in (
        (attempt.tokens, capacity.run_tokens, config.limits.max_total_tokens,
         config.run_token_budget - config.control_token_reserve, "token limit"),
        (attempt.cost, capacity.run_spend, config.limits.max_api_spend_microusd,
         config.run_spend_budget_microusd, "estimated spend limit"),
    ):
        if process and amount > process:
            return "reject", "process " + reason
        if run is not None and amount and amount + used > run:
            if amount <= run and capacity.accounts:
                return "wait", "run " + reason + " pending usage"
            return "reject", "run " + reason
    return None


def duration_seconds(route, tokens, typical):
    estimate = route.estimated_seconds + (tokens / route.tokens_per_second if route.tokens_per_second else 0)
    return max(estimate, typical or 0)


def evaluate(config, node: Node, req: RouteRequest, capacity: Capacity, *, future=None, retry=False,
             ceilings_only=False, availability=None):
    at = capacity.at
    endpoint, route, limits = node.endpoint, node.route, node.limits
    output = output_limit(config, node, req)
    rate = endpoint.estimated_microusd_per_token if node.billing == "metered" else 0
    tokens = route.verified_total_tokens or ((input_size(req, node, output) or 0) + (output or 0))
    # Unknown cloud output is not an estimate of zero billable tokens.
    priced = rate is not None and (rate == 0 or output is not None or route.verified_total_tokens)
    pool_active = capacity.pools[node.pool]
    account_active = capacity.accounts[node.account]
    unknown = not limits.available or bool(limits.known_until and at >= limits.known_until)
    plan = node.plan if limits.codex_plan else None
    stale_plan = limits.codex_plan and (not plan or not plan.observed <= at < plan.refresh)
    attempt = Estimate(tokens, ceil(tokens * rate) if priced else None, rate,
                       bool(route.verified_total_tokens), unknown, retry)
    typical, busy, samples = capacity.service(node)
    duration = duration_seconds(route, tokens, typical)
    remaining, opportunity, evidence = [], [], []
    reuse = None

    def result(state="run", reason="available", wake=None, recovery=None):
        # Freeze the complete evidence once after eligibility, including
        # the balance at this decision even when a route has to wait.
        candidate = Candidate(
            binding=node.name, model=endpoint.model, location=endpoint.inference_location,
            billing=node.billing, bracket=route.bracket, state=state, reason=reason, wake_at=wake,
            estimated_microusd=attempt.cost, estimated_seconds=duration, output_tokens=output,
            recent_median_seconds=typical, recent_p75_seconds=busy, duration_samples=samples,
            effort=endpoint.reasoning_effort if endpoint.protocol == "codex_app_server" else None,
            active=pool_active, capacity=endpoint.max_inflight, verified_total_tokens=route.verified_total_tokens,
            account_active=account_active, account_capacity=limits.max_inflight, quota_known=not (unknown or stale_plan),
            plan_windows=tuple((w.minutes, w.percent, w.reset) for w in plan.windows) if plan else (),
            plan_observed=plan.observed if plan else None,
            evaluated_at=at, limits=limits, remaining=tuple(remaining), window_evidence=tuple(evidence),
        )
        surplus = min(opportunity, default=0)
        if reuse is not None:
            availability[reuse] = candidate, surplus, recovery
        return Option(node, candidate, attempt, opportunity=surplus, recovery_at=recovery)

    if issue := _qualify(config, node, req, output):
        return result("reject", issue)
    if not priced and (config.run_spend_budget_microusd or config.limits.max_api_spend_microusd):
        return result("reject", "no full-attempt cost estimate")
    if issue := _resource_block(config, node, attempt, capacity):
        return result(*issue)
    if node.account in capacity.breaches:
        return result("reject", "verified bound breached")
    if issue := budget_block(req, capacity.objective.get(req.objective_id), attempt):
        return result(*issue)
    background = getattr(config, "background_budget", None)
    if req.background and background:
        if issue := budget_block(background, capacity.background, attempt):
            return result(issue[0], "background " + issue[1])
    if any(w.unit == "tokens" and tokens > w.limit for w in limits.windows):
        return result("reject", "attempt exceeds account window")
    if ceilings_only:
        return result()
    # After every per-request check, the remaining account evidence is
    # constant for this node and capacity snapshot. Token windows require
    # a verified, fixed charge. Keep future starts and reserve owners
    # private. Never reuse an attempt or a mutable placement decision.
    if (availability is not None and (not req.start or req.start <= at)
            and not (future and req.objective_id in future.owners)):
        reuse = node.name, output, attempt.cost, duration, req.reserve_allowed
        if reuse in availability:
            candidate, surplus, recovery = availability[reuse]
            return Option(node, candidate, attempt, opportunity=surplus, recovery_at=recovery)
    if stale_plan:
        return result("wait", "awaiting Codex plan evidence", at + RETRY)
    unknown_exhausted = capacity.unknown[node.account] >= limits.unknown_allowance
    if unknown and unknown_exhausted:
        return result("wait", "unknown account availability")
    waits = []
    recovery = at
    if plan:
        if until := plan.blocked_until(at):
            waits.append((until, "Codex subscription limit"))
    if req.start and at < req.start:
        waits.append((req.start, "scheduled start"))
    failures, cooldown = capacity.health(node.account, limits)
    if cooldown:
        waits.append(cooldown)
    if (future and not req.reserve_allowed and not account_active
            and any(w.unit == "tokens" for w in limits.windows)):
        # A pinned larger request can have no chance of recovering before
        # its cutoff even while a smaller alias fits now. Request windows
        # charge all aliases equally. Only settled accounting can establish
        # different eligibility at admission or transport handoff.
        future = future.projected(node, capacity)
    for window in limits.windows:
        if window.observed_at and window.observed_at > at:
            waits.append((window.observed_at, "account observation in future"))
        units = tokens if window.unit == "tokens" else 1
        protected, release = 0, None
        if future and window.reserve and not req.reserve_allowed:
            protected, release = future.protection(window, at, req.objective_id)
        left, wake, surplus, detail = capacity.allowance(
            node.account, window, units, min(protected, window.reserve), with_evidence=True,
            revision=node.observation_revision)
        evidence.append(detail)
        remaining.append(max(0, left))
        if window.anchor:
            opportunity.append(surplus / units)
        if wake is None or protected and wake > release:
            waits.append((release, "scheduled quota reserve"))
            # Even a finite renewal can fall after a forecast transfers
            # to another account. Recheck at its release, still subject
            # to the ordinary debits on this account.
            _, wake, _ = capacity.allowance(node.account, window, units, 0, revision=node.observation_revision)
        if wake > at:
            waits.append((wake, "account window"))
    if waits:
        wake, reason = max(waits)
        if wake > at:
            recovery = max(recovery, wake)
            if limits.known_until and recovery >= limits.known_until and unknown_exhausted:
                recovery = None
            return result("wait", reason, wake, recovery)
    if limits.max_inflight and account_active >= limits.max_inflight:
        return result("wait", "account concurrency")
    if pool_active >= endpoint.max_inflight:
        return result("wait", "physical pool busy")
    if failures >= limits.failures_before_probe and account_active:
        return result("wait", "recovery probe in flight")
    return result()


def projected_recovery(option, req, capacity, forecast, earlier, *, wake=None, openings=None, elsewhere=()):
    """Project overlapping windows at the combined wake. Never create a grant."""
    wake = wake or option.recovery_at
    node = option.node
    if not wake:
        return None
    if forecast and not req.reserve_allowed:
        forecast = forecast.projected(node, capacity, openings)
    # A reset or cooldown can move a rolling window over a new protected
    # start. Move strictly forward until all windows fit at the same instant.
    while True:
        known_until = node.limits.known_until
        if not node.limits.available or known_until and wake >= known_until:
            stale = sum(1 for a in earlier if not node.limits.available or a.at >= known_until)
            if capacity.unknown[node.account] + stale >= node.limits.unknown_allowance:
                return None
        if closed(req, wake):
            return None
        if not node.limits.windows or not (forecast or earlier):
            return wake
        charges = [a for a in earlier if a.at <= wake]
        projected = {(a.objective_id, a.process_id) for a in charges} if forecast else set()
        projected.update((a.objective_id, a.process_id) for a in elsewhere if a.at <= wake)
        next_fit = wake
        for window in node.limits.windows:
            units = option.attempt.tokens if window.unit == "tokens" else 1
            protected, release = 0, None
            if forecast and window.reserve and not req.reserve_allowed:
                protected, release = forecast.protection(window, wake, req.objective_id, since=capacity.at,
                                                         projected=projected)
            fit = capacity.projected_fit(node.account, window, wake, units, min(protected, window.reserve), charges,
                                         revision=node.observation_revision)
            if protected and (not fit or fit > wake):
                # An intervening forecast can age out before any of the
                # ordinary debits used to calculate this fit.
                renewal = reset(window, release)
                # A projected claim on another account retires only its
                # own forecast. Check again when that claim can start.
                if elsewhere:
                    renewal = min((a.at for a in elsewhere if wake < a.at < renewal), default=renewal)
                fit = min(fit, renewal) if fit else renewal
            next_fit = max(next_fit, fit)
        if next_fit == wake:
            return wake
        wake = next_fit


def select(options, req, at, recovery):
    """Optimize soft completion, resource alternatives, cost and model fidelity in that order."""
    # Once a soft target has passed, a charge cannot make it on time.
    # Keep explicit metered pins and paid-only workloads. Automatic fallback
    # waits for an eligible unmetered alternative before the hard cutoff.
    if req.target and req.target <= at and not req.binding:
        unpaid = [o for o in options if o.node.billing != "metered" and (
            o.candidate.state == "run" or o.candidate.state == "wait" and
            not closed(req, o.recovery_at or o.candidate.wake_at or at))]
        if unpaid:
            options = unpaid
    free = [o for o in options if o.candidate.state == "run"]
    waiting = [o for o in options if o.candidate.state == "wait"]
    if not free:
        if not waiting:
            return None
        return min(waiting, key=lambda o: (o.candidate.wake_at is None, o.candidate.wake_at, o.node.name))
    desired = min((end for end in (req.target, req.expires) if end), default=None)

    def rank(option):
        c = option.candidate
        finish = at + timedelta(seconds=c.estimated_seconds)
        late = (finish - desired).total_seconds() if desired else 0
        fidelity = -c.bracket if req.priority >= 3 else 0
        effort = EFFORTS.index(c.effort) if c.effort else 0
        return (max(0, late), option.displaced, c.billing == "metered", option.contention,
                c.estimated_microusd is None, c.estimated_microusd or 0, fidelity,
                -option.opportunity if c.billing == "subscription" else 0,
                -effort if req.priority >= 3 else effort,
                c.estimated_seconds, c.active / c.capacity, c.binding)

    best = min(free, key=rank)
    if not waiting:
        return best
    # A free device may be needed by a pinned peer. Compare alternatives
    # against the actual winning route, including its estimated completion.
    earliest = at + timedelta(seconds=best.candidate.estimated_seconds)
    if best.node.billing != "metered" and (not desired or earliest <= desired):
        # Prefer another timely prepaid opening to taking a constrained
        # peer's only slot. Mere slot pressure cannot justify buying a call.
        if not desired or not best.contention:
            return best
        waiting = [o for o in waiting if o.node.billing != "metered" and o.recovery_at
                   and o.node.pool != best.node.pool and o.node.account != best.node.account
                   and o.recovery_at + timedelta(seconds=o.candidate.estimated_seconds) <= desired]
    for option in sorted(waiting, key=lambda o: (o.candidate.wake_at is None, o.candidate.wake_at, o.node.name)):
        c = option.candidate
        metered = c.billing == "metered"
        price = best.candidate.estimated_microusd
        cheaper = (req.target and best.node.billing == "metered"
                   and c.estimated_microusd is not None
                   and (price is None or c.estimated_microusd < price))
        if not option.recovery_at or (metered and (not desired or earliest <= desired) and not cheaper):
            continue
        wake, conflict = recovery(option, best, earliest)
        if conflict:
            best = replace(best, protects_target=True)
            continue
        if not wake or req.cutoff and wake >= req.cutoff:
            continue
        finish = wake + timedelta(seconds=c.estimated_seconds)
        if not desired or finish <= desired:
            if not metered:
                return option
            # A timely metered recovery can be cheaper, or the only way
            # to meet a target. Keep looking for a timely prepaid option.
            best, earliest = option, finish
        elif finish < earliest or finish == earliest and (
                not metered and best.node.billing == "metered" or metered and cheaper):
            # When all choices miss, prefer earlier completion, then avoid a charge.
            best, earliest = option, finish
    return best
