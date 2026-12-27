"""Contested grants, budget settlement, provider recovery and placement regressions."""

from datetime import timedelta

import pytest
from test_routing import T, config, endpoint, fake_provider, invoke, observe, req

from polyinference.general_agents.os_v1 import V1AgentIO
from polyinference.runtime.inference import ProviderError
from polyinference.runtime.kernel import KernelRuntime
from polyinference.scheduler.routing import Router, Window, prepare_config
from polyinference.scheduler.routing.ledger import Attempt, Capacity, allowance, reset


def after(seconds):
    return T + timedelta(seconds=seconds)


def outcome(operation, started, finished=None, *, fault=None, delay=0):
    return Attempt(
        operation_id=operation, process_id=operation, objective_id=operation, background=False,
        binding="cloud", pool="cloud", account="paid", at=after(started), tokens=200,
        verified=True, cost=0, rate=0, finished=after(finished) if finished is not None else None,
        success=finished is not None and not fault, fault=fault, retry_ms=delay,
    )


@pytest.mark.parametrize("unit", ["requests", "tokens"])
@pytest.mark.parametrize("schedule", [
    {"seconds": 60}, {"seconds": 60, "anchor": T}, {"calendar": "month", "anchor": T},
])
def test_projected_allowance_matches_recount_at_resets_with_observations(schedule, unit):
    window = Window(**schedule, unit=unit, used=200 if unit == "tokens" else 2,
                    limit=640 if unit == "tokens" else 4, observed_at=after(-20))
    history = [outcome(str(i), start, start+1).model_copy(update={
        "tokens": units, "reported_tokens": i % 2 == 0, "unsubmitted": i == 5,
    }) for i, (start, units) in enumerate([(-95, 10), (-72, 80), (-50, 170), (-50, 0), (-9, 123), (-1, 70)])]
    history.append(outcome("live", -2))
    capacity = Capacity(history, T)
    for index in range(7):
        earlier = [outcome("p" + str(j), j * 17) for j in range(index)]
        for seconds in [0, 1, 9, 10, 40, 50, 51, 58, 60, 77, 110, 125, 1000000]:
            at = after(seconds)
            added = [a for a in earlier if a.at <= at]
            for protected in (0, 1, window.limit // 2, window.limit):
                for amount in (1, window.limit // 2, window.limit):
                    _, expected, _ = allowance(window, history + added, at, amount, protected)
                    assert capacity.projected_fit("paid", window, at, amount, protected, added) == expected


@pytest.mark.parametrize("bottleneck", ["account", "pool"])
def test_quota_reset_projections_also_respect_multi_slot_limits(tmp_path, bottleneck):
    account = dict(windows=[dict(seconds=60, limit=10, used=10, observed_at=after(-50))])
    if bottleneck == "account":
        account["max_inflight"] = 2
    cfg = config(tmp_path, max_workers=8, account=account,
                 cloud=endpoint("monthly", max_inflight=2 if bottleneck == "pool" else 8))
    router = Router(cfg, clock=lambda: T)
    pinned = [req(process_id=f"p{i}", objective_id=f"a{i}", binding="cloud") for i in range(5)]
    urgent = req(bindings=("cloud", "burst"), target=after(20))
    plan = router.plan(ready=(*pinned, urgent))
    starts = [plan.estimate_quota(item, plan.choose(item))[0] for item in pinned]
    assert starts == [after(t) for t in (10, 10, 14, 14, 18)]
    assert plan.choose(urgent).binding == "burst"
    assert plan.choose(urgent.model_copy(update={"target": after(22)})).binding == "cloud"


@pytest.mark.parametrize("bottleneck", ["account", "pool"])
@pytest.mark.parametrize("reset_seconds", [0, 2, 10])
async def test_wait_for_live_prepaid_slot_within_target_without_releasing_it(tmp_path, bottleneck, reset_seconds):
    account = dict(max_inflight=1) if bottleneck == "account" else {}
    if reset_seconds:
        account["windows"] = [dict(seconds=reset_seconds, limit=1)]
    cfg = config(tmp_path, account=account, cloud=endpoint("monthly", max_inflight=1 if bottleneck == "pool" else 2))
    runtime = KernelRuntime(prepare_config(cfg))
    try:
        await runtime.open()
        router = Router(runtime, clock=lambda: T)
        owner = req(process_id="live", objective_id="one", binding="cloud")
        router.claim(owner, router.choose(owner))
        finish = max(4, reset_seconds) + 4
        later = req(bindings=("cloud", "burst"), target=after(finish))
        projected = router.choose(later)
        assert (projected.state, projected.binding) == ("wait", "cloud")
        assert router.choose(later.model_copy(update={"target": after(finish - 1)})).binding == "burst"
        assert router.choose(later.model_copy(update={"cutoff": after(finish - 4)})).binding == "burst"
        assert router.ledger.pending.keys() == {"live"}
        # Across handoff the provisional claim is replaced. The completion
        # time is credible only while its real driver still owns the call.
        router.ledger.debit(outcome("live", 0).model_copy(update={"objective_id": "one"}))
        assert router.choose(later).binding == "cloud"
        router.clock = lambda: after(4)
        generous = later.model_copy(update={"target": after(60)})
        assert router.choose(generous).binding == "burst"
        router.clock = lambda: T
        router.settle(owner)
        assert router.choose(generous).binding == "burst"
        assert router.choose(generous.model_copy(update={"allow_metered": False})).state == "wait"
        assert router.ledger.attempts.unsettled == {"live"}
    finally:
        await runtime.close()


def test_flexible_waiters_do_not_all_budget_the_same_prepaid_renewal(tmp_path):
    window = dict(seconds=60, limit=1, used=1, observed_at=after(-50))
    router = Router(config(tmp_path, account={"windows": [window]}), clock=lambda: T)
    ready = [req(process_id=f"p{i}", objective_id=f"a{i}", bindings=("cloud", "burst"), target=after(t))
             for i, t in enumerate((14, 15, 75, 76))]
    plan = router.plan(ready=ready)
    expected = ["cloud", "burst", "cloud", "burst"]
    assert [plan.choose(item).binding for item in reversed(ready)] == expected[::-1]
    assert [plan.choose(item).binding for item in ready] == expected
    assert not router.ledger.pending and not router.ledger.attempts


@pytest.mark.parametrize("other", [{"available": False}, {"cooldown_until": after(25)}, {"cooldown_until": after(1)}])
def test_only_a_timely_alternative_can_remove_prepaid_demand(tmp_path, other):
    window = dict(seconds=60, limit=1, used=1, observed_at=after(-50))
    cfg = config(tmp_path, accounts={"paid": {"windows": [window]}, "lab": other, "vendor": {}})
    router = Router(cfg, clock=lambda: T)
    first = req(process_id="first", objective_id="first", bindings=("cloud", "workstation", "burst"),
                priority=4, target=after(14))
    second = req(bindings=("cloud", "burst"), target=after(15), priority=4)
    plan = router.plan(ready=(first, second))
    timely = other.get("cooldown_until") == after(1)
    assert plan.choose(first).binding == ("workstation" if timely else "cloud")
    assert plan.choose(second).binding == ("cloud" if timely else "burst")


@pytest.mark.parametrize("windows", [(), (dict(seconds=1, limit=4),)])
def test_projected_stale_allowance_is_finite_even_after_a_slot_clears(tmp_path, windows):
    cfg = config(tmp_path, cloud=endpoint("monthly", max_inflight=2), account={
        "cooldown_until": after(10), "known_until": after(5), "unknown_allowance": 1, "windows": windows,
    })
    router = Router(cfg, clock=lambda: T)
    ready = [req(process_id=f"p{i}", objective_id=f"o{i}", bindings=("cloud", "burst"),
                 target=after(50), priority=4) for i in range(3)]
    plan = router.plan(ready=ready)
    assert [plan.choose(item).binding for item in ready] == ["cloud", "burst", "burst"]
    assert plan.estimate_quota(ready[0], plan.choose(ready[0])) == (after(10), after(14))
    assert plan.estimate_quota(ready[1], plan.choose(ready[1])) is None


@pytest.mark.parametrize("owners", [0, 1])
def test_earlier_alternative_has_a_check_time_but_no_slot(tmp_path, owners):
    cfg = config(tmp_path, accounts={"paid": {"max_inflight": 1, "cooldown_until": after(6)},
                                     "lab": {"max_inflight": 1, "cooldown_until": after(5)}, "vendor": {}})
    router = Router(cfg, clock=lambda: T)
    if owners:
        router.ledger.attempts["lost"] = outcome("lost", -5).model_copy(update={
            "account": "lab", "pool": "device-b", "binding": "workstation"})
    first = req(process_id="first", objective_id="first", bindings=("cloud", "workstation"), target=after(10))
    second = req(bindings=("cloud", "burst"), target=after(11))
    plan = router.plan(ready=(first, second))
    check = plan.choose(first)
    assert check.wake_at == after(5)
    expected = (after(6), after(10)) if owners else (after(5), after(8))
    assert plan.estimate_quota(first, check) == expected
    assert plan.choose(second).binding == ("burst" if owners else "cloud")


@pytest.mark.parametrize("workers", [1, 2])
def test_projected_provider_seats_share_the_host_worker_limit(tmp_path, workers):
    cfg = config(tmp_path, max_workers=workers, cloud=endpoint("monthly", max_inflight=2),
                 account={"cooldown_until": after(10)})
    router = Router(cfg, clock=lambda: T)
    first = req(process_id="first", objective_id="first", binding="cloud", target=after(14))
    second = req(bindings=("cloud", "burst"), target=after(15))
    plan = router.plan(ready=(first, second))
    assert plan.choose(second).binding == ("burst" if workers == 1 else "cloud")
    if workers == 1:
        second = second.model_copy(update={"allow_metered": False})
    assert plan.estimate_quota(first, plan.choose(first)) == (after(10), after(14))
    assert plan.estimate_quota(second, plan.choose(second))[0] == after(14 if workers == 1 else 10)


def test_retained_call_blocks_exclusive_recovery_probe_at_projected_wake(tmp_path):
    cfg = config(tmp_path, cloud=endpoint("monthly", max_inflight=2),
                 account={"failures_before_probe": 1, "probe_delay_seconds": 12})
    router = Router(cfg, clock=lambda: T)
    router.ledger.attempts.update(failed=outcome("failed", -3, -2, fault="service_unavailable"),
                                  ongoing=outcome("ongoing", -5))
    urgent = req(bindings=("cloud", "burst"), target=after(15), priority=4)
    assert router.choose(urgent).binding == "burst"
    router.ledger.attempts["ongoing"] = outcome("ongoing", -5, -1)
    assert router.choose(urgent).binding == "cloud"


def test_shared_device_is_still_one_slot_when_subscription_accounts_differ(tmp_path):
    accounts = {key: {"cooldown_until": after(10)} for key in ("paid", "second")}
    cfg = config(tmp_path, cloud=endpoint("monthly", max_inflight=1), accounts={**accounts, "second-paid": {}}, routes={
        "cloud": dict(account="paid", pool="one", billing="subscription", estimated_seconds=4),
        "alias": dict(account="second", pool="one", endpoint=endpoint("other", max_inflight=1),
                      billing="subscription", estimated_seconds=4),
        "burst": dict(account="second-paid", pool="other", endpoint=endpoint("meter"), estimated_seconds=8),
    })
    router = Router(cfg, clock=lambda: T)
    pinned = req(process_id="first", objective_id="first", binding="cloud")
    urgent = req(bindings=("alias", "burst"), target=after(15), priority=4)
    plan = router.plan(ready=(pinned, urgent))
    assert plan.choose(urgent).binding == "burst"
    assert plan.choose(urgent.model_copy(update={"target": after(18)})).binding == "alias"


@pytest.mark.parametrize("limit", [1, 2, 4])
def test_individual_targets_and_prompt_sizes_still_contend_for_each_reset(tmp_path, limit):
    window = dict(seconds=60, limit=limit, used=limit, observed_at=after(-50))
    cfg = config(tmp_path, cloud=endpoint("monthly", max_inflight=4), account=dict(windows=[window]))
    router = Router(cfg, clock=lambda: T)
    # The first free quota arrives at +10. Distinct input and finish
    # preferences do not create additional units of a request allowance.
    pinned = [req(process_id=f"p{i}", objective_id=f"a{i}", binding="cloud", input_tokens=128 + i,
                  target=after(100 + i), expires=after(8000 + i)) for i in range(80)]
    due = after(14 + len(pinned) // limit * 60)
    flexible = [req(process_id=f"f{i}", objective_id=f"b{i}", bindings=("cloud", "burst"),
                    target=due + timedelta(microseconds=i - 1), input_tokens=256 + i) for i in range(3)]
    plan = router.plan(ready=(*pinned, *flexible))
    # The middle request takes the first free unit. At limit one there is
    # no further unit available to its sibling before the same deadline.
    assert [plan.choose(item).binding for item in flexible] == ["burst", "cloud", "burst" if limit == 1 else "cloud"]
    # Moving the first flexible request earlier must use that earlier prefix alone.
    plan = router.plan(ready=(*pinned[:6], *flexible, *pinned[6:]))
    assert plan.choose(flexible[0]).binding == "cloud"


@pytest.mark.parametrize("other_account", [False, True])
def test_varying_call_lengths_do_not_replay_every_previous_renewal(tmp_path, monkeypatch, other_account):
    count = 0
    project = Capacity.projected_fit

    def measured(*args, **kwargs):
        nonlocal count
        count += 1
        return project(*args, **kwargs)

    monkeypatch.setattr(Capacity, "projected_fit", measured)
    cfg = config(tmp_path, accounts={"paid": {"windows": [dict(seconds=60, limit=1, used=1, observed_at=after(-50))]},
                                     "lab": {"cooldown_until": after(86400)}, "vendor": {}},
                 routes={"cloud": dict(account="paid", billing="subscription", tokens_per_second=1000),
                         "desk": dict(account="lab", pool="desk", endpoint=endpoint("desk", "local")),
                         "burst": dict(account="vendor", pool="other", endpoint=endpoint("meter"))})
    router = Router(cfg, clock=lambda: T)
    earlier = [req(process_id=f"p{i}", objective_id=f"a{i}", binding="cloud",
                   input_tokens=100 + (i * 37) % 101) for i in range(100)]
    if other_account:
        earlier.insert(0, req(process_id="tomorrow", objective_id="tomorrow", binding="desk"))
    later = req(bindings=("cloud", "burst"), target=after(500))
    plan = router.plan(ready=(*earlier, later))
    assert plan.choose(later).binding == "burst"
    assert count <= 6 * len(earlier)


def test_forecast_charge_expires_before_the_next_ordinary_debit(tmp_path):
    # With one protected start at +18 and two claims at +58 and +76,
    # the first of these three units expires at +78, not +118.
    from polyinference.scheduler.routing.router import ProjectedCall

    cfg = config(tmp_path, account={"windows": [dict(seconds=60, limit=3, reserve=1, used=3, observed_at=after(-43))]})
    router = Router(cfg, clock=lambda: T)
    due = req(process_id="due", objective_id="due", binding="cloud", scheduled=True, priority=3, start=after(18))
    pending = req(bindings=("cloud", "burst"), target=after(85))
    plan = router.plan(future=(due,))
    plan.choose(pending)
    _, options = plan._options(pending)
    before = [(ProjectedCall(after(i), "paid", "cloud", 0, str(i), str(i)), after(i+1)) for i in (58, 76)]
    slot = plan._project(pending, options, before, after(76))
    assert slot[0].at == after(78)


@pytest.mark.parametrize("cause", ["this_window", "other_window", "cooldown"])
def test_protected_charge_cannot_age_while_the_account_is_unavailable(tmp_path, cause):
    # A review at +1 cannot spend a call before the account opens at
    # +10. A one-call rolling allowance thus renews at +70, never +61.
    quota = dict(seconds=60, limit=1, reserve=1)
    account = dict(windows=[quota])
    if cause == "this_window":
        quota.update(used=1, observed_at=after(-50))
    elif cause == "other_window":
        account["windows"].append(dict(seconds=20, limit=2, used=2, observed_at=after(-10)))
    else:
        account.update(cooldown_until=after(10))
    router = Router(config(tmp_path, account=account), clock=lambda: T)
    due = req(process_id="due", objective_id="due", binding="cloud", scheduled=True, priority=3, start=after(1))
    pending = req(bindings=("cloud", "burst"), target=after(69))
    plan = router.plan(future=(due,))
    assert plan.choose(pending).binding == "burst"
    patient = pending.model_copy(update={"target": after(74)})
    decision = plan.choose(patient)
    assert decision.binding == "cloud"
    assert plan.estimate_quota(patient, decision) == (after(70), after(74))


def test_same_pool_model_aliases_share_only_equivalent_wait_projections(tmp_path, monkeypatch):
    from polyinference.scheduler.routing import router as routing

    aliases = {"m" + str(i): dict(endpoint=endpoint("model" + str(i), max_inflight=1),
                                  account="paid", pool="one", billing="subscription") for i in range(8)}
    cfg = config(tmp_path, account=dict(cooldown_until=after(2)), routes=aliases)
    router = Router(cfg, clock=lambda: T)
    jobs = [req(process_id=f"j{i}", objective_id=f"j{i}", bindings=tuple(aliases),
                input_tokens=30+i, target=after(100+i)) for i in range(48)]
    count = 0
    project = routing.projected_recovery

    def measure(*args, **kwargs):
        nonlocal count
        count += 1
        return project(*args, **kwargs)

    monkeypatch.setattr(routing, "projected_recovery", measure)
    plan = router.plan(ready=jobs)
    assert plan.choose(jobs[0]).state == "wait"
    plan._schedule_waiters()
    assert [(charge.at, finish) for charge, finish in plan.schedule] == [
        (after(i+2), after(i+3)) for i in range(len(jobs))]
    assert count <= 2 * len(jobs)


def test_pressure_applies_to_projected_requests_even_when_queried_out_of_order(tmp_path):
    cfg = config(tmp_path, account=dict(windows=[dict(seconds=60, limit=1, used=1, observed_at=after(-50))]),
                 routes={
                     "cloud": dict(account="paid", billing="subscription", estimated_seconds=4),
                     "workstation": dict(endpoint=endpoint("wide", "local", max_inflight=1),
                                         account="lab", pool="device-b"),
                     "burst": dict(endpoint=endpoint("fast", estimated_microusd_per_token=2),
                                   account="vendor", pool="gpu-c", output_tokens=100),
                 })
    router = Router(cfg, clock=lambda: T)
    pinned = req(process_id="pinned", objective_id="a", binding="workstation")
    first = req(process_id="first", objective_id="b", bindings=("workstation", "cloud", "burst"), target=after(20))
    last = req(process_id="last", objective_id="c", bindings=("cloud", "burst"), target=after(20))
    for order in ((first, last), (last, first)):
        plan = router.plan(ready=(pinned, first, last))
        decisions = {r.process_id: plan.choose(r).binding for r in order}
        assert decisions == {"first": "cloud", "last": "burst"}


@pytest.mark.parametrize("stop", ["cutoff", "expires"])
def test_calendar_slot_closed_before_the_account_recovers_frees_the_reserve(tmp_path, stop):
    account = dict(cooldown_until=after(10), windows=[dict(seconds=60, limit=1, reserve=1)])
    router = Router(config(tmp_path, account=account), clock=lambda: T)
    due = req(process_id="due", objective_id="due", binding="cloud", priority=3, scheduled=True,
              start=after(1), **{stop: after(10)})
    ordinary = req(bindings=("cloud", "burst"), target=after(15))
    plan = router.plan(future=(due,))
    result = plan.choose(ordinary)
    assert (result.binding, result.state) == ("cloud", "wait")
    assert plan.estimate_quota(ordinary, result) == (after(10), after(14))


def test_a_shorter_call_can_fit_an_earlier_gap_before_a_reserved_worker(tmp_path):
    cfg = config(tmp_path, max_workers=1, accounts={"paid": {"cooldown_until": after(2)},
                                                   "lab": {"cooldown_until": after(6)}, "vendor": {}},
                 routes={"cloud": dict(account="paid", billing="subscription", estimated_seconds=1, tokens_per_second=10),
                         "workstation": dict(endpoint=endpoint("desk", "local"), account="lab", pool="device-b",
                                             estimated_seconds=3),
                         "burst": dict(account="vendor", pool="other", endpoint=endpoint("meter"))})
    router = Router(cfg, clock=lambda: T)
    # The long call must wait for the +6 to +9 worker interval, but there
    # is space for the two-second short call before that interval begins.
    later = req(process_id="late", objective_id="late", binding="workstation")
    long = req(process_id="long", objective_id="long", binding="cloud", input_tokens=60)
    short = req(bindings=("cloud", "burst"), target=after(5), input_tokens=10)
    plan = router.plan(ready=(later, long, short))
    assert plan.choose(short).binding == "cloud"
    assert plan.estimate_quota(later, plan.choose(later)) == (after(6), after(9))
    assert plan.estimate_quota(long, plan.choose(long)) == (after(9), after(16))
    assert plan.estimate_quota(short, plan.choose(short)) == (after(2), after(4))


def test_a_binding_pin_reuses_only_exclusions_with_identical_evidence(tmp_path, monkeypatch):
    from polyinference.scheduler.routing import router as routes

    cfg = config(tmp_path)
    router = Router(cfg, clock=lambda: T)
    requests = [req(process_id=f"p{i}", objective_id=f"o{i}", binding="cloud", input_tokens=i + 1,
                    output_tokens=128 if i < 8 else 256, target=after(80 + i)) for i in range(16)]
    expected = [router.choose(item) for item in requests]
    checks = []
    evaluate = routes.evaluate

    def count(config, node, *args, **kwargs):
        checks.append(node.name)
        return evaluate(config, node, *args, **kwargs)

    monkeypatch.setattr(routes, "evaluate", count)
    plan = router.plan(ready=requests)
    assert [plan.choose(item) for item in requests] == expected
    assert checks.count("workstation") <= 2
    assert checks.count("local") <= 2
    assert checks.count("cloud") == len(requests)
    assert checks.count("burst") == len(requests)  # Per-token price changes with input size.


def test_repeated_decisions_do_not_rescan_settled_grants(tmp_path, monkeypatch):
    """Bound accounting work independently of wall-clock speed and audit retention."""
    cfg = config(tmp_path, account=dict(windows=[
        dict(seconds=60, limit=2), dict(calendar="month", anchor=T, limit=5_000),
    ]))
    clock = T
    router = Router(cfg, clock=lambda: clock)
    for i in range(1_000):
        start = -60 * (1_000 - i)
        router.ledger.attempts[str(i)] = outcome(str(i), start, start + 1)
    choice = req(binding="cloud")
    assert router.choose(choice).state == "run"
    examined = set()
    read = Attempt.__getattribute__

    def record(entry, name):
        examined.add(id(entry))
        return read(entry, name)

    monkeypatch.setattr(Attempt, "__getattribute__", record)
    for i in range(3):
        clock = after(i + 1)
        if i < 2:
            router.ledger.attempts[f"new{i}"] = outcome(f"new{i}", i, i + 1)
        decision = router.choose(choice)
        assert decision.state == ("run" if i == 0 else "wait")
    assert decision.wake_at == after(60)
    assert len(examined) < 100


@pytest.mark.parametrize("priority", [3, 4])
async def test_shared_account_can_fund_both_high_priority_requests(tmp_path, priority):
    cfg = config(tmp_path, cloud=endpoint("monthly", max_inflight=2),
                 account=dict(max_inflight=2, windows=[dict(seconds=90, limit=2)]))
    rt = KernelRuntime(prepare_config(cfg))
    try:
        await rt.open()
        router = Router(rt, clock=lambda: T)
        flexible = req(bindings=["cloud", "burst"], priority=priority)
        pinned = req(binding="cloud", priority=priority, process_id="pinned", objective_id="pinned")
        plan = router.plan(ready=(flexible, pinned))
        first = plan.choose(flexible)
        assert first.binding == "cloud"
        assert plan.claim(flexible, first)
        second = plan.choose(pinned)
        assert second.state == "run" and plan.claim(pinned, second)
        assert router.choose(req(binding="cloud")).state == "wait"
        assert len(router.ledger.snapshot()) == 2
    finally:
        await rt.close()


@pytest.mark.parametrize("limit,expected", [(399, "burst"), (400, "cloud")])
def test_shared_token_window_counts_both_bounds_across_pools(tmp_path, limit, expected):
    shared = dict(account="paid", billing="subscription", verified_total_tokens=200,
                  verification_ref="attestation")
    cfg = config(tmp_path, account=dict(windows=[dict(seconds=60, unit="tokens", limit=limit)]),
                 routes={"cloud": shared, "alt": dict(**shared, endpoint=endpoint("alt"), pool="other"),
                         "burst": dict(account="vendor", pool="vendor", endpoint=endpoint("paid"))})
    router = Router(cfg, clock=lambda: T)
    pinned = req(binding="alt", process_id="pinned", objective_id="pinned")
    decision = router.choose(req(bindings=["cloud", "burst"]), ready=[pinned])
    assert decision.binding == expected


def test_paid_route_beats_late_reset_even_when_reserve_is_released_earlier(tmp_path):
    window = dict(anchor=T, seconds=60, limit=1, used=1, observed_at=T, reserve=1)
    router = Router(config(tmp_path, account=dict(windows=[window])), clock=lambda: T)
    due = req(process_id="urgent", objective_id="urgent", binding="cloud", scheduled=True,
              priority=4, start=after(5))
    request = req(bindings=["cloud", "burst"], target=after(10))
    assert router.choose(request, future=[due]).binding == "burst"
    assert router.choose(req(binding="cloud"), future=[due]).wake_at == after(60)


@pytest.mark.parametrize("seconds,deadline,expected", [(8, 7, "cloud"), (8, 10, "cloud"),
                                                      (6, 10, "cloud"), (5.5, 10, "burst")])
def test_recover_sooner_even_if_every_route_will_miss_the_soft_target(tmp_path, seconds, deadline, expected):
    cfg = config(tmp_path, account={"cooldown_until": after(2)}, routes={
        "cloud": dict(account="paid", billing="subscription", estimated_seconds=4),
        "burst": dict(endpoint=endpoint("meter"), account="vendor", pool="vendor", estimated_seconds=seconds),
    })
    router = Router(cfg, clock=lambda: T)
    urgent = req(bindings=("cloud", "burst"), target=after(5), expires=after(deadline), priority=4)
    assert router.choose(urgent).binding == expected
    assert router.choose(urgent.model_copy(update={"cutoff": after(2)})).binding == "burst"


def test_preserve_pinned_slot_without_paying_when_another_free_route_recovers(tmp_path):
    cfg = config(tmp_path, accounts={"paid": {"cooldown_until": after(2)}, "lab": {"max_inflight": 1}, "vendor": {}})
    router = Router(cfg, clock=lambda: T)
    first = req(process_id="first", objective_id="first", bindings=("cloud", "workstation", "burst"),
                priority=4, target=after(10))
    other = req(binding="workstation", target=after(5), priority=4)
    plan = router.plan(ready=(first, other))
    decision = plan.choose(first)
    assert (decision.binding, decision.state) == ("cloud", "wait")
    assert plan.choose(other).binding == "workstation"
    assert router.choose(first).binding == "workstation"


def test_wait_for_timely_prepaid_recovery_when_idle_local_would_be_late(tmp_path):
    cfg = config(tmp_path, account=dict(cooldown_until=after(2)), routes={
        "cloud": dict(account="paid", billing="subscription", estimated_seconds=3),
        "local": dict(estimated_seconds=10),
        "burst": dict(endpoint=endpoint("meter"), account="vendor", pool="vendor", estimated_seconds=1),
    })
    router = Router(cfg, clock=lambda: T)
    assert router.choose(req(target=after(4))).binding == "burst"
    decision = router.choose(req(target=after(5)))
    assert (decision.state, decision.binding, decision.wake_at) == ("wait", "cloud", after(2))
    assert router.choose(req(target=after(10))).binding == "local"


@pytest.mark.parametrize("vendor", [
    {"cooldown_until": after(1)},
    {"windows": [
        {"seconds": 18_000, "limit": 1, "used": 1, "observed_at": after(1 - 18_000)},
        {"calendar": "month", "anchor": after(1), "limit": 1, "used": 1, "observed_at": T},
    ]},
])
def test_wait_for_metered_recovery_if_only_it_can_meet_target(tmp_path, vendor):
    cfg = config(tmp_path, accounts={"paid": {}, "lab": {}, "vendor": vendor})
    router = Router(cfg, clock=lambda: T)
    urgent = req(bindings=("cloud", "burst"), target=after(3), max_microusd=200)
    decision = router.choose(urgent)
    assert (decision.state, decision.binding, decision.wake_at) == ("wait", "burst", after(1))
    for change in ({"target": after(4)}, {"max_microusd": 199}, {"allow_metered": False},
                   {"cutoff": after(1)}, {"models": ("monthly",)}):
        assert router.choose(urgent.model_copy(update=change)).binding == "cloud"
    router.clock = lambda: after(1)
    assert router.choose(urgent).binding == "burst"


def test_metered_recovery_keeps_timely_prepaid_alternative(tmp_path):
    cfg = config(tmp_path, accounts={"paid": {"cooldown_until": after(2)},
                                     "lab": {}, "vendor": {"cooldown_until": after(1)}}, routes={
        "cloud": dict(account="paid", billing="subscription", estimated_seconds=2),
        "local": dict(estimated_seconds=10),
        "burst": dict(endpoint=endpoint("meter"), account="vendor", pool="vendor", estimated_seconds=1),
    })
    router = Router(cfg, clock=lambda: T)
    assert router.choose(req(target=after(3))).binding == "burst"
    assert router.choose(req(target=after(4))).binding == "cloud"
    assert router.choose(req(target=after(10))).binding == "local"


@pytest.mark.parametrize("blocker", [
    {"cooldown_until": after(2)},
    {"windows": [{"seconds": 60, "used": 1, "limit": 1, "observed_at": after(-58)}]},
])
def test_wait_for_lower_metered_price_only_with_slack_and_no_displaced_peer(tmp_path, blocker):
    cfg = config(tmp_path, accounts={"vendor": blocker, "other": {}}, routes={
        "burst": dict(endpoint=endpoint("cheap", estimated_microusd_per_token=1, max_inflight=1),
                      account="vendor", pool="gpu-c", output_tokens=100, estimated_seconds=2),
        "extra": dict(endpoint=endpoint("costly", estimated_microusd_per_token=2),
                      account="other", pool="gpu-d", output_tokens=100, estimated_seconds=3),
    })
    router = Router(cfg, clock=lambda: T)
    flex = req(bindings=("burst", "extra"), target=after(4))
    choice = router.choose(flex, ready=(flex,))
    assert (choice.state, choice.binding, choice.wake_at) == ("wait", "burst", after(2))
    for change in ({"target": after(3)}, {"target": None}, {"cutoff": after(2)}):
        assert router.choose(flex.model_copy(update=change)).binding == "extra"
    pin = req(binding="burst", process_id="other", objective_id="other", target=after(4))
    for ready in ((flex, pin), (pin, flex)):
        assert router.choose(flex, ready=ready).binding == "extra"
    assert router.choose(flex.model_copy(update={"max_microusd": 100}), ready=(pin,)).binding == "burst"


def test_do_not_wait_for_equal_price_or_steal_a_timely_prepaid_opening(tmp_path):
    cfg = config(tmp_path, accounts={"vendor": {"cooldown_until": after(1)}, "other": {},
                                    "plan": {"cooldown_until": after(2)}}, routes={
        "burst": dict(endpoint=endpoint("later", estimated_microusd_per_token=1),
                      account="vendor", pool="gpu-c", output_tokens=100),
        "extra": dict(endpoint=endpoint("now", estimated_microusd_per_token=1),
                      account="other", pool="gpu-d", output_tokens=100),
        "cloud": dict(account="plan", billing="subscription", estimated_seconds=2),
    })
    router = Router(cfg, clock=lambda: T)
    common = req(bindings=("burst", "extra", "cloud"), target=after(3))
    assert router.choose(common).binding == "extra"
    assert router.choose(common.model_copy(update={"target": after(4)})).binding == "cloud"


def test_deliberate_wait_projects_the_selected_service_instead_of_an_earlier_reset(tmp_path):
    cfg = config(tmp_path, accounts={"paid": {"cooldown_until": after(1)},
                                     "vendor": {"cooldown_until": after(2)}}, routes={
        "local": dict(estimated_seconds=10),
        "cloud": dict(account="paid", billing="subscription", estimated_seconds=6),
        "burst": dict(endpoint=endpoint("meter"), account="vendor", pool="vendor", estimated_seconds=1),
    })
    router = Router(cfg, clock=lambda: T)
    urgent = req(target=after(4))
    plan = router.plan(ready=(urgent,))
    decision = plan.choose(urgent)
    assert (decision.state, decision.binding) == ("wait", "burst")
    assert plan.estimate_quota(urgent, decision) == (after(2), after(3))


@pytest.mark.parametrize("quick_cost,slow_cost,target,seconds", [
    (2, 1, 4, (2, 3)),   # Only the later opening meets the target.
    (2, 1, 12, (1, 11)), # The earlier, cheaper opening is sufficient.
    (1, 2, 12, (2, 3)),  # Both meet the target, prefer the cheaper opening.
    (1, 2, None, (1, 11)),  # Without a target, take the first open metered seat.
])
def test_next_poll_is_separate_from_estimated_paid_service(tmp_path, quick_cost, slow_cost, target, seconds):
    cfg = config(tmp_path, accounts={"early": {"cooldown_until": after(1)}, "later": {"cooldown_until": after(2)}},
                 routes={
        "early": dict(endpoint=endpoint("slow", estimated_microusd_per_token=slow_cost),
                      account="early", pool="slow", output_tokens=100, estimated_seconds=10),
        "later": dict(endpoint=endpoint("quick", estimated_microusd_per_token=quick_cost),
                      account="later", pool="quick", output_tokens=100, estimated_seconds=1),
    })
    router = Router(cfg, clock=lambda: T)
    first = req(bindings=("early", "later"), target=after(target) if target else None)
    plan = router.plan(ready=(first,))
    decision = plan.choose(first)
    assert (decision.state, decision.wake_at) == ("wait", after(1))
    assert plan.estimate_quota(first, decision) == tuple(map(after, seconds))
    plan._schedule_waiters()
    assert [(a.at, end) for a, end in plan.schedule] == [tuple(map(after, seconds))]
    router.clock = lambda: after(1)
    assert router.choose(first).binding == ("later" if seconds[0] == 2 else "early")


@pytest.mark.parametrize(("target", "peer_target", "cutoff", "workers", "choice"), [
    (None, None, None, 2, "local"),
    (60, 60, None, 2, "local"),
    (60, 8, None, 2, "local"),  # Equal finish is timely.
    (60, -1, None, 2, "local"),
    (60, 7, None, 2, "cloud"),
    (60, 4, None, 1, "local"),  # Paid work would also block the only worker.
    (60, 6, None, 1, "cloud"),
    (3, None, None, 2, "cloud"),  # The flexible request has its own deadline.
    (60, None, 4, 2, "cloud"),  # The peer must start strictly before +4.
    (60, None, 4.1, 2, "local"),
])
def test_busy_peer_alone_cannot_justify_metered_service(
        tmp_path, target, peer_target, cutoff, workers, choice):
    cfg = config(tmp_path, local=endpoint("tiny", "local", max_inflight=1), max_workers=workers,
                 cloud=endpoint("metered", estimated_microusd_per_token=1),
                 routes={"local": dict(estimated_seconds=4),
                         "cloud": dict(output_tokens=90, estimated_seconds=2)})
    router = Router(cfg, clock=lambda: T)
    flex = req(target=after(target) if target else None)
    peer = req(process_id="peer", objective_id="peer", binding="local",
               target=after(peer_target) if peer_target else None, cutoff=after(cutoff) if cutoff else None)
    for ready in ((flex, peer), (peer, flex)):
        plan = router.plan(ready=ready)
        assert plan.choose(flex).binding == choice
        assert plan.choose(peer).binding == "local"
        assert router.choose(flex.model_copy(update={"allow_metered": False}), ready=ready).binding == "local"


def test_keep_the_only_timely_route_for_a_peer_with_a_late_alternative(tmp_path):
    cfg = config(tmp_path, local=endpoint("tiny", "local", max_inflight=1), max_workers=2, routes={
        "local": dict(estimated_seconds=1),
        "cloud": dict(account="paid", billing="subscription", estimated_seconds=2),
        "burst": dict(account="vendor", pool="burst", endpoint=endpoint("fast", estimated_microusd_per_token=1),
                      output_tokens=100, estimated_seconds=10),
    })
    router = Router(cfg, clock=lambda: T)
    first = req(bindings=("cloud", "local"), target=after(3), priority=4)
    peer = req(process_id="peer", objective_id="peer", bindings=("local", "burst"), target=after(1.5))
    for ready in ((first, peer), (peer, first)):
        plan = router.plan(ready=ready)
        assert plan.choose(first).binding == "cloud"
        assert plan.choose(peer).binding == "local"
    for deadline in ({"target": after(10)}, {"target": None}, {"target": after(0.5)}):
        other = peer.model_copy(update=deadline)
        assert router.choose(first, ready=(first, other)).binding == "local"
    expiring = peer.model_copy(update={"expires": after(1.5), "target": None})
    assert router.choose(first, ready=(first, expiring)).binding == "cloud"


@pytest.mark.parametrize("only_slow_fallback", [False, True])
def test_equal_finish_after_a_miss_still_protects_a_peers_only_timely_recovery(tmp_path, only_slow_fallback):
    cfg = config(tmp_path, accounts={"vendor": {"cooldown_until": after(2)}, "other": {}}, routes={
        "local": dict(estimated_seconds=8),
        "burst": dict(endpoint=endpoint("cheap", estimated_microusd_per_token=1, max_inflight=1),
                      account="vendor", pool="gpu-c", output_tokens=100, estimated_seconds=2),
        "extra": dict(endpoint=endpoint("costly", estimated_microusd_per_token=2),
                      account="other", pool="gpu-d", output_tokens=100, estimated_seconds=4),
    })
    router = Router(cfg, clock=lambda: T)
    flex = req(bindings=("burst", "extra"), target=after(3))
    # No other work needs the opening. Both choices finish at +4.
    assert router.choose(flex, ready=(flex,)).binding == "burst"
    alternative = ("burst", "local") if only_slow_fallback else ("burst",)
    peer = req(bindings=alternative, process_id="other", objective_id="other", target=after(4.5))
    for target in (3, 4.5):
        urgent = flex.model_copy(update={"target": after(target)})
        for ready in ((urgent, peer), (peer, urgent)):
            assert router.choose(urgent, ready=ready).binding == "extra"
            assert router.choose(peer, ready=ready).binding == "burst"


@pytest.mark.parametrize("metered", [False, True])
@pytest.mark.parametrize("workers,peer_target,slots,expected", [
    (2, 4, 1, "extra"),   # Keeping the only other slot available saves the second target.
    (1, 4, 1, "cloud"),   # Paid service would also occupy the only worker until +3.
    (2, 3, 1, "cloud"),   # The other turn already cannot meet its target.
    (2, 6, 1, "cloud"),   # Both can finish in time on the same route.
    (2, 4, 2, "cloud"),   # Enough seats are opening together.
])
def test_only_pay_to_protect_an_achievable_target(tmp_path, metered, workers, peer_target, slots, expected):
    cfg = config(tmp_path, max_workers=workers, cloud=endpoint("later", max_inflight=slots,
                 **({"estimated_microusd_per_token": 1} if metered else {})),
                 accounts={"desk": {"cooldown_until": after(2)}, "other": {}}, routes={
        "cloud": dict(account="desk", billing="metered" if metered else "subscription", pool="desk",
                      output_tokens=100, estimated_seconds=2),
        "local": dict(estimated_seconds=10),
        "extra": dict(endpoint=endpoint("now", estimated_microusd_per_token=2),
                      account="other", pool="other", output_tokens=100, estimated_seconds=3),
    })
    router = Router(cfg, clock=lambda: T)
    flex = req(bindings=("cloud", "extra"), target=after(4))
    peer = req(process_id="only", objective_id="only", bindings=("cloud", "local"), target=after(peer_target))
    for reverse in (True, False):
        plan = router.plan(ready=(flex, peer))
        if reverse:
            plan.choose(peer)
        choice = plan.choose(flex)
        assert choice.binding == expected
        if expected == "extra":
            assert choice.reason == "preserve a peer’s only timely opening"
        assert router.choose(flex.model_copy(update={"max_microusd": 100}), ready=(flex, peer)).binding == "cloud"
    # An earlier send cutoff rules out the delayed route for the peer.
    blocked = peer.model_copy(update={"cutoff": after(2)})
    assert router.choose(flex, ready=(flex, blocked)).binding == "cloud"
    assert not router.ledger.pending and not router.claims


def test_scheduled_work_cannot_protect_an_account_outside_its_budget(tmp_path):
    cfg = config(tmp_path, accounts={"vendor": {"windows": [dict(seconds=60, limit=1, reserve=1)]},
                                     "paid": {}, "lab": {}})
    router = Router(cfg, clock=lambda: T)
    future = req(process_id="future", objective_id="future", start=after(20),
                 priority=3, scheduled=True, max_microusd=0)
    projected = router.choose(future)
    assert projected.state == "wait"
    assert next(c for c in projected.candidates if c.binding == "burst").state == "reject"
    main = req(binding="burst", expires=after(10))
    assert router.choose(main, future=(future,)).state == "run"
    funded = future.model_copy(update={"max_microusd": 500})
    assert router.choose(main, future=(funded,)).state == "wait"


@pytest.mark.parametrize("pressure", ["scheduled", "at_reset", "pinned"])
def test_project_recovery_against_other_demand_before_waiting(tmp_path, pressure):
    windows = [dict(seconds=60, limit=1, used=1, observed_at=T, anchor=T,
                    reserve=int(pressure == "at_reset"))]
    if pressure == "scheduled":
        windows.append(dict(seconds=30, limit=1, reserve=1))
    cfg = config(tmp_path, account={"windows": windows}, routes={
        "cloud": dict(account="paid", billing="subscription", estimated_seconds=4),
        "burst": dict(endpoint=endpoint("fast", estimated_microusd_per_token=2),
                      account="vendor", pool="gpu-c", output_tokens=100, estimated_seconds=20),
    })
    router = Router(cfg, clock=lambda: T)
    peer = req(process_id="peer", objective_id="peer", binding="cloud", priority=4)
    main = req(bindings=["cloud", "burst"], target=after(70))
    assert router.choose(main).wake_at == after(60)
    if pressure == "scheduled":
        # At +60 the rolling window will include a start outside today's
        # immediate protection range. Waiting would finish no earlier than +80.
        other = {"future": (peer.model_copy(update={"start": after(75), "scheduled": True}),)}
        next_fit = 105
    elif pressure == "at_reset":
        other = {"future": (peer.model_copy(update={"start": after(60), "scheduled": True}),)}
        next_fit = 120
    else:
        other = {"ready": (peer, main)}
        next_fit = 120
        assert router.choose(main, ready=(main, peer)).wake_at == after(60)
        assert router.choose(main, ready=(peer.model_copy(update={"cutoff": after(60)}), main)).wake_at == after(60)
    first = router.choose(main, **other)
    assert (first.state, first.binding) == ("run", "burst")
    later = main.model_copy(update={"target": after(next_fit + 4)})
    assert router.choose(later, **other).wake_at == after(60)
    assert router.choose(main.model_copy(update={"allow_metered": False}), **other).state == "wait"


@pytest.mark.parametrize("stop", ["expires", "cutoff"])
def test_expired_before_release_demand_never_protects_quota(tmp_path, stop):
    window = dict(anchor=T, seconds=60, limit=1, reserve=1)
    router = Router(config(tmp_path, account=dict(windows=[window])), clock=lambda: T)
    due = req(process_id="urgent", objective_id="urgent", binding="cloud", scheduled=True,
              priority=4, start=after(5), **{stop: after(5)})
    assert router.choose(req(binding="cloud"), future=[due]).state == "run"


def test_provider_check_must_start_after_circuit_opens(tmp_path):
    cfg = config(tmp_path, account=dict(failures_before_probe=1, probe_delay_seconds=20),
                 cloud=endpoint("monthly", max_inflight=3))
    router = Router(cfg, clock=lambda: after(30))
    router.ledger.attempts.update(
        failed=outcome("failed", 1, 2, fault="service_unavailable"),
        late=outcome("late", 0, 7),
        probe=outcome("probe", 22),
    )
    assert router.choose(req(binding="cloud")).reason == "recovery probe in flight"
    router.ledger.attempts["probe"] = outcome("probe", 22, 25)
    assert router.choose(req(binding="cloud")).state == "run"


def test_invalid_request_does_not_apply_account_retry_delay(tmp_path):
    router = Router(config(tmp_path), clock=lambda: after(3))
    router.ledger.attempts["bad"] = outcome("bad", 1, 2, fault="invalid_request", delay=90_000)
    assert router.choose(req(binding="cloud")).state == "run"


def test_output_size_stays_within_caller_context_and_verified_bounds(tmp_path):
    cfg = config(tmp_path, routes={"cloud": dict(account="paid", billing="subscription",
        context_tokens=700, output_sizes=[32, 64, 128, 512], verified_total_tokens=600,
        verification_ref="fixture")})
    router = Router(cfg, clock=lambda: T)
    decision = router.choose(req(binding="cloud", priority=4, input_tokens=500, output_tokens=256))
    assert decision.state == "run"
    assert next(c for c in decision.candidates if c.binding == "cloud").output_tokens == 64
    assert router.choose(req(binding="cloud", priority=4, input_tokens=569)).state == "reject"


@pytest.mark.parametrize("invalid", [
    {}, {"calendar": "month"}, {"calendar": "month", "seconds": 60, "anchor": T},
    {"calendar": "week", "anchor": T}, {"seconds": -1},
])
def test_window_period_is_explicit(invalid):
    with pytest.raises(ValueError):
        Window(limit=10, **invalid)
    assert "calendar" not in Window(limit=10, seconds=60).model_dump(mode="json")


@pytest.mark.parametrize("year,day", [(2027, 28), (2028, 29)])
def test_utc_billing_day_recovers_after_short_month(year, day):
    window = Window(calendar="month", anchor="2026-01-31T12:00:00-05:00", limit=1)
    january = T.replace(year=year, month=1, day=31, hour=17)
    february = january.replace(month=2, day=day)
    march = january.replace(month=3)
    assert reset(window, january) == reset(window, february - timedelta(microseconds=1)) == february
    assert reset(window, february) == march
    assert reset(window, march) == january.replace(month=4, day=30)
    assert reset(window, january.replace(month=12)) == january.replace(year=year + 1)


@pytest.mark.parametrize("days_before,wait_days", [(2, 7), (10, 10)])
async def test_all_resets_and_observations_survive_restart(tmp_path, days_before, wait_days):
    anchor = T.replace(month=1, day=31, hour=12)
    end = anchor.replace(month=2, day=28)
    at = end - timedelta(days=days_before)
    cfg = prepare_config(config(tmp_path, account=dict(windows=[
        dict(seconds=18_000, limit=1), dict(seconds=604_800, limit=1),
        dict(calendar="month", anchor=anchor, limit=1),
    ])))
    expected = at + timedelta(days=wait_days)
    request = req(binding="cloud")
    for fresh in (True, False):
        rt = KernelRuntime(cfg)
        try:
            await rt.open()
            router = Router(rt, clock=lambda: at)
            if fresh:
                report = observe(at, used=[1, 1, 1], known_until=expected + timedelta(days=1))
                router.observe("paid", report, expected_revision=0)
            assert router.choose(request).wake_at == expected
            if not fresh:
                at = expected - timedelta(microseconds=1)
                assert router.choose(request).state == "wait"
                at = expected
                assert router.choose(request).state == "run"
        finally:
            await rt.close()


@pytest.mark.parametrize("shared", ["device", "credential"])
def test_implicit_bindings_do_not_duplicate_an_explicit_account(tmp_path, shared):
    local = endpoint("local-model", "local")
    remote = endpoint("cloud-model")
    if shared == "device":
        remote.update(base_url=local["base_url"], inference_location="local")
    else:
        local.update(api_key_env="EXAMPLE_SHARED_TOKEN")
        remote.update(api_key_env="EXAMPLE_SHARED_TOKEN")
    with pytest.raises(ValueError, match="aliases must use one"):
        config(tmp_path, local=local, cloud=remote, routes={},
               accounts={"local": dict(max_inflight=1), "cloud": dict(max_inflight=1)})


@pytest.mark.parametrize("shared", [True, False])
async def test_implicit_local_bindings_count_one_slot_per_device(tmp_path, shared):
    first = endpoint("first", "local", max_inflight=1)
    second = endpoint("second", "local", max_inflight=1)
    if shared:
        second["base_url"] = first["base_url"] + "/"
    cfg = config(tmp_path, local=first, cloud=second, routes={}, accounts={})
    rt = KernelRuntime(prepare_config(cfg))
    try:
        await rt.open()
        router = Router(rt, clock=lambda: T)
        local = req(binding="local")
        other = req(binding="cloud", process_id="second", objective_id="second")
        router.claim(local, router.choose(local))
        decision = router.choose(other)
        assert decision.state == ("wait" if shared else "run")
        if shared:
            assert decision.reason == "physical pool busy"
        router.settle(local)
        assert router.choose(other).state == "run"
    finally:
        await rt.close()


def test_implicit_pool_rejects_disagreeing_capacities(tmp_path):
    with pytest.raises(ValueError, match="physical pool capacity"):
        config(tmp_path, local=endpoint("same", "local", max_inflight=1),
               cloud=endpoint("same", "local", max_inflight=2), routes={}, accounts={})


def test_high_urgency_cannot_invent_a_costlier_model_requirement(tmp_path):
    cfg = config(tmp_path, routes={
        "economy": dict(account="paid", pool="common", endpoint=endpoint(
            "economy", estimated_microusd_per_token=1), output_tokens=100, bracket=2, estimated_seconds=5),
        "priority": dict(account="vendor", pool="dedicated", endpoint=endpoint(
            "priority", estimated_microusd_per_token=3), output_tokens=100, bracket=3, estimated_seconds=1),
    })
    router = Router(cfg, clock=lambda: T)
    request = req(bindings=["economy", "priority"], priority=4)
    assert router.choose(request).binding == "economy"
    assert router.choose(request.model_copy(update={"bracket": 3})).binding == "priority"
    assert router.choose(request.model_copy(update={"target": after(2)})).binding == "priority"
    strict = request.model_copy(update={"target": after(2), "max_microusd": 150})
    assert router.choose(strict).binding == "economy"
    assert router.choose(strict.model_copy(update={"bracket": 3})).state == "reject"


def test_unreported_token_bound_cannot_erase_external_rolling_usage(tmp_path):
    cfg = config(tmp_path, routes={"cloud": dict(account="paid", billing="subscription",
        verified_total_tokens=200, verification_ref="fixture")}, account=dict(windows=[
            dict(seconds=60, unit="tokens", limit=300, observed_at=after(30), used=150),
        ]))
    router = Router(cfg, clock=lambda: after(65))
    # The call's original estimate aged out. It cannot establish how much
    # of the provider's later 150-token observation it actually consumed.
    router.ledger.attempts["old"] = outcome("old", 0, 5)
    decision = router.choose(req(binding="cloud"))
    assert decision.state == "wait" and decision.wake_at == after(90)
    # Once there is a matching final count, the overlap can be subtracted.
    confirmed = outcome("old", 0).observe({
        "execution_termination": "confirmed_stopped", "state": "succeeded", "effects": "none",
        "finished_at": after(5), "extensions": {}, "usage": [
            {"metric": "tokens", "provenance": "provider_reported", "value": 100},
        ],
    })
    router.ledger.attempts["old"] = confirmed
    assert router.choose(req(binding="cloud")).state == "run"


def test_stale_or_occupied_account_is_not_a_promised_reset(tmp_path):
    cfg = config(tmp_path, account=dict(cooldown_until=after(30), known_until=after(30)))
    router = Router(cfg, clock=lambda: T)
    request = req(bindings=["cloud", "burst"], target=after(50))
    assert router.choose(request).binding == "burst"
    cfg = config(tmp_path, account=dict(cooldown_until=after(30), max_inflight=1))
    router = Router(cfg, clock=lambda: T)
    router.ledger.attempts["other"] = outcome("other", -1).model_copy(update={"pool": "elsewhere"})
    assert router.choose(request).binding == "burst"


@pytest.mark.parametrize("budget,attempts", [
    (dict(max_retries=0), 1), (dict(max_microusd=3_599), 1),
    (dict(max_retries=1, max_microusd=3_600), 2),
])
async def test_background_retry_debits_survive_reopen(tmp_path, monkeypatch, budget, attempts):
    calls = fake_provider(monkeypatch, failure=ProviderError("outage", category="service_unavailable"),
                          usage=900)
    cfg = prepare_config(config(tmp_path, model_call_retries=1, model_retry_delay_ms=0,
        background_budget=budget, routes={
            "burst": dict(endpoint=endpoint("fast", estimated_microusd_per_token=2),
                          account="vendor", pool="gpu-c", output_tokens=100,
                          verified_total_tokens=900, verification_ref="fixture"),
        }))
    for fresh in (True, False):
        rt = KernelRuntime(cfg)
        try:
            await rt.open()
            router = Router(rt)
            if fresh:
                io = V1AgentIO(rt, "simple", "one short fact", {})
                call = invoke(router, io, "first", binding="burst", background=True)
                if attempts == 1:
                    with pytest.raises(RuntimeError, match="background"):
                        await call
                else:
                    assert await call == "ready"
            rows = router.ledger.snapshot()
            assert len(rows) == len(calls) == attempts
            assert sum(row.cost for row in rows) == attempts * 1800
            assert sum(row.retry for row in rows) == attempts - 1
            assert all(row.objective_id == "o" and row.background for row in rows)
            assert router.choose(req(objective_id="other", binding="burst")).state == "run"
            if "max_microusd" in budget:
                assert router.choose(req(objective_id="other", binding="burst", background=True)).state == "reject"
        finally:
            await rt.close()
