"""Offline placement and per-attempt accounting through the real V1/OS boundary."""

import json
import sys
from datetime import datetime, timedelta, timezone
from statistics import median
from time import process_time_ns

import pytest

from polyinference.general_agents.os_v1 import V1AgentIO
from polyinference.primitives import now
from polyinference.runtime.codex import CodexAppServer
from polyinference.runtime.inference import EndpointError, HTTPInference, ProviderError
from polyinference.runtime.kernel import KernelRuntime
from polyinference.scheduler import routing
from polyinference.scheduler.batch import open_managed_batch, preview_managed_batch
from polyinference.scheduler.dispatch import Dispatcher, Objective
from polyinference.scheduler.routing import (
    Observation,
    Router,
    RouteRequest,
    RoutingConfig,
    load_config,
    prepare_config,
)
from polyinference.scheduler.routing.contracts import Window
from polyinference.scheduler.routing.ledger import Attempt
from polyinference.scheduler.routing.selection import Forecast
from polyinference.system_settings import RuntimeConfig

T = datetime(2026, 12, 25, tzinfo=timezone.utc)


def endpoint(model, location="cloud", **fields):
    return dict(model=model, base_url=f"https://{model}.invalid", inference_location=location, **fields)


def config(path, *, account=None, **fields):
    settings = dict(
        repository=str(path), state_directory=str(path / "journal"), prepare_repository=False,
        local=endpoint("tiny", "local"), cloud=endpoint("monthly"),
        role_bindings={"general": "cloud", "local": "local", "cloud": "cloud"},
        accounts={"paid": account or {}, "lab": {}, "vendor": {}},
        routes={
            "cloud": dict(account="paid", billing="subscription", bracket=3, estimated_seconds=4),
            "workstation": dict(endpoint=endpoint("wide", "local"), account="lab", pool="device-b",
                                bracket=2, estimated_seconds=3),
            "burst": dict(endpoint=endpoint("fast", estimated_microusd_per_token=2),
                          account="vendor", pool="gpu-c", output_tokens=100),
        },
    )
    return RoutingConfig.model_validate({**settings, **fields})


def req(**fields):
    return RouteRequest(**dict({"process_id": "p", "objective_id": "o", "role": "general",
                                "phase": "answer"}, **fields))


@pytest.mark.parametrize("name", ["auto", "Auto"])
def test_automatic_selector_cannot_shadow_a_named_binding(tmp_path, name):
    with pytest.raises(ValueError, match="reserved for automatic model selection"):
        config(tmp_path, routes={name: dict(endpoint=endpoint("pinned", "local"), account="lab", pool="n1")})


def test_preview_with_no_io_keeps_pins_and_classification(tmp_path):
    cfg = config(tmp_path)
    router = Router(cfg, clock=lambda: T)
    assert not cfg.state_path.exists()
    assert router.choose(req()).binding == "local"
    assert router.choose(req(priority=3)).binding == "cloud"
    assert router.choose(req(priority=4, models=["wide", "tiny"])).binding == "workstation"
    assert router.choose(req(priority=4, models=["tiny"])).binding == "local"
    assert router.choose(req(bracket=2)).binding == "workstation"
    assert router.choose(req(binding="burst", models=["tiny"])).state == "reject"
    assert router.choose(req(models=["fast"], allow_metered=False)).state == "reject"
    assert router.choose(req(classification="restricted")).state == "reject"
    assert router.choose(req(models=["wide"], locations=["cloud"])).state == "reject"
    assert router.choose(req(output_format="image")).state == "reject"
    assert router.choose(req(modalities=["video"])).state == "reject"
    assert router.choose(req(tools=["shell"])).state == "reject"
    assert router.choose(req(session="pinned")).state == "reject"
    assert router.choose(req(max_calls=0)).state == "reject"
    assert router.choose(req(max_tokens=1000)).state == "reject"
    assert router.choose(req(binding="burst", input_tokens=50, max_microusd=299)).state == "reject"
    assert router.choose(req(binding="burst", input_tokens=50, max_microusd=300)).state == "run"
    assert router.choose(req(cutoff=T)).state == "expired"
    assert router.choose(req(start=T + timedelta(minutes=5))).state == "wait"
    assert not cfg.state_path.exists()
    assert ".invalid" not in router.choose(req()).model_dump_json()


def test_duration_history_respects_budget_pins_and_robustly_estimates_a_soft_target(tmp_path):
    router = Router(config(tmp_path), clock=lambda: T)
    short = req(models=["monthly", "fast"], target=T + timedelta(seconds=10))
    assert router.choose(short).binding == "cloud"

    def past(name, seconds, age, **kwargs):
        entry = Attempt(operation_id=name, process_id=name, objective_id="past", background=False,
                        binding="cloud", pool="cloud", account="paid", tokens=40, verified=False, cost=0, rate=0,
                        at=T - timedelta(seconds=age + seconds), finished=T - timedelta(seconds=age),
                        success=kwargs.pop("success", True), **kwargs)
        router.ledger.attempts[name] = entry

    past("a", 24, 12)
    past("b", 21, 13)
    past("yesterday", 2, 86500)
    past("clock", 2, -10)
    past("bad", 1, 2, success=False)
    past("not-sent", 2, 5, unsubmitted=True)
    assert router.choose(short).binding == "cloud"  # Sparse history keeps the configured estimate.
    past("outlier", 620, 100)
    decision = router.choose(short)
    route = next(c for c in decision.candidates if c.binding == "cloud")
    assert route.recent_median_seconds == route.estimated_seconds == 24 and route.duration_samples == 3
    assert decision.binding == "burst"
    assert router.choose(short.model_copy(update={"target": T + timedelta(seconds=25)})).binding == "cloud"
    for constraint in ({"allow_metered": False}, {"max_microusd": 0}, {"binding": "cloud"}):
        assert router.choose(short.model_copy(update=constraint)).binding == "cloud"
    for i in range(16):
        past(f"recent-{i}", 3, 1)
    route = next(c for c in router.choose(short).candidates if c.binding == "cloud")
    assert route.duration_samples == 15 and route.recent_median_seconds == 3 and route.estimated_seconds == 4


def test_overlap_wait_until_all_resets_and_deadline_beats_cost(tmp_path):
    windows = [dict(seconds=period, limit=1, used=1, observed_at=T) for period in (18_000, 86_400, 604_800)]
    cfg = config(tmp_path, account=dict(windows=windows, cooldown_until=T + timedelta(hours=4)))
    request = req(models=["monthly", "fast"], target=T + timedelta(days=8))
    decision = Router(cfg, clock=lambda: T).choose(request)
    assert decision.state == "wait"
    assert decision.wake_at == T + timedelta(days=7)
    short = request.model_copy(update={"target": T + timedelta(hours=10)})
    assert Router(cfg, clock=lambda: T).choose(short).binding == "burst"
    assert Router(cfg, clock=lambda: decision.wake_at).choose(request).binding == "cloud"
    exact = short.model_copy(update={"models": ("monthly",), "expires": T + timedelta(hours=1)})
    wait = Router(cfg, clock=lambda: T).choose(exact)
    assert wait.state == "wait" and wait.wake_at == exact.expires


