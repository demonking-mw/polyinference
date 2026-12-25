"""Shared-account forecasts at release, route choice and handoff."""

from datetime import timedelta

import pytest
from test_routing import T, config, endpoint, fake_provider, observe, req

from polyinference.general_agents.os_v1 import V1AgentIO
from polyinference.primitives import now
from polyinference.runtime.kernel import KernelRuntime
from polyinference.scheduler.routing import Router, prepare_config


def after(seconds):
    return T + timedelta(seconds=seconds)


def inventory(tmp_path, account, *, second=None, tokens=False, shared_pool=False):
    def bound(size):
        return {"verified_total_tokens": size, "verification_ref": "fixture"} if tokens else {}

    return config(tmp_path, max_workers=4, cloud=endpoint("monthly", max_inflight=1 if shared_pool else 2),
                  accounts={"paid": account, "lab": second or {}, "vendor": {}},
                  routes={
                      "cloud": dict(account="paid", billing="subscription", estimated_seconds=80, **bound(2000)),
                      "alt": dict(account="lab" if second else "paid", billing="subscription", estimated_seconds=4,
                                  pool="cloud" if shared_pool else "alt", endpoint=endpoint("alt", max_inflight=1),
                                  **bound(1000)),
                      "burst": dict(account="vendor", pool="meter", estimated_seconds=68, output_tokens=100,
                                    endpoint=endpoint("meter", estimated_microusd_per_token=2)),
                  })


@pytest.mark.parametrize("period", ["weekly", "monthly"])
@pytest.mark.parametrize("stop", ["cutoff", "expires"])
async def test_impossible_scheduled_token_demand_does_not_block_smaller_alias(tmp_path, monkeypatch, period, stop):
    calls = fake_provider(monkeypatch)
    at = now()
    shape = dict(seconds=604800) if period == "weekly" else dict(calendar="month", anchor=at)
    window = dict(limit=2000, used=1000, reserve=2000, unit="tokens", observed_at=at, **shape)
    cfg = inventory(tmp_path, dict(windows=[window]), tokens=True)
    runtime = KernelRuntime(prepare_config(cfg))
    try:
        await runtime.open()
        router = Router(runtime, clock=lambda: at)
        io = V1AgentIO(runtime, "simple", "one short fact", {})
        end = at + timedelta(seconds=120)
        high = req(process_id="high", objective_id="scheduled", scheduled=True, priority=3,
                   start=at + timedelta(seconds=90), bindings=("cloud",), **{stop: end})
        ordinary = req(process_id=f"{io.process_prefix}-general-first", bindings=("alt", "burst"),
                       target=at + timedelta(seconds=70))
        assert router.choose(high).wake_at == end
        # A smaller qualifying alias can use the final 1,000 units. Protect it
        # even though the larger model cannot spend before the next renewal.
        flexible = high.model_copy(update={"bindings": ("cloud", "alt")})
        assert router.choose(ordinary, future=(flexible,)).binding == "burst"
        plan = router.plan(future=(high,))
        decision = plan.choose(ordinary)
        assert (decision.state, decision.binding) == ("run", "alt")
        assert plan.claim(ordinary, decision)
        assert router.ledger.pending[ordinary.process_id].tokens == 1000
        io.role_aliases = {"general": decision.role_alias}
        try:
            assert await io.model("general", "answer", "one short fact", "first") == "ready"
        finally:
            router.settle(ordinary)
        assert [call[1] for call in calls] == ["alt"]
    finally:
        await runtime.close()


@pytest.mark.parametrize("sibling", [True, False])
@pytest.mark.parametrize("used", [0, 1])
def test_prepared_ticket_projected_on_one_account_retires_other_reserves(tmp_path, sibling, used):
    window = dict(seconds=604800, limit=1 + used, reserve=1, used=used, observed_at=T)
    cfg = inventory(tmp_path, dict(windows=[window], cooldown_until=after(10)),
                    second=dict(windows=[window], cooldown_until=after(11)))
    router = Router(cfg, clock=lambda: T)
    high = req(process_id="high", objective_id="scheduled", scheduled=True, priority=3,
               start=T, bindings=("cloud", "alt"))
    review = high.model_copy(update={"start": after(.25)})
    other = review.model_copy(update={"process_id": "sibling", "bindings": ("alt",)})
    ordinary = req(bindings=("alt", "burst"), target=after(90))
    future = (review, other) if sibling else (review,)
    plan = router.plan(ready=(high, ordinary), future=future)
    assert plan.estimate_quota(high, plan.choose(high)) == (after(10), after(90))
    decision = plan.choose(ordinary)
    if sibling:
        assert (decision.state, decision.binding) == ("run", "burst")
    else:
        assert (decision.state, decision.binding, decision.wake_at) == ("wait", "alt", after(11))
        assert plan.estimate_quota(ordinary, decision) == (after(11), after(15))
    assert not router.ledger.pending and not router.ledger.attempts


@pytest.mark.parametrize("bottleneck", ["account", "pool", "spare", "tightened"])
async def test_rolling_reserve_cannot_age_before_live_slot_releases(tmp_path, bottleneck):
    window = dict(seconds=60, limit=2 if bottleneck == "tightened" else 1, reserve=1)
    account = dict(windows=[window], max_inflight=1 if bottleneck == "account" else 2)
    cfg = inventory(tmp_path, account, shared_pool=bottleneck == "pool")
    runtime = KernelRuntime(prepare_config(cfg))
    try:
        await runtime.open()
        router = Router(runtime, clock=lambda: after(-55))
        if bottleneck == "tightened":
            # Both calls started under the original allowance. With a new
            # one-seat ceiling the first release at +10 is insufficient.
            router.clock = lambda: after(-70)
            first = req(process_id="first", objective_id="first", binding="cloud")
            router.claim(first, router.choose(first))
            router.ledger.debit(router.ledger.pending["first"].model_copy(update={"operation_id": "first"}))
            router.clock = lambda: after(-55)
        busy = req(process_id="busy", objective_id="busy", binding="cloud")
        router.claim(busy, router.choose(busy))
        router.ledger.debit(router.ledger.pending["busy"].model_copy(update={"operation_id": "busy"}))
        router.clock = lambda: T
        if bottleneck == "tightened":
            router.observe("paid", observe(T, used=(0,), limits=(1,), max_inflight=1), expected_revision=0)
        # Quota renews at +5. The live 80s call occupies the only usable
        # seat until +25, so the protected call can next renew only at +85.
        high = req(process_id="high", objective_id="scheduled", scheduled=True, priority=3,
                   start=after(1), binding="alt")
        ordinary = req(bindings=("alt", "burst"), target=after(78))
        plan = router.plan(future=(high,))
        if bottleneck == "spare":
            wait = plan.choose(ordinary)
            assert (wait.state, wait.binding) == ("wait", "alt")
            assert plan.estimate_quota(ordinary, wait) == (after(65), after(69))
            return
        assert plan.choose(ordinary).binding == "burst"
        patient = ordinary.model_copy(update={"target": after(89)})
        wait = plan.choose(patient)
        assert (wait.state, wait.binding) == ("wait", "alt")
        assert plan.estimate_quota(patient, wait) == (after(85), after(89))
        assert router.ledger.attempts.unsettled == ({"first", "busy"} if bottleneck == "tightened" else {"busy"})
    finally:
        await runtime.close()
