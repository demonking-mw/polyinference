"""Runtime-owned grant checks for each managed physical inference attempt."""

from __future__ import annotations

import asyncio
from bisect import bisect_left, bisect_right, insort
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta
from operator import attrgetter
from shutil import which
from typing import NamedTuple
from uuid import uuid4

from ...contracts import OperationRequest, OperationResult
from ...primitives import canonical, digest, now, operation_fingerprint
from ...runtime.inference import EndpointError
from ...runtime.process_policy import artifacts
from ...system_settings import RuntimeConfig
from .codex_plan import PlanMonitor
from .config import catalog
from .contracts import Decision, Observation, RouteRequest
from .ledger import Capacity, Ledger, reset
from .observations import Observations
from .selection import (
    LABELS,
    Forecast,
    closed,
    duration_seconds,
    evaluate,
    exclusion,
    input_size,
    output_limit,
    projected_recovery,
    select,
)
from .shared import shared_limit

# Cache only content-free projections of identical requirements within one
# synchronous pass. Ledger identities are always rechecked at claim and send.
_requirements = attrgetter(*(k for k in RouteRequest.model_fields if k not in {"process_id", "objective_id"}))
_qualifications = attrgetter(*(k for k in RouteRequest.model_fields
                               if k not in {"process_id", "objective_id", "start", "target", "cutoff", "expires"}))


class RouteChanged(ValueError):
    """The advisory decision aged out before a claim was committed."""


class VerifiedUsageExceeded(EndpointError):
    """The provider finished, but violated its attested aggregate token bound."""

    retryable = False