@pytest.mark.parametrize("fixed", [True, False])
def test_reserved_quota_wakes_for_review_but_cannot_promise_an_early_reset(tmp_path, fixed):
    window = dict(seconds=60, limit=1, reserve=1, anchor=T if fixed else None)
    cfg = config(tmp_path, account=dict(windows=[window]))
    router = Router(cfg, clock=lambda: T)
    due = req(binding="cloud", objective_id="scheduled", process_id="scheduled",
              priority=3, scheduled=True, start=T + timedelta(seconds=10))
    ordinary = req(bindings=["cloud", "burst"], target=T + timedelta(seconds=15))
    decision = router.choose(ordinary, future=[due])
    assert (decision.state, decision.binding) == ("run", "burst")
    # A later target can wait for the reserved call's own quota to reset.
    reset = T + timedelta(seconds=60) if fixed else due.start + timedelta(seconds=60)
    later = ordinary.model_copy(update={"target": reset + timedelta(seconds=4)})
    wait = router.choose(later, future=[due])
    assert (wait.state, wait.binding, wait.wake_at) == ("wait", "cloud", due.start)
    assert router.choose(ordinary.model_copy(update={"allow_metered": False}), future=[due]).state == "wait"


@pytest.mark.parametrize("priority", [3, 4])
@pytest.mark.parametrize("metered", [True, False])
def test_prepared_reservation_counts_once_at_projected_reset(tmp_path, priority, metered):
    window = dict(seconds=60, limit=2, reserve=1, used=2, observed_at=T - timedelta(seconds=50))
    cfg = config(tmp_path, cloud=endpoint("monthly", max_inflight=2), account=dict(windows=[window]))
    router = Router(cfg, clock=lambda: T)
    due = req(process_id="first", objective_id="scheduled", binding="cloud", scheduled=True,
              priority=priority, start=T - timedelta(seconds=1))
    review = due.model_copy(update={"start": T + timedelta(milliseconds=250)})
    later = req(bindings=("cloud", "burst"), allow_metered=metered, target=T + timedelta(seconds=20))
    plan = router.plan(ready=(due, later), future=(review,))
    expected = T + timedelta(seconds=10), T + timedelta(seconds=14)
    assert plan.estimate_quota(due, plan.choose(due)) == expected
    decision = plan.choose(later)
    assert (decision.state, decision.binding) == ("wait", "cloud")
    assert plan.estimate_quota(later, decision) == expected
    # A distinct sibling still needs the reserve, even though both belong to
    # one objective and together exceed the configured protection cap.
    sibling = review.model_copy(update={"process_id": "second"})
    plan = router.plan(ready=(due, later), future=(review, sibling))
    assert plan.estimate_quota(due, plan.choose(due)) == expected
    decision = plan.choose(later)
    if metered:
        assert (decision.state, decision.binding) == ("run", "burst")
    else:
        assert plan.estimate_quota(later, decision)[0] == T + timedelta(seconds=70)


@pytest.mark.parametrize("same_account", [True, False])
async def test_claim_replaces_forecast_across_accounts_in_same_pass(tmp_path, same_account):
    window = dict(seconds=60, limit=2 if same_account else 1, reserve=1)
    cfg = config(tmp_path, cloud=endpoint("monthly", max_inflight=2), account=dict(windows=[window]))
    rt = KernelRuntime(prepare_config(cfg))
    try:
        await rt.open()
        router = Router(rt, clock=lambda: T)
        due = req(process_id="first", objective_id="scheduled", priority=4, scheduled=True,
                  start=T, bindings=("cloud",) if same_account else ("cloud", "workstation"),
                  target=T + timedelta(seconds=3))
        review = due.model_copy(update={"start": T + timedelta(milliseconds=250)})
        later = req(bindings=("cloud", "burst"), target=T + timedelta(seconds=20))
        plan = router.plan(ready=(due, later), future=(review,))
        decision = plan.choose(due)
        assert decision.binding == ("cloud" if same_account else "workstation")
        assert plan.claim(due, decision)
        second = plan.choose(later)
        assert (second.state, second.binding) == ("run", "cloud")
        assert plan.claim(later, second)
    finally:
        await rt.close()


def test_earlier_waiter_with_two_bindings_still_needs_one_shared_account_call(tmp_path):
    window = dict(seconds=60, limit=1, used=1, observed_at=T - timedelta(seconds=50))
    cfg = config(tmp_path, account=dict(windows=[window]), routes={
        "cloud": dict(account="paid", billing="subscription"),
        "alt": dict(account="paid", pool="other", billing="subscription", endpoint=endpoint("alternate")),
        "burst": dict(endpoint=endpoint("fast", estimated_microusd_per_token=2),
                      account="vendor", pool="gpu-c", output_tokens=100),
    })
    router = Router(cfg, clock=lambda: T)
    first = req(process_id="first", objective_id="scheduled", priority=4, scheduled=True,
                bindings=("cloud", "alt"), start=T)
    later = req(bindings=("cloud", "burst"), target=T + timedelta(seconds=20))
    assert router.choose(later, ready=(first, later)).binding == "burst"
    assert router.choose(later, ready=(later, first)).binding == "cloud"


@pytest.mark.parametrize("count", [2, 24])
def test_constrained_waiters_use_successive_resets_before_metered_choice(tmp_path, count):
    window = dict(seconds=60, limit=1, used=1, observed_at=T - timedelta(seconds=50))
    router = Router(config(tmp_path, account=dict(windows=[window])), clock=lambda: T)
    earlier = [req(process_id=f"p{i}", objective_id=f"o{i}", binding="cloud") for i in range(count)]
    finish = T + timedelta(seconds=14 + count * 60)
    later = req(bindings=("cloud", "burst"), target=finish - timedelta(seconds=60))
    plan = router.plan(ready=(*earlier, later))
    assert plan.choose(later).binding == "burst"
    assert plan.choose(later.model_copy(update={"target": finish})).binding == "cloud"
    for i, request in enumerate(earlier):
        estimate = plan.estimate_quota(request, plan.choose(request))
        if i < 16:
            assert estimate[0] == T + timedelta(seconds=10 + i * 60)
        else:
            assert estimate is None


