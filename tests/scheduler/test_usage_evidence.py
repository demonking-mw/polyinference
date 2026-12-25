"""Account observations, physical attempts and metered use across restart."""

from datetime import timedelta

import pytest
from test_routing import config, endpoint, fake_provider, invoke, observe, req

from polyinference.general_agents.os_v1 import V1AgentIO
from polyinference.primitives import now
from polyinference.runtime.inference import ProviderError
from polyinference.runtime.kernel import KernelRuntime
from polyinference.scheduler.routing import Router, prepare_config


@pytest.mark.parametrize("initial", [False, True])
async def test_success_on_observation_tick_cannot_erase_previous_usage(tmp_path, monkeypatch, initial):
    # A coarse clock cannot order the account snapshot and a subsequent call.
    # The recorded observation revision can, including across a restart.
    at = now()
    monkeypatch.setattr("polyinference.runtime.kernel.now", lambda: at)
    calls = fake_provider(monkeypatch, usage=900)
    windows = [dict(seconds=60, limit=3), dict(seconds=60, anchor=at, limit=2700, unit="tokens")]
    if initial:
        for window, used in zip(windows, (2, 1800)):
            window.update(observed_at=at, used=used)
    cfg = prepare_config(config(tmp_path, account=dict(windows=windows), routes={
        "cloud": dict(account="paid", billing="subscription", verified_total_tokens=900,
                      verification_ref="fixture"),
    }))
    for fresh in (True, False):
        rt = KernelRuntime(cfg)
        try:
            await rt.open()
            clock = at
            router = Router(rt, clock=lambda: clock)
            if fresh:
                io = V1AgentIO(rt, "simple", "one short fact", {})
                if not initial:
                    assert await invoke(router, io, "before", binding="cloud") == "ready"
                    router.observe("paid", observe(at, used=(2, 1800)), expected_revision=0)
                assert await invoke(router, io, "after", binding="cloud") == "ready"
            assert len(calls) == (1 if initial else 2)
            check = req(binding="cloud", objective_id="other")
            decision = router.choose(check)
            assert next(c for c in decision.candidates if c.binding == "cloud").remaining == (0, 0)
            assert decision.state == "wait" and decision.wake_at == at + timedelta(seconds=60)
            assert router.choose(req(binding="local", objective_id="other")).state == "run"
            clock = decision.wake_at
            assert router.choose(check).state == "run"
        finally:
            await rt.close()


@pytest.mark.parametrize("usage", [100, None])
async def test_unsubmitted_attempt_releases_only_provider_debits(tmp_path, monkeypatch, usage):
    calls = fake_provider(monkeypatch, failure=ProviderError("offline", category="connection", submitted=False),
                          usage=usage)
    cfg = prepare_config(config(tmp_path, model_call_retries=1, model_retry_delay_ms=0,
        run_spend_budget_microusd=2000, cloud=endpoint("primary", estimated_microusd_per_token=2),
        account=dict(available=False, unknown_allowance=1, windows=[dict(seconds=60, limit=1)]),
        routes={
            "cloud": dict(account="paid", verified_total_tokens=900, verification_ref="fixture"),
            "other": dict(endpoint=endpoint("independent", estimated_microusd_per_token=2), pool="second",
                          account="lab", verified_total_tokens=900, verification_ref="fixture"),
        }))
    budget = dict(max_calls=2, max_retries=1, max_microusd=1800, max_tokens=900)
    for fresh in (True, False):
        rt = KernelRuntime(cfg)
        try:
            await rt.open()
            router = Router(rt)
            if fresh:
                io = V1AgentIO(rt, "simple", "one short fact", {})
                assert await invoke(router, io, "first", binding="cloud", **budget) == "ready"
            assert len(calls) == 2
            first, retry = sorted(router.ledger.snapshot(), key=lambda row: row.retry)
            assert first.unsubmitted and (first.tokens, first.cost) == (0, 0)
            assert retry.retry and retry.success and retry.reported_tokens == (usage is not None)
            tokens = 900 if usage is None else usage
            capacity = router.ledger.capacity(now())
            assert capacity.unknown == {"paid": 1}
            assert (capacity.run_tokens, capacity.run_spend) == (tokens, tokens * 2)
            assert capacity.objective["o"] == (2, 1, tokens, tokens * 2, False)
            blocked = router.choose(req(binding="cloud", objective_id="new"))
            assert blocked.reason == ("unknown account availability" if usage is not None
                                      else "run estimated spend limit")
            assert router.choose(req(binding="other", **budget)).state == "reject"
            # The other account has its own allowance but shares the run's
            # remaining money. Only a reported count frees the difference.
            independent = router.choose(req(binding="other", objective_id="new"))
            assert independent.state == ("run" if usage is not None else "reject")
        finally:
            await rt.close()


async def test_reported_tokens_do_not_supply_a_missing_price(tmp_path, monkeypatch):
    calls = fake_provider(monkeypatch, usage=25)
    cfg = prepare_config(config(tmp_path, routes={"cloud": dict(account="paid", billing="metered",
                                                               output_tokens=100)}))
    rt = KernelRuntime(cfg)
    try:
        await rt.open()
        router = Router(rt)
        assert router.choose(req(binding="cloud", max_microusd=1000)).reason == "unknown price"
        io = V1AgentIO(rt, "simple", "one short fact", {})
        assert await invoke(router, io, "first", binding="cloud") == "ready"
        attempt, = router.ledger.snapshot()
        assert attempt.reported_tokens and attempt.tokens == 25 and attempt.cost is None
        assert router.ledger.usage(now()).objective["o"].cost is None
        assert len(calls) == 1
    finally:
        await rt.close()

    # A known token rate alone cannot bound an uncapped cloud reply.
    priced = config(tmp_path, cloud=endpoint("priced", estimated_microusd_per_token=2),
                    routes={}, run_spend_budget_microusd=1000)
    router = Router(priced)
    assert router.choose(req(binding="cloud")).reason == "no full-attempt cost estimate"
    assert router.choose(req(binding="cloud", output_tokens=500)).state == "run"