class Router:
    """Use a config for offline preview or a leased kernel for guarded execution."""

    def __init__(self, runtime, *, clock=now):
        self.runtime = None if isinstance(runtime, RuntimeConfig) else runtime
        self.config = runtime if self.runtime is None else runtime.config
        self.clock = clock
        self.nodes = {node.name: node for node in catalog(self.config)}
        self.ledger = Ledger(None if self.runtime is None else runtime.records)
        self.observations = Observations(self.nodes, self.ledger.records)
        # Observations can tighten the original windows but never introduce
        # new quota reserves. Avoid constructing unused calendar forecasts.
        self.needs_forecast = any(w.reserve for a in self.observations.original.values() for w in a.windows)
        self._projection = None
        self.handoff_state = None
        self.claims = {}
        self._shared_holds = {}
        if self.runtime is not None:
            if getattr(runtime, "inference_guard", None) is not None:
                raise ValueError("A managed inference guard is already installed")
            if any(node.endpoint.retry_model or node.endpoint.input_token_count_path or
                   node.alias not in self.config.role_bindings for node in self.nodes.values()):
                raise ValueError("Prepare managed roles before kernel open")
            for name, node in self.nodes.items():
                endpoint = node.endpoint
                if runtime.clients.get(name) is None or (endpoint.protocol == "codex_app_server"
                        and (not endpoint.command or not which(endpoint.command[0]))):
                    self.nodes[name] = replace(node, unavailable=True)
            self.ledger.restore(self.nodes.values())
            runtime.inference_guard = self

    _monitor = None

    async def start_monitor(self, wake):
        monitor = PlanMonitor(self)
        if self.runtime is not None and monitor.commands and self._monitor is None:
            # Avoid sending the first request to a fallback simply because
            # an enabled subscription check has not had a chance to finish.
            await monitor.refresh()
            self._monitor = asyncio.create_task(monitor.poll(wake))

    async def stop_monitor(self):
        if self._monitor:
            self._monitor.cancel()
            await asyncio.gather(self._monitor, return_exceptions=True)
            self._monitor = None

    def account_state(self, name):
        return self.observations.state(name)

    def authority(self, request):
        """Immutable values to publish atomically with the host's existing input pins."""
        return self.ledger.authority(request)

    def observe(self, name, observation: Observation, *, expected_revision: int):
        """Trusted host only. Call on the owning runtime loop, never as a model capability."""
        return self.observations.publish(name, observation, expected_revision, self.clock())

    def _replay(self, request):
        if self.runtime is None:
            return False
        records = self.runtime.records
        pid = request.process_id
        process = records.get("process/" + pid)
        if not process:
            return False
        if process[1]["state"] == "completed":
            return True
        if process[1]["state"] != "running":
            return False
        # A crash may separate a committed OS reply from finishing its
        # process. Only restore an actual successful result. This grants
        # no transport claim and therefore cannot fund a new retry.
        root = "ga-effect-" + pid
        outcome = records.get("output-retry-outcome/" + root)
        op = outcome[1]["operation_id"] if outcome else root
        saved = records.get("effect/" + op)
        if not saved:
            return False
        if not outcome and saved[1]["state"] == "failed":
            return self._settled_retry(request, saved[1])
        result = saved[1].get("delivery_result") or saved[1].get("result") or {}
        return (result.get("state") == "succeeded" and result.get("execution_termination") == "confirmed_stopped"
                and saved[1]["request"]["scope"]["process_id"] == pid)

    def _settled_retry(self, request, original):
        """Follow issued retries across a crash before output-retry-outcome.

        Only the kernel can project or deliver the result. A verified chain
        allows it to do so without acquiring a fresh transport claim.
        """
        records = self.runtime.records
        retries = self.runtime.model_retries
        root = OperationRequest.model_validate(original["request"])
        if (root.operation_id != "ga-effect-" + request.process_id or root.scope.process_id != request.process_id
                or original["fingerprint"] != root.intent_digest or operation_fingerprint(root) != root.intent_digest):
            raise ValueError("Invalid original model request")
        base = root.operation_id
        previous = OperationResult.model_validate(original.get("delivery_result") or original["result"])
        if previous.operation_id != base or previous.scope != root.scope or previous.state != "failed":
            raise ValueError("Invalid original model result")
        transport = output = 0
        max_transports = self.config.model_call_retries + retries.policy(root).additional_retries
        max_outputs = min(self.config.inference_safety.output_recoveries, self.config.max_model_recoveries)
        while previous.state == "failed":
            if previous.extensions.get("polyinference/incomplete-generation"):
                # Output attempts use a zero-based step ID and restart the
                # transport index under the adapted operation.
                step = "output-retry-" + digest(canonical([root.operation_id, output]))[7:]
                base = digest(step.encode())
                issued = records.get("output-retry/" + base)
                if not issued:
                    return False
                intent = OperationRequest.model_validate(issued[1])
                output += 1
                link = intent.extensions["runtime/output-retry"]
                if (intent.operation_id != base or output > max_outputs or link["attempt"] != output
                        or link["root_operation_id"] != root.operation_id):
                    raise ValueError("Invalid output retry identity")
                transport = 0
            else:
                transport += 1
                issued = records.get(f"model-retry/{base}/{transport}")
                if not issued:
                    return False
                intent = OperationRequest.model_validate(issued[1]["request"])
                link = intent.extensions["runtime/model-retry"]
                if (link["root_operation_id"] != base or link["attempt"] != transport
                        or link["budget_root_operation_id"] != root.operation_id or max_transports <= 0
                        or issued[1]["previous_operation_id"] != previous.operation_id):
                    raise ValueError("Invalid transport retry identity")
                max_transports -= 1
            if (link["previous_operation_id"] != previous.operation_id or retries.root(intent) != root.operation_id
                    or intent.scope != root.scope or intent.deadline != root.deadline or intent.limits != root.limits
                    or intent.grant_ref != root.grant_ref or intent.budget_account_ref != root.budget_account_ref
                    or intent.intent_digest != operation_fingerprint(intent)):
                raise ValueError("Invalid retry authority")
            saved = records.get("effect/" + intent.operation_id)
            if not saved or not saved[1].get("result"):
                return False
            effect = saved[1]
            previous = OperationResult.model_validate(effect.get("delivery_result") or effect["result"])
            if (effect["request"] != intent.model_dump(mode="json") or effect["fingerprint"] != intent.intent_digest
                    or previous.operation_id != intent.operation_id or previous.scope != intent.scope
                    or previous.state != effect["state"]):
                raise ValueError("Invalid retry result")
        return (previous.state == "succeeded" and previous.execution_termination == "confirmed_stopped"
                and bool(previous.output_refs))

    def _forecast(self, future):
        """Sharing an account across models must not bypass a scheduled quota reserve."""
        if isinstance(future, tuple) and self._projection:
            requests, generation, demand = self._projection
            if requests is future and generation == self.observations.generation:
                return demand
        demand = {}
        qualified = {}
        reservable = [n for n in self.nodes.values() if any(w.reserve for w in n.limits.windows)]
        if not reservable:
            return demand
        for other in future:
            if not other.reserve_allowed or not other.start or closed(other, other.start):
                continue
            key = _qualifications(other)
            if key not in qualified:
                routes = {}
                # Exclude routes this objective can never fund. Ignore
                # transient usage here so the cached forecast stays valid.
                empty = Capacity((), other.start)
                for node in reservable:
                    if evaluate(self.config, node, other, empty, ceilings_only=True).candidate.state == "run":
                        routes.setdefault(node.account, set()).add((node.route.verified_total_tokens or 0, node.pool))
                qualified[key] = {name: tuple(options) for name, options in routes.items()}
            for account, options in qualified[key].items():
                if account not in demand:
                    demand[account] = Forecast()
                demand[account].add(other, options)
        if isinstance(future, tuple):
            # Cache only immutable demand and qualification, never a grant,
            # a clock comparison, a reported balance or an available slot.
            self._projection = future, self.observations.generation, demand
        return demand

    def prepare_forecast(self, future):
        """Index immutable calendar facts while the host has no ready work."""
        for forecast in self._forecast(future).values():
            forecast.prepare()

    def plan(self, *, ready=(), future=()):
        return PlanningPass(self, ready, future)

    def choose(self, request: RouteRequest, *, ready=(), future=()) -> Decision:
        return self.plan(ready=ready, future=future).choose(request)

    def _select(self, request, options, pinned, at, recovery):
        viable = [o for o in options if o.candidate.state == "run"]
        selected = select(options, request, at, recovery)
        common = dict(candidates=tuple(o.candidate for o in options), reserve_allowed=request.reserve_allowed,
                      priority=request.priority, start=request.start, target=request.target,
                      cutoff=request.cutoff, expires=request.expires)
        if pinned and self._replay(request):
            return Decision(state="run", reason="deliver recorded result", binding=pinned,
                            role_alias=self.nodes[pinned].alias, **common)
        if closed(request, at):
            return Decision(state="expired", reason="send window closed", **common)
        if selected is None:
            reasons = {o.candidate.reason for o in options
                       if o.candidate.reason not in {"binding pin", "model restriction", "retained process binding"}}
            reason = reasons.pop() if len(reasons) == 1 else "no authorized model or allowance"
            return Decision(state="reject", reason=reason, **common)
        c = selected.candidate
        reason = c.reason
        wake = c.wake_at
        if c.state == "wait":
            wake = min((t for t in (wake, request.cutoff, request.expires) if t), default=None)
        elif c.state == "run":
            if selected.protects_target:
                reason = "preserve a peer’s only timely opening"
            elif any(o.displaced > selected.displaced for o in viable):
                reason = "protect a peer's deadline or remaining allowance"
            elif any(o.contention > selected.contention and o.node.billing == c.billing for o in viable):
                reason = "preserve the only route for ready work"
            elif any(o.node.billing != "metered" and o.candidate.state != "reject"
                     for o in options) and c.billing == "metered":
                reason = "no unmetered route available in time"
            elif c.billing == "metered" and c.estimated_microusd is not None and any(
                    o.candidate.estimated_microusd is None or o.candidate.estimated_microusd > c.estimated_microusd
                    for o in viable):
                reason = "lower estimated spend"
            elif request.priority >= 3 and any(o.candidate.bracket < c.bracket for o in viable):
                reason = "preferred eligible fidelity bracket"
        return Decision(state=c.state, reason=reason, binding=c.binding,
                        role_alias=selected.node.alias, wake_at=wake, **common)

    def claim(self, request: RouteRequest, decision: Decision, *, future=()):
        self._reserve(request, decision, self._forecast(future))

    def _reserve(self, request, decision, forecast):
        if self.runtime is None:
            raise ValueError("Preview cannot claim capacity")
        if decision.state != "run" or decision.binding not in self.nodes:
            raise ValueError("Only an eligible decision can be claimed")
        node = self.nodes[decision.binding]
        at = self.clock()
        replay = self._replay(request)
        if decision.role_alias != node.alias:
            raise ValueError("Role does not match selected endpoint")
        demand = forecast.get(node.account)
        option = evaluate(self.config, node, request, self.ledger.capacity(at), future=demand)
        if not replay and (closed(request, at) or option.candidate.state != "run"):
            raise RouteChanged("Route eligibility changed before dispatch")
        self.ledger.pin(request, node.name)
        if not replay:
            if policy := node.limits.shared_cap:
                hold = uuid4().hex
                if shared_limit(policy, option.attempt, at, hold=hold):
                    raise RouteChanged("Shared account allowance changed before dispatch")
                self._shared_holds[request.process_id] = hold, policy, option.attempt
            self.ledger.pending[request.process_id] = option.attempt.grant(request, node, at)
            self.claims[request.process_id] = request, node, demand

    def settle(self, request: RouteRequest):
        """Discard only the provisional claim. Unknown handoffs retain durable ownership."""
        self.claims.pop(request.process_id, None)
        self.ledger.pending.pop(request.process_id, None)
        if retained := self._shared_holds.pop(request.process_id, None):
            hold, policy, estimate = retained
            shared_limit(policy, estimate, self.clock(), hold=hold, release=True)
        self.ledger.refresh()

    def check_delivery(self, result):
        """Reject the delivery, retaining the actual physical outcome even on replay."""
        self.ledger.refresh()
        entry = self.ledger.attempts.get(result.operation_id)
        if entry and entry.breach:
            self.runtime.records.put_once(self.ledger.PREFIX + "breach/" + result.operation_id, {
                "binding": entry.binding, "actual_tokens": entry.tokens,
                "verified_total_tokens": self.nodes[entry.binding].route.verified_total_tokens,
            })
            raise VerifiedUsageExceeded("Provider exceeded its verified full-attempt token bound")

    def _claim(self, operation):
        claim = self.claims.get(operation.scope.process_id)
        if not claim or self.config.role_bindings[operation.payload.role] != claim[1].name:
            raise EndpointError("No authorized managed model selection")
        request, selected, demand = claim
        return request, self.nodes[selected.name], demand

    def output_limit(self, operation, default):
        request, node, _ = self._claim(operation)
        limit = output_limit(self.config, node, request)
        if default and (not limit or limit > default):
            raise EndpointError("Managed selection would widen output authority")
        return limit

    def reservation(self, operation, default):
        _, node, _ = self._claim(operation)
        return max(default, node.route.verified_total_tokens or 0)

    def authorize(self, operation, endpoint, input_bound, output_tokens):
        """Called by the kernel immediately before the transport, including retries."""
        request, node, future = self._claim(operation)
        at = self.clock()
        if closed(request, at) or at >= operation.deadline:
            raise EndpointError("Managed send window closed")
        if endpoint != node.endpoint or output_tokens != output_limit(self.config, node, request):
            raise EndpointError("Managed endpoint or output policy changed")
        if (request.prepared_inputs and not operation.extensions.get("runtime/output-retry")
                and input_bound != input_size(request, node, output_tokens)):
            raise EndpointError("Prepared input changed before managed provider handoff")
        label = max((ref["classification"] for ref in artifacts(operation.payload)),
                    key=LABELS.index, default=request.classification)
        # A kernel-issued recovery may append output feedback. Check the
        # actual receipt against the selected size, never pick a larger reply.
        if node.route.output_sizes:
            node = replace(node, route=node.route.model_copy(update={"output_sizes": (output_tokens,)}))
        actual = request.model_copy(update={"input_tokens": input_bound, "prepared_inputs": (),
            "classification": max(label, request.classification, key=LABELS.index)})
        if self.handoff_state:
            cancelled, eligible, pending = self.handoff_state(request, at)
            if cancelled:
                raise EndpointError("Cancelled before provider handoff")
            # Reconsider scheduled demand and revoked reserve access without
            # changing the registered role, output size, or budget authority.
            if not eligible and actual.reserve_eligible:
                actual = actual.model_copy(update={"reserve_eligible": False})
            future = self._forecast(pending).get(node.account)
        if output_tokens != output_limit(self.config, node, actual):
            raise EndpointError("Prepared input no longer fits the selected output size")
        capacity = self.ledger.usage(at, exclude=request.process_id)
        retry = bool(operation.extensions.keys() & {"runtime/model-retry", "runtime/output-retry"})
        attempt = self.runtime.records.get("inference-attempt-index/" + operation.operation_id)
        if attempt and not attempt[1]["record_ref"].endswith("/0"):
            retry = True
        option = evaluate(self.config, node, actual, capacity, retry=retry, future=future)
        if option.candidate.state != "run":
            raise EndpointError("Managed admission denied: " + option.candidate.reason)
        # A later promotion or a changed quota must never expand a retained
        # response's output allowance during crash recovery.
        debit = option.attempt.grant(actual, node, at, operation.operation_id)
        if policy := node.limits.shared_cap:
            retained = self._shared_holds.get(request.process_id)
            hold = retained[0] if retained else None
            blocked = shared_limit(policy, option.attempt, at, debit=True, hold=hold)
            if blocked:
                raise EndpointError("Managed admission denied: " + blocked[1])
            self._shared_holds.pop(request.process_id, None)
            # A cross-workspace writer can hold the transaction briefly.
            # Keep the conservative charge if it is now too late to send.
            checked = self.clock()
            if closed(request, checked) or checked >= operation.deadline:
                raise EndpointError("Managed send window closed during shared account debit")
            if int(checked.timestamp()) // policy.seconds != int(at.timestamp()) // policy.seconds:
                raise EndpointError("Shared account period changed before provider handoff")
        self.ledger.debit(debit.model_copy(update={
            "intent_digest": operation.intent_digest, "output_limit": output_tokens,
        }))