def test_consumed_unknown_allowance_cannot_fund_a_future_recovery(tmp_path):
    cfg = config(tmp_path, account=dict(cooldown_until=T + timedelta(seconds=20),
                                       known_until=T + timedelta(seconds=19), unknown_allowance=1))
    router = Router(cfg, clock=lambda: T)
    request = req(bindings=["cloud", "burst"], target=T + timedelta(seconds=24))
    assert router.choose(request).state == "wait"
    router.ledger.attempts["prior"] = Attempt(
        operation_id="prior", process_id="prior", objective_id="prior", background=False,
        binding="cloud", pool="cloud", account="paid", tokens=1, verified=False, cost=0, rate=0,
        at=T - timedelta(seconds=2), finished=T - timedelta(seconds=1), success=True, unknown=True)
    decision = router.choose(request)
    assert (decision.state, decision.binding) == ("run", "burst")


def test_ready_demand_and_future_quota_do_not_hold_devices(tmp_path):
    cfg = config(tmp_path, account=dict(windows=[dict(anchor=T, seconds=60, limit=1, reserve=1)]))
    router = Router(cfg, clock=lambda: T)
    only = req(process_id="other", objective_id="other", models=["monthly"])
    assert router.choose(req(priority=3), ready=[only]).binding != "cloud"
    assert router.choose(req(priority=3), future=[only]).binding == "cloud"
    due = only.model_copy(update={"priority": 3, "start": T + timedelta(seconds=20), "scheduled": True})
    assert router.choose(req(priority=3), future=[due]).binding != "cloud"
    assert router.choose(req(priority=3, scheduled=True), future=[due]).binding == "cloud"
    assert router.choose(req(priority=3), future=[due.model_copy(update={"priority": 1})]).binding == "cloud"
    assert router.choose(req(priority=3), future=[due.model_copy(update={"start": T + timedelta(seconds=60)})]).binding == "cloud"
    assert router.choose(req()).binding == "cloud"  # expiring subscription before equal-cost device


def test_cached_forecast_tracks_rolling_resets_and_excludes_all_own_steps():
    forecast = Forecast()
    for i, (seconds, owner, bound) in enumerate([(30, "B", 30), (40, "C", 40), (10, "A", 15), (20, "A", 25)]):
        forecast.items.append((req(objective_id=owner, process_id=f"p{i}", scheduled=True, priority=3,
                                   start=T + timedelta(seconds=seconds)), bound))
    forecast.prepare()
    for seconds in (0, 9, 10, 19, 20, 25, 30, 39, 40, 31, 0):
        at = T + timedelta(seconds=seconds)
        for width in (10, 20, 30, 60, 20):
            for unit in ("requests", "tokens"):
                window = Window(seconds=width, limit=500, unit=unit)
                for owner in ("A", "B", "C", "external"):
                    included = [(r.start, b) for r, b in forecast.items
                                if r.objective_id != owner and at < r.start < at + timedelta(seconds=width)]
                    total = sum(b for _, b in included) if unit == "tokens" else len(included)
                    assert forecast.protection(window, at, owner) == (total, min((s for s, _ in included), default=None))
                    projected = {("A", "p2"), ("C", "p1")}
                    remaining = [(r.start, b) for r, b in forecast.items
                                 if r.objective_id != owner and (r.objective_id, r.process_id) not in projected
                                 and at < r.start < at + timedelta(seconds=width)]
                    total = sum(b for _, b in remaining) if unit == "tokens" else len(remaining)
                    assert forecast.protection(window, at, owner, projected=projected) == (
                        total, min((s for s, _ in remaining), default=None))
    assert len(forecast._cache) <= 2


async def test_forecast_invalidates_on_controls_phase_release_and_observation(tmp_path):
    config_ = prepare_config(config(tmp_path, account=dict(windows=[dict(seconds=60, limit=1, reserve=1)])))
    rt = KernelRuntime(config_)
    await rt.open()
    try:
        clock = T
        router = Router(rt, clock=lambda: clock)
        dispatcher = Dispatcher(rt, router=router, clock=lambda: clock)
        first = T + timedelta(seconds=10)
        second = T + timedelta(seconds=30)
        args = dict(agent="a", sequence=1, release_at=first, cutoff=T + timedelta(minutes=5),
                    bindings={"general": "cloud"}, future_role=("general", "answer"),
                    phases={"answer": {"not_before": second}})
        dispatcher.register("job", priority="low", **args)
        assert not dispatcher.forecast(clock)
        dispatcher.update("job", priority="high")
        demand = dispatcher.forecast(clock)
        assert len(demand) == 1 and dispatcher.forecast(clock) is demand and demand[0].start == second
        request = req(binding="cloud")
        plan = router.plan(future=demand)
        assert plan.choose(request).wake_at == second
        before = router._forecast(demand)
        assert router._forecast(demand) is before
        router.observe("paid", observe(clock, used=[0]), expected_revision=0)
        assert router._forecast(demand) is not before
        assert plan.choose(request).wake_at == second
        dispatcher.update("job", paused=True)
        assert router.choose(request, future=dispatcher.forecast(clock)).state == "run"
        dispatcher.update("job", paused=False)
        clock = first
        assert router.choose(request, future=dispatcher.forecast(clock)).wake_at == second
        clock = second
        assert not dispatcher.future(clock)
        # The calendar entry has been released. Allow its graph to present
        # the first step before returning unused protection to older work.
        assert router.choose(request, future=dispatcher.forecast(clock)).state == "wait"
        clock += timedelta(seconds=2)
        assert not dispatcher.forecast(clock)
        clock = T
        assert dispatcher.forecast(clock)
        dispatcher.update("job", cancelled=True)
        assert not dispatcher.forecast(clock)
        dispatcher.remove("job")
        dispatcher.register("new", priority="top", **args)
        assert dispatcher.forecast(clock)
        dispatcher.remove("new")
        assert not dispatcher.forecast(clock)
        # A future step outside its send window can never claim quota.
        dispatcher.register("closed", priority="high", **args, stop_sending_at=second)
        assert router.choose(request, future=dispatcher.forecast(clock)).state == "run"
    finally:
        await rt.close()


@pytest.mark.parametrize("priority", ["high", "top"])
@pytest.mark.parametrize("delay", [0.001, 6])
async def test_older_mid_cannot_take_reserved_call_during_release_and_first_claim(tmp_path, priority, delay):
    # Launch a new graph while an older account waiter is already at the gate.
    # Use independent physical slots so the quota is the sole contested limit.
    cfg = config(tmp_path, account=dict(windows=[dict(seconds=180, limit=1, reserve=1)]),
                 cloud=endpoint("monthly", max_inflight=2))
    rt = KernelRuntime(prepare_config(cfg))
    await rt.open()
    try:
        clock = T
        gate = Dispatcher(rt, clock=lambda: clock)
        release = T + timedelta(minutes=1)
        stop = release + timedelta(minutes=5)
        due = gate.register("reminder", agent="a", sequence=2, release_at=release,
                            cutoff=stop, priority=priority, future_role=("general", "answer"))
        ordinary = req(binding="cloud")
        def decide():
            return gate.router.choose(ordinary, future=gate.forecast(clock))

        assert decide().wake_at == release
        assert gate.forecast(release, preview=True)
        assert due.preparation_until is None
        clock = release + timedelta(seconds=delay)
        assert decide().state == "wait"
        assert decide().wake_at > clock
        gate.update(due.id, paused=True)
        assert decide().state == "run"
        gate.update(due.id, paused=False)
        assert decide().state == "wait"
        # A graph that never presents a real ticket gets a single bounded
        # preparation period even if the first actual poll was late.
        for _ in range(3):
            clock += timedelta(milliseconds=270)
            assert decide().state == "wait"
        clock += timedelta(milliseconds=190)
        assert decide().state == "run"
        # The actual first step must replace the coarse forecast, then end
        # protection even if a different account ultimately serves it.
        call = due.request("first", "general", "answer")
        async with gate.admit(due.id, "first", "answer", request=call) as ticket:
            assert ticket.decision.state == "run"
            assert not gate.forecast(clock)
        assert decide().state == "run"
    finally:
        await rt.close()


def test_native_rejects_unsupported_limits_and_uses_pinned_effort(tmp_path):
    cfg = config(tmp_path, cloud=endpoint("monthly", protocol="codex_app_server", reasoning_effort="high",
                                          command=[sys.executable]))
    router = Router(cfg)
    assert router.choose(req(effort="high")).binding == "cloud"
    assert router.choose(req(effort="low")).state == "reject"
    assert router.choose(req(models=["monthly"], output_tokens=20)).state == "reject"
    assert router.choose(req(models=["monthly"], max_tokens=10_000)).state == "reject"


def test_scheduled_quota_applies_to_all_models_on_one_account(tmp_path):
    cfg = config(tmp_path, routes={
        "cloud": dict(account="paid", billing="subscription"),
        "alt": dict(account="paid", pool="other", billing="subscription", endpoint=endpoint("alternate")),
    }, account=dict(windows=[dict(seconds=60, limit=1, reserve=1)]))
    due = req(process_id="scheduled", objective_id="scheduled", priority=3, scheduled=True,
              start=T + timedelta(seconds=40), models=["monthly"])
    blocked = Router(cfg, clock=lambda: T).choose(req(binding="alt"), future=[due])
    assert blocked.state == "wait" and blocked.wake_at == due.start


def test_observations_overlap_known_usage_only_and_unknown_allowance_is_shared(tmp_path):
    cfg = config(tmp_path, account=dict(windows=[dict(seconds=60, limit=5, used=2, observed_at=T)],
                                       known_until=T + timedelta(seconds=10), unknown_allowance=1))
    at = T
    router = Router(cfg, clock=lambda: at)
    settled = Attempt(operation_id="charged", process_id="charged", objective_id="other", background=False,
                      binding="cloud", pool="cloud", account="paid", tokens=40, verified=False, cost=0, rate=0,
                      at=T - timedelta(seconds=10), finished=T - timedelta(seconds=9), success=True)
    lost = settled.model_copy(update={"operation_id": "lost", "finished": None, "success": False})
    router.ledger.attempts.update(charged=settled, lost=lost)
    decision = router.choose(req(binding="cloud"))
    candidate = next(c for c in decision.candidates if c.binding == "cloud")
    assert candidate.remaining == (2,)  # two observed (including one local charge) plus one unsettled
    at = T + timedelta(seconds=10)
    assert router.choose(req(binding="cloud")).state == "run"
    router.ledger.attempts["extra"] = settled.model_copy(update={
        "operation_id": "extra", "unknown": True, "at": at, "finished": at})
    at += timedelta(days=1)
    assert router.choose(req(binding="cloud")).reason == "unknown account availability"
    assert router.choose(req(binding="local")).state == "run"


def test_unspecified_identity_or_unobserved_quota_is_not_extra_allowance(tmp_path):
    assert Router(config(tmp_path, account=dict(verified=False, unknown_allowance=1))).choose(
        req(binding="cloud")).state == "reject"
    assert Router(config(tmp_path, account=dict(available=False))).choose(req(binding="cloud")).state == "wait"
    assert Router(config(tmp_path, account=dict(available=False, unknown_allowance=1))).choose(
        req(binding="cloud")).state == "run"
    with pytest.raises(ValueError, match="physical pool"):
        config(tmp_path, routes={"alias": dict(endpoint=endpoint("tiny", "local"), account="lab", pool="other")})
    with pytest.raises(ValueError, match="verification reference"):
        config(tmp_path, routes={"local": dict(verified_total_tokens=900)})


def test_direct_loader_aliases_and_pins(tmp_path):
    cfg = load_config("examples/general-agents.v1.json")
    assert RuntimeConfig.model_validate(cfg.model_dump()).model_dump() == cfg.model_dump()
    assert prepare_config(cfg).model_dump() == cfg.model_dump()
    original = config(tmp_path, local=endpoint("tiny", "local", input_token_count_path="/count_tokens",
                                              retry_model={"model": "unapproved"}))
    managed = prepare_config(original)
    assert managed.role_bindings["route-workstation"] == "workstation"
    assert managed.token_limits("route-workstation") == managed.local_token_limits
    assert managed.local.retry_model is None and managed.local.input_token_count_path is None
    assert original.local.retry_model.model == "unapproved"
    assert prepare_config(managed).model_dump() == managed.model_dump()


def test_declared_sizing_and_native_effort_are_selected_within_profile(tmp_path):
    basic = endpoint("monthly", protocol="codex_app_server", reasoning_effort="low")
    deep = endpoint("monthly", protocol="codex_app_server", reasoning_effort="high")
    cfg = config(tmp_path, cloud=basic, routes={
        "cloud": dict(account="paid", billing="subscription", bracket=2),
        "deeper": dict(account="paid", pool="deep", endpoint=deep, billing="subscription", bracket=2),
        "local": dict(output_sizes=[64, 256, 512], output_tokens=512),
    })
    router = Router(cfg)
    assert router.choose(req(priority=1, bracket=2)).binding == "cloud"
    assert router.choose(req(priority=3, bracket=2)).binding == "deeper"
    assert router.choose(req(priority=4, bracket=2, effort="low")).binding == "cloud"
    assert router.choose(req(models=["monthly"], effort="medium")).state == "reject"
    assert router.choose(req(priority=4, bracket=3)).state == "reject"
    for priority, expected in enumerate((64, 256, 512, 512), start=1):
        decision = router.choose(req(binding="local", priority=priority))
        assert next(c for c in decision.candidates if c.binding == "local").output_tokens == expected
    limited = router.choose(req(binding="local", priority=4, output_tokens=128))
    assert next(c for c in limited.candidates if c.binding == "local").output_tokens == 64
    assert router.choose(req(binding="local", output_tokens=30)).state == "reject"