class ProjectedCall(NamedTuple):
    """Temporary lane and quota demand. Cannot be committed as an attempt."""

    at: datetime
    account: str
    pool: str
    tokens: int
    process_id: str
    objective_id: str


def _busy_until(schedule, start, finish, slots, resource, key):
    """Last release from a saturated interval overlapping this proposed call."""
    if slots is None or len(schedule) < slots:
        return None
    overlaps = [(a.at, end) for a, end in schedule if a.at < finish and end > start
                and (resource is None or getattr(a, resource) == key)]
    if len(overlaps) < slots:
        return None
    if slots == 1:
        return max(end for _, end in overlaps)
    # At a shared boundary process finishes before new starts.
    events = [(t, change) for left, right in overlaps for t, change in ((left, 1), (right, -1))]
    used, free = 0, None
    for t, change in sorted(events):
        if change < 0 and used == slots:
            free = t
        used += change
    return free


def _wait_rank(request, option, start, finish):
    """Forecast a service opening independently from the next capacity poll."""
    c = option.candidate
    late = max(0, (finish - request.target).total_seconds()) if request.target else 0
    price = c.estimated_microusd if request.target else 0
    return late, c.billing == "metered", price is None, price or 0, start, finish, c.binding


class PlanningPass:
    """Reuse pressure calculations across a synchronous scan. Claims invalidate the snapshot."""

    def __init__(self, router, ready, future):
        self.router = router
        self.ready = {r.process_id: r for r in ready}
        self.future = tuple(future)
        self.capacity = None
        self.estimates = []

    def _current_slots(self):
        """Only a live owner with time remaining can supply a release estimate."""
        self.live = []
        self.live_accounts = Counter()
        self.live_pools = Counter()
        self.account_open = {}
        self.pool_open = {}
        self.worker_open = self.capacity.at
        if not self.router.claims:
            return
        account_ends = {}
        for entry in self.capacity.active():
            claim = self.router.claims.get(entry.process_id)
            if not claim or entry.binding != claim[1].name or entry.objective_id != claim[0].objective_id:
                continue
            node = claim[1]
            seconds = duration_seconds(node.route, entry.tokens, self.capacity.service(node)[0])
            end = entry.at + timedelta(seconds=seconds)
            if entry.at <= self.capacity.at < end and (not claim[0].expires or end <= claim[0].expires):
                self.live.append((entry, end))
                self.live_accounts[entry.account] += 1
                self.live_pools[entry.pool] += 1
                account = self.router.nodes[entry.binding].limits
                limit = account.max_inflight
                if self.capacity.health(entry.account, account)[0] >= account.failures_before_probe:
                    limit = 1
                if limit and self.capacity.accounts[entry.account] >= limit:
                    excess = self.capacity.accounts[entry.account] - limit
                    account_ends.setdefault((entry.account, excess), []).append(end)
                if self.capacity.pools[entry.pool] >= node.endpoint.max_inflight:
                    self.pool_open[entry.pool] = min(self.pool_open.get(entry.pool, end), end)
        for (name, excess), ends in account_ends.items():
            # A trusted observation may have tightened the account while
            # its previous calls were still running.
            if len(ends) > excess:
                self.account_open[name] = sorted(ends)[excess]
        if len(self.live) >= self.router.config.max_workers:
            self.worker_open = min(end for _, end in self.live)

    def _opening(self, account, pool):
        """A live owner's estimated release only affects hypothetical starts."""
        return max(self.worker_open, self.account_open.get(account, self.capacity.at),
                   self.pool_open.get(pool, self.capacity.at))

    def _shared_opening(self, option):
        policy = option.node.limits.shared_cap
        if not policy or self.router.runtime is None:
            return
        if option.candidate.state != "run" and option.recovery_at is None:
            # Missing provider evidence must stay unprojectable.
            return
        # Call counts do not depend on the request. For other policies
        # retain the entire estimate, including evidence and price bounds.
        # Only the planning pass can reuse this read. Claim and handoff
        # must each take the writer lock and recheck the actual charge.
        variable = policy.max_tokens is not None or policy.max_microusd is not None
        key = option.node.account, option.attempt if variable else None
        if key not in self.shared_openings:
            self.shared_openings[key] = shared_limit(policy, option.attempt, self.capacity.at)
        blocked = self.shared_openings[key]
        # A provider reset cannot open a still exhausted shared account.
        if blocked and (blocked[0] == "reject" or not option.recovery_at or blocked[2] > option.recovery_at):
            option.block(*blocked)
            option.recovery_at = blocked[2]

    def _options(self, request):
        if request.process_id not in self.pins:
            self.pins[request.process_id] = self.router.ledger.binding(request)
        pinned = self.pins[request.process_id]
        objective = request.objective_id
        private = self.capacity.objective.get(objective) or any(
            objective in forecast.owners for forecast in self.forecast.values())
        key = pinned, objective if private else None, _requirements(request)
        if key not in self.options:
            choices = []
            for node in self.router.nodes.values():
                # Hard exclusions can share their display evidence within
                # this pass. Variable sizes, prices and durations still
                # require each request's own measurements.
                blocked = exclusion(node, request) if not pinned else None
                reuse = blocked and not node.route.output_sizes and (
                    node.route.verified_total_tokens or not (
                        node.route.tokens_per_second or node.endpoint.estimated_microusd_per_token))
                if reuse:
                    label = node.name, request.output_tokens, blocked
                    if label in self.exclusions:
                        choices.append(self.exclusions[label])
                        continue
                option = evaluate(self.router.config, node, request, self.capacity,
                                  future=self.forecast.get(node.account), availability=self.availability)
                if self.live and option.candidate.reason in {"physical pool busy", "account concurrency"}:
                    option.recovery_at = self.capacity.at
                self._shared_opening(option)
                if reuse:
                    self.exclusions[label] = option
                if pinned and node.name != pinned:
                    option.block("reject", "retained process binding")
                choices.append(option)
            self.options[key] = pinned, choices
        return self.options[key]

    def _pressure(self):
        """Count ready peers dependent on pools or accounts that cannot fit them all."""
        pressure = {name: 0 for name in self.router.nodes}
        blocked = {}
        pools, accounts, tokens = Counter(), Counter(), Counter()
        peers = {}
        for other in self.ready.values():
            if closed(other, self.capacity.at):
                continue
            _, choices = self._options(other)
            # Identical qualifications and private budget state share one
            # projection. Count every process, but compare alternatives once.
            group = peers.setdefault(id(choices), (choices, []))
            group[1].append(other.process_id)
        groups = []
        for choices, ids in peers.values():
            alternatives = [option for option in choices if option.candidate.state == "run"]
            peer = self.ready[ids[0]]
            desired = min((end for end in (peer.target, peer.expires) if end), default=None)
            # A runnable alternative that will miss the target cannot
            # spare the peer's only timely opening after a reset.
            timely = [o for o in alternatives if self.capacity.at +
                      timedelta(seconds=o.candidate.estimated_seconds) <= desired] if desired else alternatives
            alternatives = timely or alternatives
            if not alternatives:
                continue
            # The peer can wait on a busy slot up to the last start that
            # still meets its target. A start cutoff is strictly exclusive.
            # A target already out of reach does not justify an extra charge.
            end = desired if timely else peer.expires
            available = (peer.cutoff - self.capacity.at).total_seconds() - 1e-6 if peer.cutoff else float("inf")
            slack = []
            for o in alternatives:
                delay = (end - self.capacity.at).total_seconds() - o.candidate.estimated_seconds if end else -1
                slack.append(min(available, delay) if delay >= 0 else available)
            groups.append((ids, alternatives, slack))
            first = alternatives[0].node
            if all(o.node.pool == first.pool for o in alternatives):
                pools[first.pool] += len(ids)
            if all(o.node.account == first.account for o in alternatives):
                accounts[first.account] += len(ids)
                tokens[first.account] += len(ids) * min(o.attempt.tokens for o in alternatives)
        # Index deadlines once, then compare each candidate's own duration.
        # A different device still occupies the last worker if there is only one.
        critical = {name: [] for name in self.router.nodes}
        last_worker = len(self.live) + 1 >= self.router.config.max_workers
        for ids, alternatives, slack in groups:
            shared = set()
            thresholds = {}
            for name, node in self.router.nodes.items():
                if all(self._displaces(node, o, pools, accounts, tokens) for o in alternatives):
                    pressure[name] += len(ids)
                    shared.add(name)
                elif not last_worker:
                    continue
                # A depleted allowance cannot be reused when the slot opens.
                latest = max((-1 if self._depletes(node, o, accounts, tokens) else delay)
                             for o, delay in zip(alternatives, slack))
                if latest != float("inf"):
                    thresholds[name] = latest
                    critical[name].extend([latest] * len(ids))
            blocked.update(dict.fromkeys(ids, (shared, thresholds)))
        return pressure, blocked, {name: sorted(times) for name, times in critical.items()}

    def _ranked(self, request, choices):
        """Use the same peer pressure when forecasting a wait as when choosing it."""
        viable = sum(option.candidate.state == "run" for option in choices)
        if not self.ready or not viable:
            return choices, viable
        if viable < 2:
            return choices, viable
        if self.pressure is None:
            self.pressure = self._pressure()
        pressure, blocked, critical = self.pressure
        group = blocked.get(request.process_id)
        key = id(choices), id(group)
        if key not in self.ranked:
            own, thresholds = group or ((), {})

            def rank(option):
                name = option.node.name
                seconds = option.candidate.estimated_seconds
                displaced = bisect_left(critical[name], seconds) - (thresholds.get(name, float("inf")) < seconds)
                return replace(option, contention=pressure[name] - (name in own), displaced=displaced)

            self.ranked[key] = [
                rank(o) if o.candidate.state == "run" else o for o in choices
            ]
        return self.ranked[key], viable

    def _displaces(self, node, other, pools, accounts, tokens):
        c = other.candidate
        if node.pool == other.node.pool and c.active + max(1, pools[node.pool]) >= c.capacity:
            return True
        if node.account != other.node.account:
            return False
        needed = max(1, accounts[node.account])
        if c.account_capacity and c.account_active + needed >= c.account_capacity:
            return True
        return self._depletes(node, other, accounts, tokens)

    def _depletes(self, node, other, accounts, tokens):
        if node.account != other.node.account:
            return False
        c = other.candidate
        needed = max(1, accounts[node.account])
        limits = node.limits
        if not c.quota_known and self.capacity.unknown[node.account] + needed >= limits.unknown_allowance:
            return True
        if self.capacity.health(node.account, limits)[0] >= limits.failures_before_probe:
            return True
        for window, left in zip(limits.windows, c.remaining):
            required = needed + 1
            if window.unit == "tokens":
                required = (node.route.verified_total_tokens or 0) + max(tokens[node.account], other.attempt.tokens)
            if required > left:
                return True
        return False

    def _placement(self, request, options):
        """A safe lower bound can be shared only by equivalent resource demands."""
        if len(options) != 1:
            return None
        option = options[0]
        node = option.node
        # An individual exemption can change how much demand is protected.
        forecast = self.forecast.get(node.account)
        if forecast and request.objective_id in forecast.owners:
            return None
        tokens = option.attempt.tokens if any(w.unit == "tokens" for w in node.limits.windows) else 0
        # Aliases on the same account and physical pool compete for the
        # same openings. Reuse only the placement bound. _fit still keys
        # the duration and hard cutoffs, and never shares a binding choice.
        return (node.account, node.pool, option.recovery_at, tokens, request.reserve_allowed)

    def _preceding(self, request, choices, earlier, placements, count):
        key = self._placement(request, choices)
        fits = placements.get(key, ())
        # This request might be evaluated out of order, including a preview
        # of the front of a queue that already has projected later steps.
        i = bisect_right(fits, count, key=lambda item: item[0])
        if not i:
            return key, 0, None
        _, first, start = fits[i - 1]
        node = choices[0].node
        if node.account not in self.forecast and not node.limits.unknown_allowance:
            # At the last equivalent fit, discard only earlier work which
            # has released every slot and every overlapping quota unit.
            while first < count:
                charge, finish = earlier[first]
                if finish > start or any(reset(w, charge.at) > start for w in node.limits.windows):
                    break
                first += 1
        return key, first, start

    def _fit(self, request, option, count):
        # Soft targets and input lengths may differ while consuming the
        # exact same slot. A hard time bound still changes admissibility.
        placement = self._placement(request, (option,))
        key = placement or id(option), option.candidate.estimated_seconds, count, request.cutoff, request.expires
        if key not in self.recoveries:
            _, first, start = self._preceding(request, (option,), self.schedule, self.placements, count)
            slot = self._project(request, (option,), self.schedule[first:count], start)
            self.recoveries[key] = (slot[0].at if slot else None), first, start or option.recovery_at
        return self.recoveries[key]

    def _tight_openings(self):
        for index, peer in enumerate(self.horizon):
            target = peer.target or peer.expires
            if not target or closed(peer, self.capacity.at):
                continue
            _, choices = self._options(peer)
            if any(o.candidate.state == "run" and self.capacity.at +
                   timedelta(seconds=o.candidate.estimated_seconds) <= target for o in choices):
                continue
            possible = [o for o in choices if o.recovery_at and o.candidate.state == "wait"
                        and o.recovery_at + timedelta(seconds=o.candidate.estimated_seconds) <= target]
            if possible:
                yield index, peer, target, possible

    def _offer(self, request, option, count, current, current_finish):
        """Would waiting cost a later peer a target that immediate service saves?"""
        start = self._fit(request, option, count)[0]
        index = self.lookahead.get(request.process_id)
        if (not start or index is None or current.candidate.state != "run"
                or current.node.billing != "metered" or not request.target):
            return start, False
        finish = start + timedelta(seconds=option.candidate.estimated_seconds)
        if finish > request.target and finish != current_finish:
            return start, False

        def placement(route, at, end):
            return (ProjectedCall(at, route.node.account, route.node.pool, route.attempt.tokens,
                                  request.process_id, request.objective_id), end)

        # Earlier projected calls already participate in _fit. Bound the
        # extra comparison to the same 16-step horizon as the monitor.
        if self.tight is None:
            self.tight = tuple(self._tight_openings())
        for rank, peer, target, possible in self.tight:
            if rank <= index:
                continue

            def timely(call):
                schedule = [*self.schedule[:count], call]
                for route in possible:
                    slot = self._project(peer, (route,), schedule)
                    if slot and slot[1] <= target:
                        return True
                return False

            if (not timely(placement(option, start, finish))
                    and timely(placement(current, self.capacity.at, current_finish))):
                return None, True
        return start, False

    def _schedule_waiters(self):
        """Assign each predictable wait to at most one future slot in service order."""
        self.schedule, self.positions, self.placements = [], {}, {}
        starts = []
        for other in self.ready.values():
            count = len(self.schedule)
            self.positions[other.process_id] = count
            _, choices = self._options(other)
            if not any(o.recovery_at for o in choices):
                continue
            # Project the same cost/deadline decision as the actual request.
            # An unavailable alternative is not spare capacity. Distinct
            # accounts on one device still compete for the same slots.
            choices, viable = self._ranked(other, choices)
            if viable:
                choice = select(choices, other, self.capacity.at,
                                lambda o, best, end: self._offer(other, o, count, best, end))
            else:
                # The earliest poll can be on an account with no credible
                # slot. Forecast actual service on an available alternative.
                predicted = []
                for option in choices:
                    if not option.recovery_at or option.candidate.state != "wait":
                        continue
                    at = self._fit(other, option, count)[0]
                    if at:
                        end = at + timedelta(seconds=option.candidate.estimated_seconds)
                        predicted.append((_wait_rank(other, option, at, end), option))
                choice = min(predicted)[-1] if predicted else None
            if not choice or not choice.recovery_at or choice.candidate.state != "wait":
                continue
            at, first, lower = self._fit(other, choice, count)
            if at is None:
                continue
            charge = ProjectedCall(at, choice.node.account, choice.node.pool, choice.attempt.tokens,
                                   other.process_id, other.objective_id)
            self.schedule.append((charge, at + timedelta(seconds=choice.candidate.estimated_seconds)))
            key = self._placement(other, (choice,))
            if key:
                # A shorter call might fit a gap before an intervening
                # start. An earlier request placed *after* this fit cannot
                # create such a gap and must not force a full rescan.
                next_start = bisect_right(starts, lower)
                bound = lower if next_start < len(starts) and starts[next_start] < at else at
                self.placements.setdefault(key, []).append((len(self.schedule), first, bound))
            insort(starts, at)

    def _recovery(self, request, option, best, end):
        if self.schedule is None:
            self._schedule_waiters()
        count = self.positions.get(request.process_id, len(self.schedule))
        return self._offer(request, option, count, best, end)

    def choose(self, request):
        if self.capacity is None or self.generation != self.router.observations.generation:
            self.forecast = self.router._forecast(self.future)
            self.capacity = self.router.ledger.capacity(self.router.clock())
            self._current_slots()
            self.generation = self.router.observations.generation
            self.pins = {}
            self.options = {}
            self.availability = {}
            self.shared_openings = {}
            self.exclusions = {}
            self.schedule = None
            self.recoveries = {}
            self.decisions = {}
            self.pressure = self.tight = None
            self.horizon = tuple(self.ready.values())[:16]
            self.lookahead = {r.process_id: i for i, r in enumerate(self.horizon)}
            self.ranked = {}
        pinned, choices = self._options(request)
        choices, viable = self._ranked(request, choices)
        key = id(choices)
        # Only unpinned decisions are identity-free. Delivery of existing
        # results is checked separately for every retained process.
        # Waiting for prepaid quota depends on who precedes this request.
        cacheable = not pinned and not (self.ready and viable and any(o.recovery_at for o in choices))
        if cacheable and key in self.decisions:
            return self.decisions[key]
        result = self.router._select(request, choices, pinned, self.capacity.at,
                                     lambda option, best, end: self._recovery(request, option, best, end))
        if cacheable:
            self.decisions[key] = result
        return result

    def contested_seconds(self, binding, forecast, *, worker_full, service_budget=None):
        """Expected Top service when this grant would consume its last eligible lane."""
        _, options = self._options(forecast.model_copy(update={"start": None}))
        viable = [o for o in options if o.candidate.state == "run"]
        if not viable:
            return None
        # Do not require a metered fallback to free an otherwise usable slot.
        viable = [o for o in viable if o.node.billing != "metered"] or viable
        if service_budget is not None:
            # A lane that is too slow must not suddenly appear useful as
            # the release draws near. If all are late, still let imminent
            # Top work use the first opportunity under the default policy.
            viable = [o for o in viable if o.candidate.estimated_seconds <= service_budget] or viable
        chosen = self.router.nodes[binding]
        for option in viable:
            other, c = option.node, option.candidate
            same_pool = chosen.pool == other.pool and c.active + 1 >= c.capacity
            same_account = (chosen.account == other.account and c.account_capacity is not None
                            and c.account_active + 1 >= c.account_capacity)
            if not worker_full and not same_pool and not same_account:
                return None
        return min(o.candidate.estimated_seconds for o in viable)

    def estimate_quota(self, request, decision):
        """Project one step in service order, without claiming a grant or changing a choice."""
        # Keep a bounded lookahead on very deep queues. Rebuild from the
        # actual order after every wake, control change or provider result.
        if len(self.estimates) >= 16:
            return None
        _, options = self._options(request)
        if decision.state != "wait":
            return None
        choices = [o for o in options if o.candidate.quota_known]
        # With no runnable route the decision names the next check only.
        # Otherwise a deliberate wait has a selected service alternative.
        if any(c.state == "run" for c in decision.candidates):
            choices = [o for o in choices if o.node.name == decision.binding]
        slot = self._project(request, choices, self.estimates)
        if slot:
            self.estimates.append(slot)
            return slot[0].at, slot[1]

    def _project(self, request, options, schedule, not_before=None):
        """Place a hypothetical debit after the preceding account and lane users."""
        # Soft targets guide selection after projection. Only a hard
        # cutoff or expiry can suppress a late estimate.
        predicted = []
        for option in options:
            c, node = option.candidate, option.node
            if not option.recovery_at or c.state != "wait":
                continue
            # Unresolved holds and overrun drivers occupy their slots
            # throughout the forecast. Live calls have already been debited
            # by Capacity, so include them only in the concurrency sweep.
            seats = c.capacity - c.active + self.live_pools[node.pool]
            limit = c.account_capacity
            if self.capacity.health(node.account, node.limits)[0] >= node.limits.failures_before_probe:
                limit = 1  # A recovery probe must be the only active call on its account.
            if limit:
                limit += self.live_accounts[node.account] - c.account_active
            if seats <= 0 or limit is not None and limit <= 0:
                continue
            lanes = [*self.live, *schedule] if self.live else schedule
            earlier = [a for a, _ in schedule if a.account == node.account]
            forecast = self.forecast.get(node.account)
            elsewhere = [a for a, _ in schedule if a.account != node.account and
                         a.objective_id in forecast.owners] if forecast else ()
            # A device or account can still be busy after a reset. Recheck
            # every quota window again at the next projected opening.
            wake = max(option.recovery_at, not_before) if not_before else option.recovery_at
            while wake:
                start = projected_recovery(option, request, self.capacity, forecast, earlier, wake=wake,
                                           openings=self._opening if self.live else None, elsewhere=elsewhere)
                if not start or closed(request, start):
                    break
                finish = start + timedelta(seconds=c.estimated_seconds)
                if request.expires and finish > request.expires:
                    break
                pool = _busy_until(lanes, start, finish, seats, "pool", node.pool)
                account = _busy_until(lanes, start, finish, limit, "account", node.account)
                worker = _busy_until(lanes, start, finish, self.router.config.max_workers, None, None)
                if not pool and not account and not worker:
                    predicted.append((start, finish, c.binding, option))
                    break
                wake = max(pool or start, account or start, worker or start)
        if predicted:
            start, finish, _, option = predicted[0] if len(predicted) == 1 else min(
                predicted, key=lambda item: _wait_rank(request, item[3], item[0], item[1]))
            # Options are cached by requirements, not by ticket identity.
            return ProjectedCall(start, option.node.account, option.node.pool, option.attempt.tokens,
                                 request.process_id, request.objective_id), finish
        return None

    def claim(self, request, decision):
        self.capacity = None
        try:
            self.router.claim(request, decision, future=self.future)
        except RouteChanged:
            return False
        self.ready.pop(request.process_id, None)
        # The provisional claim now accounts for this ticket on the winning
        # route. Retire its forecast on all accounts for the rest of this pass.
        if self.future and any(r.process_id == request.process_id for r in self.future):
            self.future = tuple(r for r in self.future if r.process_id != request.process_id)
        return True