def test_auto_feedback_never_authorizes_protected_quota(tmp_path):
    cfg = config(tmp_path, account=dict(windows=[dict(seconds=60, limit=1, reserve=1)]))
    router = Router(cfg, clock=lambda: T)
    future = req(priority=3, scheduled=True, start=T + timedelta(seconds=20), binding="cloud",
                 objective_id="protected", process_id="protected")
    job = Objective(id="auto", agent="a", sequence=1, priority="auto", cutoff=T + timedelta(hours=1),
                    top_order=1, created=T, release_at=T, bindings={"general": "cloud"}, feedback=1)
    auto = job.request("first", "general", "answer")
    assert auto.priority == 3 and not auto.reserve_allowed
    assert router.choose(auto, future=[future]).state == "wait"
    job.priority = "high"
    assert router.choose(job.request("first", "general", "answer"), future=[future]).state == "run"


def test_unverified_or_impossible_full_attempt_budget_rejected(tmp_path):
    cfg = config(tmp_path, routes={"cloud": dict(
        account="paid", billing="subscription", output_tokens=700, verified_total_tokens=900,
        verification_ref="fixture/v1")})
    router = Router(cfg)
    assert router.choose(req(binding="cloud", input_tokens=201, max_tokens=900)).state == "reject"
    assert router.choose(req(binding="cloud", input_tokens=200, max_tokens=900)).state == "run"
    assert router.choose(req(binding="local", max_tokens=1_000_000)).state == "reject"
    priced = config(tmp_path, cloud=endpoint("priced", estimated_microusd_per_token=1), routes={})
    unknown = Router(priced).choose(req(binding="cloud", max_microusd=0))
    assert unknown.state == "reject"
    assert next(c for c in unknown.candidates if c.binding == "cloud").estimated_microusd is None


def fake_provider(monkeypatch, *, failure=None, usage=400):
    calls = []

    async def generate(self, messages, max_output, *, prepared, **kwargs):
        calls.append((self.endpoint.base_url, prepared["payload"]["model"], max_output))
        if failure and len(calls) == 1:
            raise failure
        return {"text": "ready", "model": self.endpoint.model, "usage": {"total_tokens": usage}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    return calls


async def invoke(router, io, step, **fields):
    request = req(process_id=f"{io.process_prefix}-general-{step}", **fields)
    decision = router.choose(request)
    assert decision.state == "run", decision
    router.claim(request, decision)
    io.role_aliases = {"general": decision.role_alias}
    try:
        return await io.model("general", "answer", "one short fact", step)
    finally:
        router.settle(request)


async def test_named_nodes_use_actual_payload_and_replay_without_debit(tmp_path, monkeypatch):
    calls = fake_provider(monkeypatch)
    cfg = prepare_config(config(tmp_path))
    for _ in range(2):
        rt = KernelRuntime(cfg)
        try:
            await rt.open()
            router = Router(rt)
            io = V1AgentIO(rt, "simple", "one short fact", {})
            for name in ("wide", "fast"):
                assert await invoke(router, io, name, models=[name], output_tokens=80, max_calls=2) == "ready"
            assert router.choose(req(max_calls=2)).state == "reject"
            assert router.choose(req(objective_id="independent", max_calls=2)).state == "run"
            assert len(rt.records.scan("scheduler/routing/attempt/")) == 2
        finally:
            await rt.close()
    assert calls == [("https://wide.invalid", "wide", 80), ("https://fast.invalid", "fast", 80)]


@pytest.mark.parametrize("change", ["arrival", "demotion", "withdrawal"])
async def test_retry_rechecks_scheduled_protection_at_the_physical_handoff(tmp_path, monkeypatch, change):
    cfg = prepare_config(config(tmp_path, model_call_retries=1, model_retry_delay_ms=0,
                                account=dict(windows=[dict(seconds=60, limit=2, reserve=1)])))
    rt = KernelRuntime(cfg)
    calls = []

    def add_protected():
        gate.register("protected", agent="desk", sequence=2, cutoff=now() + timedelta(minutes=2),
                      priority="high", release_at=now() + timedelta(seconds=25),
                      bindings={"general": "cloud"}, future_role=("general", "answer"))

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            if change == "arrival":
                add_protected()
            elif change == "demotion":
                gate.update("o", priority="low")
            else:
                gate.update("protected", cancelled=True)
            raise ProviderError("outage", category="service_unavailable")
        return {"text": "ready", "model": client.endpoint.model, "usage": {"total_tokens": 3}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    try:
        await rt.open()
        gate = Dispatcher(rt)
        io = V1AgentIO(rt, "simple", "one short fact", {})
        high = change == "demotion"
        gate.register("o", agent="desk", sequence=1, cutoff=now() + timedelta(minutes=2),
                      priority="high" if high else "low", release_at=now() if high else None)
        if change != "arrival":
            add_protected()
        request = req(process_id=f"{io.process_prefix}-general-first", binding="cloud",
                      priority=3 if high else 1, scheduled=high)
        future = gate.forecast(now())
        router = gate.router
        decision = router.choose(request, future=future)
        router.claim(request, decision, future=future)
        io.role_aliases = {"general": decision.role_alias}
        try:
            call = io.model("general", "answer", "one short fact", "first")
            if change == "withdrawal":
                assert await call == "ready"
                assert calls == ["monthly", "monthly"]
            else:
                with pytest.raises(RuntimeError, match="Managed admission denied: (account window|scheduled quota reserve)"):
                    await call
                assert calls == ["monthly"]
        finally:
            router.settle(request)
        assert len(router.ledger.snapshot()) == len(calls)
    finally:
        await rt.close()


async def test_cancel_during_model_failure_stops_new_billable_retry(tmp_path, monkeypatch):
    cfg = config(tmp_path, model_call_retries=1, model_retry_delay_ms=0)
    calls = []
    rows = [dict(id="one", design="simple", task="queue check", documents={}, binding="burst")]

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            assert batch.control("one", "cancel")["disposition"] == "applied"
            raise ProviderError("outage", category="service_unavailable")
        return {"text": '{"final":"Too late"}', "model": client.endpoint.model, "usage": {"total_tokens": 3}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    async with open_managed_batch(cfg, rows) as batch:
        result, = await batch.wait()
        assert result["status"] == "cancelled"
        assert calls == ["fast"]
        assert batch.status()["objectives"][0]["inference"]["attempts"] == 1


@pytest.mark.parametrize("allowance,expected", [(1, 1), (2, 2)])
async def test_physical_retry_must_fit_original_objective(tmp_path, monkeypatch, allowance, expected):
    calls = fake_provider(monkeypatch, failure=ProviderError("outage", category="service_unavailable"))
    cfg = prepare_config(config(tmp_path, model_call_retries=1, model_retry_delay_ms=0))
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        router = Router(rt)
        io = V1AgentIO(rt, "simple", "one short fact", {})
        call = invoke(router, io, "first", models=["wide"], max_calls=allowance)
        if allowance == 1:
            with pytest.raises(RuntimeError, match="call limit"):
                await call
        else:
            assert await call == "ready"
        assert len(calls) == len(router.ledger.snapshot()) == expected
        assert router.choose(req(max_calls=allowance)).state == "reject"
    finally:
        await rt.close()


@pytest.mark.parametrize("used,status", [(400, "run"), (900, "reject"), (1_001, "reject")])
async def test_verified_token_bound_and_shared_background_budget(tmp_path, monkeypatch, used, status):
    calls = fake_provider(monkeypatch, usage=used)
    cfg = prepare_config(config(tmp_path, routes={
        "cloud": dict(account="paid", billing="subscription", verified_total_tokens=900,
                      verification_ref="fixture-v1", output_tokens=200),
    }, account=dict(windows=[dict(unit="tokens", seconds=60, limit=2_000)]),
        background_budget=dict(max_calls=1)))
    for restart in (False, True):
        rt = KernelRuntime(cfg)
        try:
            await rt.open()
            router = Router(rt)
            if not restart:
                io = V1AgentIO(rt, "simple", "one short fact", {})
                call = invoke(router, io, "first", binding="cloud", max_tokens=1_400, background=True)
                if used > 900:
                    with pytest.raises(EndpointError, match="verified full-attempt"):
                        await call
                    assert len(rt.records.scan("scheduler/routing/breach/")) == 1
                else:
                    assert await call == "ready"
            current, = router.ledger.snapshot()
            assert current.tokens == used
            assert current.breach == (used > 900)
            assert router.choose(req(binding="cloud", max_tokens=1_400)).state == status
            assert router.choose(req(binding="cloud", objective_id="other", background=True)).state == "reject"
            assert router.choose(req(binding="local", objective_id="other")).state == "run"
            assert len(calls) == 1
        finally:
            await rt.close()


async def test_cooldown_and_controlled_probe_survive_restart(tmp_path, monkeypatch):
    calls = fake_provider(monkeypatch, failure=ProviderError(
        "rate limited", category="rate_limit", retry_after_ms=60_000))
    cfg = prepare_config(config(tmp_path, account=dict(failures_before_probe=1, probe_delay_seconds=30),
                                model_call_retries=0))
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        router = Router(rt)
        io = V1AgentIO(rt, "simple", "one short fact", {})
        with pytest.raises(RuntimeError, match="rate limited"):
            await invoke(router, io, "first", binding="cloud")
        finished = router.ledger.snapshot()[0].finished
    finally:
        await rt.close()
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        at = finished + timedelta(seconds=50)
        router = Router(rt, clock=lambda: at)
        retry = req(binding="cloud")
        assert router.choose(retry).wake_at == finished + timedelta(seconds=60)
        assert router.choose(req(binding="workstation")).state == "run"
        at = finished + timedelta(seconds=60)
        decision = router.choose(retry)
        assert decision.state == "run"
        router.claim(retry, decision)
        assert router.choose(req(process_id="other", binding="cloud")).state == "wait"
        router.settle(retry)
        assert len(calls) == 1
    finally:
        await rt.close()


async def test_unresolved_handoff_retains_shared_pool_after_reset_and_restart(tmp_path):
    cfg = prepare_config(config(tmp_path, cloud=endpoint("monthly", max_inflight=1), routes={
        "cloud": dict(account="paid", pool="one", billing="subscription"),
        "alt": dict(account="paid", pool="one", billing="subscription", endpoint=endpoint("alternate", max_inflight=1)),
    }, account=dict(windows=[dict(seconds=60, limit=1)])))
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        router = Router(rt, clock=lambda: T)
        request = req(binding="cloud")
        router.claim(request, router.choose(request))
        router.ledger.debit(Attempt(
            process_id="p", operation_id="lost-at-handoff", objective_id="o", binding="cloud",
            background=False, account="paid", pool="one", at=T, tokens=100, verified=False, rate=0, cost=0,
        ))
        router.settle(request)
        assert router.choose(req(process_id="new", binding="alt")).state == "wait"
    finally:
        await rt.close()
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        router = Router(rt, clock=lambda: T + timedelta(seconds=61))
        other = router.choose(req(process_id="new", binding="alt"))
        assert other.state == "wait" and other.reason == "physical pool busy"
        assert router.choose(req(process_id="new", binding="local")).state == "run"
    finally:
        await rt.close()


async def test_send_rechecks_deadline_and_label_after_claim(tmp_path, monkeypatch):
    calls = fake_provider(monkeypatch)
    cfg = prepare_config(config(tmp_path, routes={"cloud": dict(maximum_classification="public")}))
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        at = datetime.now(timezone.utc)
        router = Router(rt, clock=lambda: at)
        io = V1AgentIO(rt, "simple", "one short fact", {})
        with pytest.raises(RuntimeError, match="input classification"):
            await invoke(router, io, "first", binding="cloud", classification="public")
        request = req(process_id="ga-simple-general-second", binding="local", cutoff=at + timedelta(seconds=1))
        decision = router.choose(request)
        router.claim(request, decision)
        at = request.cutoff
        io.role_aliases = {"general": decision.role_alias}
        with pytest.raises(RuntimeError, match="send window closed"):
            await io.model("general", "answer", "one short fact", "second")
        router.settle(request)
        assert not calls and not router.ledger.snapshot()
    finally:
        await rt.close()


async def test_managed_named_role_and_native_effort_reach_adapters(tmp_path, monkeypatch):
    calls = []

    async def native(client, messages, snapshot, schema, **kwargs):
        calls.append((client.endpoint.model, client.endpoint.reasoning_effort, kwargs["require_subscription"]))
        return {"text": json.dumps({"text": json.dumps({"final": "native answer"})}),
                "model": client.endpoint.model, "usage": {"total_tokens": 15}}

    async def raw(client, messages, max_output, **kwargs):
        calls.append((client.endpoint.model, max_output))
        return {"text": json.dumps({"final": "local answer"}), "model": client.endpoint.model,
                "usage": {"total_tokens": 10}}

    monkeypatch.setattr(HTTPInference, "generate", raw)
    monkeypatch.setattr(CodexAppServer, "generate_job", native)
    cfg = config(tmp_path, cloud=endpoint("monthly", protocol="codex_app_server", reasoning_effort="high",
                                          command=[sys.executable]))
    rows = [
        dict(id="one", design="simple", task="one", documents={},
             preferences=dict(effort="high", model_selection=dict(mode="exact", model="monthly"))),
        dict(id="two", design="simple", task="two", documents={},
             preferences=dict(output_tokens=128, model_selection=dict(mode="set", models=["wide"]))),
    ]
    assert all(plan["status"] == "eligible" for plan in preview_managed_batch(cfg, rows))
    assert not calls and not cfg.state_path.exists()
    async with open_managed_batch(cfg, rows) as batch:
        result = await batch.wait()
    assert [row.get("answer") for row in result] == ["native answer", "local answer"], result
    assert sorted(calls) == [("monthly", "high", True), ("wide", 128)]


@pytest.mark.parametrize("ceiling", ["spend", "tokens", "context"])
async def test_auto_avoids_a_route_that_cannot_fit_the_os_reservation(tmp_path, monkeypatch, ceiling):
    sent = []

    async def generate(client, *_args, **_kwargs):
        sent.append(client.endpoint.model)
        return {"text": '{"final":"done"}', "model": client.endpoint.model, "usage": {"total_tokens": 3}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    options = {}
    local = dict(output_tokens=100, estimated_seconds=30)
    cloud = dict(output_tokens=1024, estimated_seconds=1, billing="subscription")
    remote = endpoint("remote")
    if ceiling == "spend":
        options.update(run_spend_budget_microusd=150)
        cloud.update(billing="metered")
        remote.update(estimated_microusd_per_token=2)
    elif ceiling == "tokens":
        options.update(run_token_budget=3000, control_token_reserve=1000)
        cloud.update(verified_total_tokens=2400, verification_ref="fixture")
    else:
        local.update(estimated_seconds=0.5, verified_total_tokens=1_000_000, verification_ref="fixture")
    cfg = config(tmp_path, cloud=remote, model_call_retries=0, routes=dict(local=local, cloud=cloud), **options)
    row = dict(id="job", design="simple", task="summarize", documents={},
               preferences={"target_at": (now() + timedelta(seconds=10)).isoformat()})
    async with open_managed_batch(cfg, [row]) as batch:
        result, = await batch.wait()
        assert result.get("answer") == "done", result
    assert sent == (["remote"] if ceiling == "context" else ["tiny"])


async def test_missing_client_isolated_in_managed_execution_preserves_holds(tmp_path, monkeypatch):
    # No real credentials or provider access. An unavailable adapter cannot manufacture free capacity.
    missing = "POLYINFERENCE_NOT_CONFIGURED_FIXTURE"
    monkeypatch.delenv(missing, raising=False)
    calls = fake_provider(monkeypatch)
    cfg = prepare_config(config(tmp_path, local=endpoint("tiny", "local", api_key_env=missing)))
    rt = KernelRuntime(cfg)
    try:
        with pytest.raises(EndpointError, match="Missing credential"):
            await rt.open()
    finally:
        await rt.close()
    rt = KernelRuntime(cfg)
    try:
        rt.records.put_once("reservation/local/test", {"state": "held", "operation_id": "lost", "tokens": 42})
        await rt.open(allow_unavailable=True)
        router = Router(rt)
        assert router.choose(req(binding="local")).state == "reject"
        assert router.choose(req()).binding == "workstation"
        io = V1AgentIO(rt, "simple", "one short fact", {})
        assert await invoke(router, io, "first") == "ready"
        assert rt.admission["local"].active == 1
        assert len(calls) == 1 and calls[0][1] == "wide"
    finally:
        await rt.close()


async def test_claim_invalidates_current_planning_pass(tmp_path):
    cfg = prepare_config(config(tmp_path, account=dict(max_inflight=1)))
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        router = Router(rt)
        first, second = req(binding="cloud"), req(process_id="second", objective_id="o2", binding="cloud")
        plan = router.plan(ready=[first, second])
        assert plan.choose(second).state == "run"
        plan.claim(first, plan.choose(first))
        assert plan.choose(second).state == "wait"
        router.settle(first)
        assert router.choose(second).state == "run"
    finally:
        await rt.close()


async def test_registered_unsent_binding_and_authority_survive_restart(tmp_path, monkeypatch):
    calls = fake_provider(monkeypatch)
    cfg = prepare_config(config(tmp_path))
    rt = KernelRuntime(cfg)
    request = req(process_id="ga-simple-general-first", max_calls=1)
    try:
        await rt.open()
        router = Router(rt)
        decision = router.choose(request)
        assert decision.binding == "local"
        rt.records.compare_and_publish({}, {}, router.authority(request))
        router.claim(request, decision)
        io = V1AgentIO(rt, "simple", "one short fact", {}, role_aliases={"general": decision.role_alias})
        io._ensure_process("general", "first")
        assert not rt.records.get("scheduler/routing/pin/" + request.process_id)
        assert not calls and not rt.records.scan("effect/")
    finally:
        await rt.close()
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        router = Router(rt)
        promoted = request.model_copy(update={"priority": 4})
        assert router.choose(promoted.model_copy(update={"process_id": "fresh"})).binding == "cloud"
        retained = router.choose(promoted)
        assert retained.binding == "local"
        with pytest.raises(ValueError, match="retained routing authority"):
            router.claim(promoted.model_copy(update={"max_calls": 2}), retained)
        with pytest.raises(ValueError, match="retained routing authority"):
            router.claim(promoted.model_copy(update={"models": ("tiny",)}), retained)
        with pytest.raises(ValueError, match="Saved agent input changed"):
            V1AgentIO(rt, "simple", "different fact", {})
        io = V1AgentIO(rt, "simple", "one short fact", {})
        assert await invoke(router, io, "first", priority=4, max_calls=1) == "ready"
        assert [call[1] for call in calls] == ["tiny"]
        assert rt.records.get("scheduler/routing/pin/" + request.process_id)[1]["binding"] == "local"
    finally:
        await rt.close()


def test_backlog_cpu_and_projection_work(tmp_path, monkeypatch):
    """Measure CPU separately. Bound redundant work, independent of test machine speed."""
    windows = [dict(seconds=n, anchor=T - timedelta(hours=1), limit=2_000, reserve=20)
               for n in (18_000, 86_400, 604_800)]
    cfg = config(tmp_path, account=dict(windows=windows))
    router = Router(cfg, clock=lambda: T)
    for i in range(1_000):
        entry = Attempt(operation_id=str(i), process_id=str(i), objective_id="past", background=False,
                        binding="cloud", pool="cloud", account="paid", tokens=40, verified=False, cost=0, rate=0,
                        at=T - timedelta(seconds=10+i), finished=T - timedelta(seconds=9+i), success=True)
        router.ledger.attempts[entry.operation_id] = entry
    ready = [req(process_id=f"p{i}", objective_id=f"r{i}", models=("monthly",) if i % 2 else ())
             for i in range(256)]
    future = [req(process_id=f"s{i}", objective_id=f"future{i}", models=("monthly",), priority=3,
                  scheduled=True, start=T + timedelta(seconds=i+1)) for i in range(1_000)]
    projections, elapsed = [], []
    allowance = routing.ledger.allowance

    def count(*args):
        projections.append(1)
        return allowance(*args)

    monkeypatch.setattr(routing.ledger, "allowance", count)
    for _ in range(5):
        started = process_time_ns()
        plan = router.plan(ready=ready, future=future)
        results = [plan.choose(r).binding for r in ready]
        elapsed.append((process_time_ns() - started) / 1e6)
        assert results == ["local", "cloud"] * 128
    assert len(projections) == len(windows) * len(elapsed)
    print(f"256 ready, 1000 historical, 1000 future, median {median(elapsed):.2f} ms CPU, "
          f"maximum {max(elapsed):.2f} ms")


def observe(at, **fields):
    return Observation(**dict({"observed_at": at, "known_until": at + timedelta(hours=1),
                               "evidence_ref": "fixture/report", "used": [0, 0]}, **fields))


async def test_observation_changes_which_forecast_can_draw_tokens(tmp_path):
    cfg = config(tmp_path, routes={
        "cloud": dict(account="paid", billing="subscription", verified_total_tokens=100,
                      verification_ref="small"),
        "other": dict(account="paid", pool="two", endpoint=endpoint("alternate"), billing="subscription",
                      verified_total_tokens=200, verification_ref="large"),
    }, account=dict(windows=[dict(seconds=60, limit=200, unit="tokens", reserve=200)]))
    rt = KernelRuntime(prepare_config(cfg))
    try:
        await rt.open()
        clock = T
        router = Router(rt, clock=lambda: clock)
        protected = req(binding="other", process_id="future", objective_id="future", priority=3,
                        scheduled=True, start=T + timedelta(seconds=20))
        plan = router.plan(future=(protected,))
        ordinary = req(binding="cloud")
        assert plan.choose(ordinary).state == "wait"
        router.observe("paid", observe(clock, limits=[100], used=[0]), expected_revision=0)
        decision = plan.choose(ordinary)
        assert decision.state == "run"
        clock += timedelta(seconds=1)
        router.observe("paid", observe(clock, limits=[200], used=[0]), expected_revision=1)
        assert not plan.claim(ordinary, decision)
        assert plan.choose(ordinary).state == "wait"
    finally:
        await rt.close()


async def test_observation_cas_stale_and_alias_recovery_across_reopens(tmp_path):
    cfg = prepare_config(config(tmp_path, routes={
        "cloud": dict(account="paid", pool="one", billing="subscription"),
        "other": dict(account="paid", pool="two", endpoint=endpoint("alternate"), billing="subscription"),
    }, account=dict(max_inflight=2, windows=[dict(seconds=60, limit=5), dict(seconds=600, limit=30)])))
    with pytest.raises(ValueError, match="runtime coordinator"):
        Router(cfg).observe("paid", observe(T), expected_revision=0)
    clock = T
    for restart in range(3):
        rt = KernelRuntime(cfg)
        try:
            await rt.open()
            router = Router(rt, clock=lambda: clock)
            state = router.account_state("paid")
            assert state["revision"] == restart
            if restart == 0:
                plan = router.plan()
                request = req(binding="other")
                original = plan.choose(request)
                assert original.state == "run"
                # One in-flight call is not evidence of externally observed use.
                router.ledger.debit(Attempt(
                    operation_id="lost", process_id="lost", objective_id="lost", binding="cloud",
                    account="paid", pool="one", cost=0, rate=0, at=T, tokens=12,
                    background=False, verified=False))
                update = observe(T, used=(1, 2), limits=(2, 30), max_inflight=1)
                assert router.observe("paid", update, expected_revision=0) == 1
                assert not plan.claim(request, original)
                assert plan.choose(request).state == "wait"
                with pytest.raises(ValueError, match="Stale account revision"):
                    router.observe("paid", update, expected_revision=0)
            elif restart == 1:
                assert state["max_inflight"] == 1 and state["windows"][0]["limit"] == 2
                assert router.choose(req(binding="other")).state == "wait"
                for report in (
                    observe(T), observe(clock + timedelta(seconds=1)), observe(clock, used=(1,)),
                    observe(clock, limits=(6, 30)), observe(clock, max_inflight=3),
                ):
                    with pytest.raises(ValueError):
                        router.observe("paid", report, expected_revision=1)
                assert router.observe("paid", observe(clock, used=(0, 0)), expected_revision=1) == 2
            else:
                assert state["windows"][0]["used"] == 0
                assert router.choose(req(binding="other")).reason == "account concurrency"
                assert len(router.ledger.snapshot()) == 1
                assert router.observe("paid", observe(clock, max_inflight=2), expected_revision=2) == 3
                assert router.choose(req(binding="other")).state == "run"
                clock += timedelta(hours=1)
                assert router.choose(req(binding="other")).reason == "unknown account availability"
            clock += timedelta(seconds=1)
        finally:
            await rt.close()


async def test_latest_observation_rechecked_between_admission_and_send(tmp_path, monkeypatch):
    calls = fake_provider(monkeypatch)
    cfg = prepare_config(config(tmp_path, account=dict(windows=[dict(seconds=60, limit=1)])))
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        at = datetime.now(timezone.utc)
        router = Router(rt, clock=lambda: at)
        io = V1AgentIO(rt, "simple", "one short fact", {})
        request = req(process_id="ga-simple-general-first", binding="cloud")
        decision = router.choose(request)
        router.claim(request, decision)
        router.observe("paid", observe(at, used=(1,)), expected_revision=0)
        io.role_aliases = {"general": decision.role_alias}
        with pytest.raises(RuntimeError, match="account window"):
            await io.model("general", "answer", "one short fact", "first")
        router.settle(request)
        assert not calls and not router.ledger.snapshot()
        at += timedelta(seconds=1)
        router.observe("paid", observe(at, used=(0,)), expected_revision=1)
        assert await invoke(router, io, "second", binding="cloud") == "ready"
        assert len(calls) == 1
        assert router.ledger.snapshot()[0].observation_revision == 2
    finally:
        await rt.close()
