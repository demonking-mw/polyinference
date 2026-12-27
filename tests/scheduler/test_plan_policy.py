"""Offline subscription snapshots, fairness and shared budget regressions."""

import asyncio
import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta
from threading import Event

import pytest
from test_batch import host, reply, simple
from test_batch import settings as settings
from test_routing import T, config, fake_provider, invoke, req
from test_workspace import answer, body, wait_for

from polyinference.general_agents.os_v1 import V1AgentIO
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference, ProviderError
from polyinference.runtime.kernel import KernelRuntime
from polyinference.scheduler.batch import HostProgram, open_managed_batch
from polyinference.scheduler.batch.operator import _status_line
from polyinference.scheduler.observations import routes
from polyinference.scheduler.routing import Router, RoutingConfig, prepare_config
from polyinference.scheduler.routing.codex_plan import PlanMonitor, parse_plan, read_plan
from polyinference.scheduler.routing.contracts import SharedCap
from polyinference.scheduler.routing.ledger import Estimate
from polyinference.scheduler.routing.shared import shared_limit
from polyinference.ui_workspace import Workspace


def native(name):
    return dict(protocol="codex_app_server", command=["codex", "app-server"],
                inference_location="cloud", model="gpt-6-" + name)


def subscription(path):
    profile = config(path, account={"codex_plan": True}, cloud=native("sol"),
                     routes={"cloud": {"account": "paid", "pool": "cli"},
                             **{x: {"account": "paid", "pool": "cli", "endpoint": native(x)}
                                for x in ("astra", "luna", "terra")}})
    return prepare_config(profile)


def payload(short=25, long=50):
    return {"ordinaryUsageAllowed": True, "rateLimitsByLimitId": {"codex": {
        "primary": {"windowDurationMins": 300, "resetsAt": int(T.timestamp()) + 720, "usedPercent": short},
        "secondary": {"windowDurationMins": 10080, "resetsAt": int(T.timestamp()) + 86400, "usedPercent": long},
    }}}


def test_inferred_brackets_survive_serialization_and_distinguish_explicit_pins(tmp_path):
    cfg = subscription(tmp_path)
    restored = RoutingConfig.model_validate_json(cfg.model_dump_json())
    for profile in (cfg, restored, prepare_config(restored)):
        assert {k: node.route.bracket for k, node in Router(profile).nodes.items()} == {
            "local": 1, "luna": 1, "cloud": 2, "astra": 3, "terra": 0}
    explicit = restored.model_dump()
    explicit["routes"]["cloud"]["bracket"] = 1
    pinned = RoutingConfig.model_validate(explicit)
    assert Router(pinned).nodes["cloud"].route.bracket == 1
    assert pinned.model_dump_json() != cfg.model_dump_json()


async def test_native_limit_reader_uses_only_signed_in_read_requests(monkeypatch):
    for key in ["OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"]:
        monkeypatch.setenv(key, "fixture-must-not-be-forwarded")
    script = """
import sys, json, os
assert not any(k in os.environ for k in ("OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"))
assert not os.listdir(".")
for method in ["initialize", "initialized", "account/read", "account/rateLimits/read"]:
    request = json.loads(sys.stdin.readline())
    assert request["method"] == method
    if method == "initialized":
        continue
    if method == "account/read":
        assert request["params"] == {"refreshToken": False}
        result = {"account":{"type":sys.argv[1], "email":"private-fixture@example.invalid"}}
    elif method == "account/rateLimits/read":
        assert request["params"] == {}
        result = json.loads(sys.argv[2])
    else:
        result = {}
    print(json.dumps({"method":"account/updated","params":{}}), flush=True)
    print(json.dumps({"id":request["id"],"result":result}), flush=True)
"""
    program = (sys.executable, "-I", "-c", script)
    report = json.dumps(payload())
    observed = await asyncio.wait_for(read_plan((*program, "chatgpt", report), lambda: T), 5)
    assert observed == parse_plan(payload(), T)
    assert "private-fixture" not in repr(observed)
    with pytest.raises(ValueError, match="subscription login"):
        await asyncio.wait_for(read_plan((*program, "apiKey", report), lambda: T), 5)


async def test_codex_plan_resets_decide_whether_metered_fallback_is_needed(tmp_path, monkeypatch):
    profile = config(tmp_path, account={"codex_plan": True}, cloud=native("astra"))
    router = Router(profile, clock=lambda: T)
    report = payload(short=100, long=81)

    async def read(command, clock):
        return parse_plan(report, clock())

    monkeypatch.setattr("polyinference.scheduler.routing.codex_plan.read_plan", read)
    monitor = PlanMonitor(router)
    await monitor.refresh()
    inputs = dict(bindings=("cloud", "burst"), priority=3, expires=T + timedelta(days=2))
    due = T + timedelta(minutes=13)
    before_reset = router.choose(req(**inputs, target=due))
    assert (before_reset.state, before_reset.binding, before_reset.wake_at) == (
        "wait", "cloud", T + timedelta(minutes=12))
    assert router.choose(req(**inputs, target=T + timedelta(minutes=11))).binding == "burst"
    report = payload(short=100, long=100)
    await monitor.refresh()
    assert router.choose(req(**inputs, target=due)).binding == "burst"
    protected = router.choose(req(**inputs, allow_metered=False, target=due))
    assert (protected.binding, protected.state, protected.wake_at) == ("cloud", "wait", T + timedelta(days=1))
    report = payload(short=13, long=81)
    await monitor.refresh()
    assert router.choose(req(**inputs, target=due)).binding == "cloud"


async def test_subscription_quota_controls_all_aliases_and_expires(tmp_path, monkeypatch):
    at = T
    router = Router(subscription(tmp_path), clock=lambda: at)
    assert {k: n.route.bracket for k, n in router.nodes.items()} == {
        "local": 1, "luna": 1, "cloud": 2, "astra": 3, "terra": 0}
    monitor = PlanMonitor(router)
    command, = monitor.commands
    assert command == ("codex", "app-server")
    report = payload()

    async def read(command, clock):
        return parse_plan(report, clock())

    monkeypatch.setattr("polyinference.scheduler.routing.codex_plan.read_plan", read)
    high = req(priority=3)
    assert router.choose(high).binding == "local"
    await monitor.update(command)
    active = router.plan()
    assert active.choose(high).binding == "astra"
    assert monitor.next_delay() == 48
    assert router.choose(req(binding="terra")).state == "reject"
    assert router.choose(req(bracket=2)).binding == "cloud"
    report = payload(100, 100)
    await monitor.update(command)
    assert active.choose(high).binding == "local"
    choice = router.choose(req(binding="cloud"))
    assert choice.state == "wait" and choice.wake_at == T + timedelta(days=1)
    detail = next(c for c in routes(router, choice) if c["id"] == "cloud")
    assert detail["plan_windows"][0][:2] == [300, 100.0]
    at += timedelta(seconds=65)
    assert router.choose(req(binding="cloud")).reason == "awaiting Codex plan evidence"
    report = payload()
    report["ordinaryUsageAllowed"] = False
    await monitor.update(command)
    assert router.choose(high).binding == "local"
    report = payload()
    report["rateLimitsByLimitId"]["codex"]["secondary"] = None
    await monitor.update(command)
    assert router.choose(high).binding == "astra"
    report = {}
    await monitor.update(command)
    assert router.choose(high).binding == "local"
    assert monitor.next_delay() == 20


@pytest.mark.parametrize("where", ["codex", "response"])
def test_cli_disallow_flag_is_binding_even_when_below_limit(where):
    report = payload()
    source = report["rateLimitsByLimitId"]["codex"] if where == "codex" else report
    source["ordinaryUsageAllowed"] = False
    assert parse_plan(report, T).blocked_until(T) == T + timedelta(seconds=60)


@pytest.mark.parametrize("bad", [True, -1, 101, None, "12", float("nan")])
def test_invalid_quota_data_never_becomes_availability(bad):
    with pytest.raises(ValueError):
        parse_plan(payload(bad), T)


def test_host_reads_plan_without_chat_and_shares_it_across_routes(tmp_path, monkeypatch):
    calls = []

    async def read(command, clock):
        calls.append(command)
        await asyncio.sleep(0.05)
        stamp = clock()
        report = payload(short=100)
        for window in report["rateLimitsByLimitId"]["codex"].values():
            window["resetsAt"] = int(stamp.timestamp()) + 500
        return parse_plan(report, stamp)

    async def generate(client, *args, **kwargs):
        assert client.endpoint.model == "tiny"
        return answer(client, "local response")

    monkeypatch.setattr("polyinference.scheduler.routing.codex_plan.read_plan", read)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr("polyinference.ui_workspace.shutil.which", lambda _: "/bin/true")
    monkeypatch.setattr("polyinference.scheduler.routing.router.which", lambda _: "/fixture/codex")
    cfg = subscription(tmp_path).model_copy(update={"builtin_web_search": False})
    for expected in (1, 2):
        with closing(Workspace(cfg)) as ws:
            assert not ws.host.error
            router = ws.host.dispatcher.router
            assert router.nodes["cloud"].plan
            choices = next(a for a in ws.catalog() if a["id"] == "simple")["fields"][0]["options"]
            assert {o["id"]: o.get("tier") for o in choices} == {
                "local": "Small worker", "luna": "Small worker", "auto": None,
                "cloud": "Solid worker", "astra": "Frontier"}
            message = body(ws, "Check the handover", "high", binding="auto")
            preview = ws.host.call(ws.host.check, message)
            assert [r["id"] for r in preview["routes"] if r["selected"]] == ["local"]
            assert calls == [("codex", "app-server")] * expected
            key = ws.start(message)["id"]
            wait_for(lambda: ws.chat(key)[0]["status"] in {"completed", "failed"})
            assert ws.chat(key)[0]["answer"] == "local response"
        assert router._monitor is None


@pytest.mark.parametrize("blocker", ["cooldown", "window", "subscription"])
@pytest.mark.parametrize("shared_seconds", [5, 86400])
async def test_shared_cap_and_provider_wait_use_the_later_recovery(
        tmp_path, monkeypatch, blocker, shared_seconds):
    monkeypatch.setenv("HOME", str(tmp_path))
    cap = SharedCap(key="shared", seconds=shared_seconds, max_calls=1)
    assert shared_limit(cap, Estimate(10, 0, 0, True, False, False), T, debit=True) is None
    account = {"shared_cap": cap}
    if blocker == "cooldown":
        account.update(cooldown_until=T + timedelta(seconds=10))
        wait = 10
    elif blocker == "window":
        account.update(windows=[dict(seconds=60, limit=1, used=1, observed_at=T)])
        wait = 60
    else:
        account.update(codex_plan=True)
        wait = 720

        async def read(command, clock):
            return parse_plan(payload(short=100), clock())

        monkeypatch.setattr("polyinference.scheduler.routing.codex_plan.read_plan", read)
        # This test controls the plan. The user's CLI installation must not
        # independently change whether the synthetic plan can be selected.
        monkeypatch.setattr("polyinference.scheduler.routing.router.which", lambda _: "/fixture/codex")
    profile = config(tmp_path, account=account, **({"cloud": native("astra")} if blocker == "subscription" else {}))
    kernel = KernelRuntime(prepare_config(profile))
    await kernel.open()
    try:
        router = Router(kernel, clock=lambda: T)
        if blocker == "subscription":
            await PlanMonitor(router).refresh()
        earliest = T + timedelta(seconds=max(wait, shared_seconds))
        options = dict(bindings=("cloud", "burst"), priority=3, expires=T + timedelta(days=2))
        ample = router.choose(req(**options, target=earliest + timedelta(seconds=30)))
        assert (ample.state, ample.binding, ample.wake_at) == ("wait", "cloud", earliest)
        deadline = T + timedelta(minutes=15)
        due = router.choose(req(**options, target=deadline))
        assert due.binding == ("burst" if earliest > deadline else "cloud")
        protected = router.choose(req(**options, target=deadline, allow_metered=False))
        assert (protected.state, protected.binding, protected.wake_at) == ("wait", "cloud", earliest)
        assert not router.ledger.attempts
    finally:
        await kernel.close()


async def test_absent_cli_does_not_authorize_metered_use_even_with_plan_evidence(tmp_path, monkeypatch):
    async def read(command, clock):
        return parse_plan(payload(), clock())

    monkeypatch.setattr("polyinference.scheduler.routing.codex_plan.read_plan", read)
    monkeypatch.setattr("polyinference.scheduler.routing.router.which", lambda _: None)
    cfg = config(tmp_path, account={"codex_plan": True}, cloud=native("astra"))
    kernel = KernelRuntime(prepare_config(cfg))
    await kernel.open()
    try:
        router = Router(kernel, clock=lambda: T)
        await PlanMonitor(router).refresh()
        assert router.nodes["cloud"].plan.allowed and router.nodes["cloud"].unavailable
        request = req(bindings=("cloud", "burst"), allow_metered=False, target=T + timedelta(seconds=10))
        assert router.choose(request).state == "reject"
        assert router.choose(req(priority=3, allow_metered=False)).binding == "workstation"
        assert router.choose(request.model_copy(update={"allow_metered": True})).binding == "burst"
        assert not router.ledger.attempts
    finally:
        await kernel.close()


def test_one_cap_across_independent_workspace_reopens(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    calls = []

    async def generate(client, *args, **kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "good")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    for index in range(2):
        profile = config(tmp_path / str(index), accounts={
            "device": {"shared_cap": {"key": "one-plan", "seconds": 86400, "max_calls": 1}}},
            routes={"local": {"account": "device"}}, builtin_web_search=False)
        with closing(Workspace(profile)) as ws:
            message = body(ws, "Check status")
            result = ws.host.call(ws.host.check, message)
            choice = next(r for r in result["routes"] if r["id"] == "local")
            if index:
                assert choice["state"] == "wait" and "shared account cap" in choice["reason"]
            else:
                key = ws.start(message)["id"]
                wait_for(lambda: ws.chat(key)[0]["status"] == "completed")
    assert calls == ["tiny"]


@pytest.mark.parametrize("send", [True, False])
async def test_two_coordinators_cannot_both_claim_the_last_shared_call(tmp_path, monkeypatch, send):
    monkeypatch.setenv("HOME", str(tmp_path))
    calls = fake_provider(monkeypatch)
    cap = {"key": "team-cap", "seconds": 86400, "max_calls": 1}
    kernels = [KernelRuntime(prepare_config(config(tmp_path / key, account={"shared_cap": cap})))
               for key in ("A", "B")]
    try:
        for kernel in kernels:
            await kernel.open()
        first, second = (Router(kernel) for kernel in kernels)
        io = [V1AgentIO(rt, "simple", "one short fact", {}) for rt in kernels]
        a, b = [req(process_id=agent.process_prefix + "-general-step", binding="cloud") for agent in io]
        grant = first.choose(a)
        other_plan = second.plan()
        other_grant = other_plan.choose(b)
        assert grant.state == other_grant.state == "run"
        first.claim(a, grant)
        assert not other_plan.claim(b, other_grant)
        assert not second.claims and not second.ledger.pending
        assert second.choose(b).state == "wait"
        assert calls == []
        if send:
            io[0].role_aliases = {"general": grant.role_alias}
            assert await io[0].model("general", "answer", "one short fact", "step") == "ready"
        first.settle(a)
        if not send:
            assert await invoke(second, io[1], "step", binding="cloud") == "ready"
        assert len(calls) == 1
        assert second.choose(req(process_id="next", binding="cloud")).state == "wait"
    finally:
        for kernel in kernels:
            await kernel.close()


def test_soft_deadline_has_no_retroactive_cost(tmp_path):
    router = Router(config(tmp_path, account={"cooldown_until": T + timedelta(minutes=1)}), clock=lambda: T)
    choices = {"bindings": ("burst", "cloud"), "expires": T + timedelta(minutes=5)}
    assert router.choose(req(target=T + timedelta(seconds=29), **choices)).binding == "burst"
    late = router.choose(req(target=T - timedelta(seconds=1), **choices))
    assert (late.binding, late.state) == ("cloud", "wait")
    assert router.choose(req(binding="burst", target=T, **choices)).state == "run"


def test_shared_parallel_debits_fail_closed_on_policy_drift_and_reset(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    policy = SharedCap(key="billing-group", seconds=60, max_calls=10, max_tokens=30, max_microusd=12)
    estimate = Estimate(10, 4, 0.4, True, False, False)
    with ThreadPoolExecutor(max_workers=6) as pool:
        charges = list(pool.map(lambda _: shared_limit(policy, estimate, T, debit=True), range(20)))
    assert charges.count(None) == 3
    assert shared_limit(policy, estimate, T) == ("wait", "shared account cap", T + timedelta(minutes=1))
    assert shared_limit(policy.model_copy(update={"max_calls": 40}), estimate, T)[0] == "reject"
    assert shared_limit(policy, estimate._replace(verified=False), T)[0] == "reject"
    assert shared_limit(policy, estimate, T + timedelta(minutes=1), debit=True) is None
    assert shared_limit(policy, estimate, T)[0] == "reject"


async def test_shared_call_limit_only_reads_once_per_pass_and_rechecks_at_claim(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cap = SharedCap(key="daily", seconds=86400, max_calls=1)
    kernel = KernelRuntime(prepare_config(config(tmp_path, account={"shared_cap": cap})))
    await kernel.open()
    try:
        router = Router(kernel, clock=lambda: T)
        requests = [req(process_id=f"p{i}", objective_id=f"o{i}", binding="cloud", input_tokens=i + 100,
                        target=T + timedelta(seconds=100 + i)) for i in range(64)]
        reads = []

        def observed(*args, **kwargs):
            if not kwargs:
                reads.append(args[1].tokens)
            return shared_limit(*args, **kwargs)

        monkeypatch.setattr("polyinference.scheduler.routing.router.shared_limit", observed)
        plan = router.plan(ready=requests)
        decisions = [plan.choose(r) for r in requests]
        assert all(d.state == "run" for d in decisions)
        assert len(reads) == 1
        # Another workspace takes the last call after the projection.
        assert shared_limit(cap, Estimate(10, 0, 0, True, False, False), T, debit=True) is None
        assert not plan.claim(requests[0], decisions[0])
        assert plan.choose(requests[1]).reason == "shared account cap"
        assert len(reads) == 2 and not router.ledger.attempts
    finally:
        await kernel.close()


@pytest.mark.parametrize("small_first", [True, False])
async def test_shared_read_keeps_different_verified_costs_separate(tmp_path, monkeypatch, small_first):
    monkeypatch.setenv("HOME", str(tmp_path))
    cap = SharedCap(key="team", seconds=86400, max_tokens=1200)
    profile = config(tmp_path, account={"shared_cap": cap}, routes={
        "cloud": dict(account="paid", billing="subscription",
                      verified_total_tokens=1000, verification_ref="short"),
        "long": dict(account="paid", pool="gateway", billing="subscription", endpoint={
            "model": "large", "base_url": "https://large.invalid", "inference_location": "cloud"},
            verified_total_tokens=1200, verification_ref="long"),
    })
    assert shared_limit(cap, Estimate(200, 0, 0, True, False, False), T, debit=True) is None
    kernel = KernelRuntime(prepare_config(profile))
    await kernel.open()
    try:
        plan = Router(kernel, clock=lambda: T).plan()
        names = ("cloud", "long") if small_first else ("long", "cloud")
        results = {name: plan.choose(req(process_id=name, binding=name)) for name in names}
        assert results["cloud"].state == "run"
        assert (results["long"].state, results["long"].reason) == ("wait", "shared account cap")
    finally:
        await kernel.close()


def test_shared_preview_is_read_only_and_rejects_an_unknown_price_bound(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    policy = SharedCap(key="daily", seconds=60, max_microusd=10)
    unknown = Estimate(0, 0, 1, False, False, False)
    assert shared_limit(policy, unknown, T)[0] == "reject"
    free = Estimate(0, 0, 0, False, False, False)
    assert shared_limit(policy, free, T) is None
    assert not list(tmp_path.rglob("*.sqlite"))


def test_abandoned_shared_hold_expires_without_refunding_a_debit(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    policy = SharedCap(key="one", seconds=60, max_calls=1, max_tokens=15, max_microusd=6)
    estimate = Estimate(15, 6, 0.4, True, False, False)
    assert shared_limit(policy, estimate, T, hold="abandoned") is None
    assert shared_limit(policy, estimate, T)[1] == "shared account reservation"
    assert shared_limit(policy.model_copy(update={"max_calls": 2}), estimate, T)[0] == "reject"
    later = T + timedelta(seconds=31)
    assert shared_limit(policy, estimate, later, hold="new") is None
    assert shared_limit(policy, estimate, later, debit=True, hold="abandoned")[0] == "wait"
    assert shared_limit(policy, estimate, later, debit=True, hold="new") is None
    # Repeated release of either stale local claim is harmless.
    for name in ("new", "abandoned", "new"):
        assert shared_limit(policy, estimate, later, release=True, hold=name) is None
        assert shared_limit(policy, estimate, later, debit=True, hold=name)[1] == "shared account cap"
    assert shared_limit(policy, estimate, T + timedelta(minutes=1)) is None


@pytest.mark.parametrize("calls_allowed", [1, 2])
async def test_shared_cap_debits_every_transport_retry(tmp_path, monkeypatch, calls_allowed):
    monkeypatch.setenv("HOME", str(tmp_path))
    calls = fake_provider(monkeypatch, failure=ProviderError("outage", category="service_unavailable"))
    cap = SharedCap(key="retry", seconds=86400, max_calls=calls_allowed)
    kernel = KernelRuntime(prepare_config(config(tmp_path, account={"shared_cap": cap},
                                                 model_call_retries=1, model_retry_delay_ms=0)))
    try:
        await kernel.open()
        router = Router(kernel)
        io = V1AgentIO(kernel, "simple", "one short fact", {})
        if calls_allowed == 1:
            with pytest.raises(RuntimeError, match="shared account cap"):
                await invoke(router, io, "first", binding="cloud")
        else:
            assert await invoke(router, io, "first", binding="cloud") == "ready"
        assert len(calls) == calls_allowed and not router._shared_holds
        assert router.choose(req(process_id="next", binding="cloud")).reason == "shared account cap"
    finally:
        await kernel.close()


def test_shared_cap_contention_keeps_preview_nonblocking_and_debits_bounded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    policy = SharedCap(key="plan", seconds=60, max_calls=2)
    estimate = Estimate(10, 3, 0.3, True, False, False)
    assert shared_limit(policy, estimate, T, debit=True) is None
    with closing(sqlite3.connect(next(tmp_path.rglob("*.sqlite")))) as writer:
        writer.execute("BEGIN EXCLUSIVE")
        busy = ("wait", "shared account ledger unavailable", T + timedelta(milliseconds=250))
        assert shared_limit(policy, estimate, T) == busy
        assert shared_limit(policy, estimate, T, debit=True) == busy
        with ThreadPoolExecutor(max_workers=1) as pool:
            entered = Event()

            def submit():
                entered.set()
                return shared_limit(policy, estimate, T, debit=True)

            second = pool.submit(submit)
            assert entered.wait(2)
            assert not second.done()
            writer.rollback()
            assert second.result(timeout=2) is None
    assert shared_limit(policy, estimate, T, debit=True)[1] == "shared account cap"


@pytest.mark.parametrize("cross_reset", [True, False])
async def test_shared_debit_cannot_extend_send_window_or_cross_reset(tmp_path, monkeypatch, cross_reset):
    monkeypatch.setenv("HOME", str(tmp_path))
    calls = fake_provider(monkeypatch)
    policy = SharedCap(key="plan", seconds=3600, max_calls=1)
    rt = KernelRuntime(prepare_config(config(tmp_path, account={"shared_cap": policy})))
    clock = (now() - timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)

    def delayed(policy, estimate, at, *, debit=False, **kwargs):
        nonlocal clock
        result = shared_limit(policy, estimate, at, debit=debit, **kwargs)
        if debit:
            clock += timedelta(hours=1) if cross_reset else timedelta(seconds=12)
        return result

    monkeypatch.setattr("polyinference.scheduler.routing.router.shared_limit", delayed)
    try:
        await rt.open()
        router = Router(rt, clock=lambda: clock)
        io = V1AgentIO(rt, "simple", "one short fact", {})
        reason = "period changed" if cross_reset else "window closed"
        with pytest.raises(RuntimeError, match=reason):
            await invoke(router, io, "first", binding="cloud",
                         cutoff=None if cross_reset else clock + timedelta(seconds=10))
        assert not calls
    finally:
        await rt.close()


def test_shared_cap_survives_independent_process_crashes_and_parallel_debits(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    policy = SharedCap(key="plan-a", seconds=60, max_calls=2, max_tokens=20, max_microusd=6)
    estimate = Estimate(10, 3, 0.3, True, False, False)
    # The children die immediately after the debit, before any application
    # result, settlement or workspace shutdown can run.
    script = """
import os, sys
from datetime import datetime
from polyinference.scheduler.routing.contracts import SharedCap
from polyinference.scheduler.routing.ledger import Estimate
from polyinference.scheduler.routing.shared import shared_limit
policy = SharedCap.model_validate_json(sys.argv[1])
estimate = Estimate(10, 3, 0.3, True, False, False)
at = datetime.fromisoformat(sys.argv[2])
sys.stdout.write('ready\\n')
sys.stdout.flush()
sys.stdin.readline()
blocked = shared_limit(policy, estimate, at, debit=True)
os._exit(77 if not blocked else 78)
"""
    children = [subprocess.Popen([sys.executable, "-c", script, policy.model_dump_json(), T.isoformat()],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) for _ in range(4)]
    try:
        for child in children:
            assert child.stdout.readline().strip() == "ready"
        for child in children:
            child.stdin.close()
        assert sorted(child.wait(timeout=15) for child in children) == [77, 77, 78, 78]
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)
            child.stdout.close()
    assert shared_limit(policy, estimate, T)[0:2] == ("wait", "shared account cap")
    assert shared_limit(policy, estimate, T + timedelta(seconds=60), debit=True) is None


async def test_sustained_top_traffic_yields_one_checkpoint_to_ordinary_work(settings):
    calls = []

    async def run(task, *_):
        calls.append(task)
        await asyncio.sleep(0)
        return task

    rows = [host("ordinary", preferences={"priority": "low"})]
    peers = ["fast" + str(i) for i in range(24)]
    rows += [host(name, preferences={"priority": "top"}) for name in peers]
    async with open_managed_batch(settings.model_copy(update={"max_workers": 1}), rows,
                                  programs={"copy": HostProgram("v1", run)}) as batch:
        await asyncio.wait_for(batch.wait(), 15)
    assert calls.index("ordinary") == 8
    assert [v for v in calls if v != "ordinary"] == peers


@pytest.mark.parametrize("timing", ["release", "step", "both"])
@pytest.mark.parametrize(("urgent_binding", "lanes", "tight", "first"), [
    ("local", 1, False, "urgent"),
    ("cloud", 1, False, "load"),
    ("local", 2, False, "load"),
    ("local", 1, True, "load"),
])
async def test_protect_imminent_top_without_stalling_independent_capacity(
    settings, monkeypatch, urgent_binding, lanes, tight, first, timing,
):
    calls = []

    async def generate(client, messages, *args, **kwargs):
        calls.append("urgent" if "private urgent" in str(messages) else "load")
        return reply(client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    profile = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 2,
        "local": {**settings.local.model_dump(), "max_inflight": lanes},
        "routes": {"local": {"estimated_seconds": 30}},
    })
    start = now() + timedelta(seconds=2)
    prefs = {"priority": "high"}
    if tight:
        prefs["target_at"] = (start + timedelta(seconds=29)).isoformat()
    scheduled = {"priority": "top"}
    if timing != "step":
        release = start if timing == "release" else start - timedelta(seconds=1)
        scheduled["release_at"] = release.isoformat()
    steps = {} if timing == "release" else {"decide-0": {"not_before": start.isoformat()}}
    rows = [simple("load", binding="local", preferences=prefs),
            simple("urgent", binding=urgent_binding, preferences=scheduled, step_preferences=steps)]
    async with open_managed_batch(profile, rows) as batch:
        results = await asyncio.wait_for(batch.wait(), 10)
    assert [r["status"] for r in results] == ["completed", "completed"]
    assert sorted(calls) == ["load", "urgent"]
    assert calls[0] == first


@pytest.mark.parametrize(("gap", "busy", "urgent_goal", "ordinary_goal", "alternative", "age", "hold"), [
    (26, 30, 58, 240, None, 0, True),     # 56 if kept free vs 60 with the ordinary grant
    (26, 30, 56, 240, None, 0, True),
    (26, 30, 60, 240, None, 0, False),    # both orders fit
    (15.01, 20, 40, 90, None, 0, False),  # exact deadline despite fractional release
    (26, 30, 55, 240, None, 0, False),    # no order meets the target
    (26, 30, 58, 80, None, 0, False),     # keep the ordinary target viable
    (26, 30, 58, 240, 2, 0, False),       # spare timely local lane
    (26, 30, 58, 240, 70, 0, True),       # spare lane cannot meet the Top target
    (14, 30, 46, 240, 70, 0, True),       # keep that lane as the release draws near
    (14, 30, 46, 240, 2, 0, False),
    (14, 30, 42, 240, None, 0, True),     # still protect an imminent late Top
    (14, 30, 80, 240, None, 0, True),
    (26, 30, 58, 240, None, 120, False),  # earned service
    (26, 30, None, 240, None, 0, False),
    (26, 12, 58, 240, None, 0, False),
    (61, 70, 135, 240, None, 0, False),   # distant release, no minute-long idle
    (14, 30, None, 240, None, 0, True),   # ordinary imminent Top protection
])
def test_only_extend_top_protection_for_a_preventable_miss(
    tmp_path, gap, busy, urgent_goal, ordinary_goal, alternative, age, hold,
):
    from types import SimpleNamespace

    from polyinference.scheduler.dispatch import Dispatcher

    def after(seconds):
        return T + timedelta(seconds=seconds) if seconds is not None else None

    routes = {"local": {"estimated_seconds": busy}}
    if alternative:
        routes["spare"] = {"endpoint": {"model": "backup", "inference_location": "local",
                                        "base_url": "https://spare.invalid"},
                           "account": "lab", "pool": "other", "estimated_seconds": alternative}
    local = {"model": "tiny", "inference_location": "local", "max_inflight": 1}
    router = Router(config(tmp_path, local=local, routes=routes), clock=lambda: T)
    ordinary = req(binding="local")
    urgent = req(objective_id="next", process_id="next-step", start=after(gap), target=after(urgent_goal),
                 priority=4, scheduled=True, bindings=["local", "spare"] if alternative else ["local"])
    plan = router.plan(future=(urgent,))
    decision = plan.choose(ordinary)
    gate = SimpleNamespace(draining=False, parking=SimpleNamespace(occupied=lambda: 0),
                           runtime=SimpleNamespace(config=SimpleNamespace(max_workers=2)))
    job = SimpleNamespace(id=ordinary.objective_id, level=2, window=lambda _: (None, after(ordinary_goal)))
    ticket = SimpleNamespace(job=job, earned=lambda _: age, step="one", deadline=after(300), replay=False)
    protected = Dispatcher._protect_top(gate, ticket, decision, plan, T, [(urgent.start, 1, urgent)])
    assert protected == (urgent.start if hold else None)
    assert not router.ledger.snapshot()


async def test_slot_guard_estimates_include_top_service_and_cancel_releases_the_lane(settings, monkeypatch):
    calls = []

    async def generate(client, messages, *args, **kwargs):
        calls.append("urgent" if "private urgent" in str(messages) else "draft")
        return reply(client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    profile = RoutingConfig.model_validate({
        **settings.model_dump(), "routes": {"local": {"estimated_seconds": 30}}})
    at = now()
    start = at + timedelta(seconds=26)
    urgent = {"priority": "top", "release_at": start.isoformat(),
              "target_at": (at + timedelta(seconds=58)).isoformat()}
    rows = [simple("draft", binding="local", preferences={"priority": "mid",
                                                         "target_at": (at + timedelta(seconds=240)).isoformat()}),
            simple("urgent", binding="local", preferences=urgent)]
    async with open_managed_batch(profile, rows) as batch:
        try:
            async with asyncio.timeout(8):
                while True:
                    first, _ = batch.status()["objectives"]
                    if (process := first.get("process")) and process.get("estimated_start"):
                        break
                    await asyncio.sleep(0.025)
            assert not calls
            assert process["next_event"] == start.isoformat()
            assert process["estimated_start"] == (start + timedelta(seconds=30)).isoformat()
            assert process["estimated_finish"] == (start + timedelta(seconds=60)).isoformat()
            assert process["protected_for"] == "urgent"
            assert "Waiting for scheduled Top task urgent to start" in first["status_line"]
            assert start.astimezone().strftime("%H:%M:%S %Z") in first["status_line"]
            assert "private" not in first["status_line"]
        finally:
            batch.control("urgent", "cancel")
        results = await asyncio.wait_for(batch.wait(), 8)
        assert [row["status"] for row in results] == ["completed", "cancelled"]
        assert calls == ["draft"]


def test_status_bounds_and_prioritizes_unfinished_prerequisites():
    data = {"status": "queued", "blocker": "dependency", "depends_on": ["one", "two", "three", "four"],
            "dependency_revisions": {"one": 1, "two": 1, "three": 2, "four": 1}}
    peers = {name: {"input_revision": 1, "status": "completed", "answer": "private"}
             for name in data["depends_on"]}
    peers["four"]["status"] = "running"
    line = _status_line(data, peers)
    assert "three (revision 2, revision mismatch)" in line
    assert "four (revision 1, running)" in line and "2 more" in line
    assert "one (" not in line and "private" not in line
    data["depends_on"] = ["four"]
    line = _status_line(data, peers)
    assert line.count("four") == 1 and "waiting for four (revision 1, running)" in line
    peers["four"]["status"] = "completed"
    line = _status_line(data, peers)
    assert "waiting for four" not in line and "four (revision 1, completed)" in line


def test_batch_status_distinguishes_prior_calls_and_scheduled_eligibility(monkeypatch):
    monkeypatch.setattr("polyinference.scheduler.batch.operator.now", lambda: T)
    row = {"status": "queued", "priority": "top", "sent": False, "blocker": "scheduled",
           "release_at": (T + timedelta(seconds=22, microseconds=231)).isoformat()}
    line = _status_line(row)
    local = (T + timedelta(seconds=22)).astimezone().strftime("%H:%M:%S %Z")
    assert "waiting until " + local in line and "pause safely" in line
    assert "earliest start" in line and "resumes automatically" in line
    held = dict(row, paused=True, status="paused", blocker="paused", input_revision=2)
    assert local in _status_line(held) and "resume" in _status_line(held)
    held.update(release_at=T.isoformat())
    assert "resume to rejoin the queue now" in _status_line(held)
    assert "input revision 2" in _status_line(held) and "automatically" not in _status_line(held)
    closed = dict(held, variant="simple", sent=False, stop_sending_at=T.isoformat())
    assert "send window" in _status_line(closed) and "resume" not in _status_line(closed)
    assert "send window" not in _status_line(dict(closed, variant="host"))
    held.update(cutoff=(T - timedelta(seconds=1)).isoformat())
    assert "resume" not in _status_line(held)
    assert "time limit" in _status_line(held)
    assert "No model call recorded yet" in _status_line({"status": "claimed"})
    row.update(blocker="dependency", depends_on=["load"])
    assert "waiting for load" in _status_line(row)
    row.update(status="waiting", priority="high", sent=True, blocker=None,
               inference={"attempts": 1, "in_flight": 0},
               process={"reason": "physical pool busy", "position": 1,
                        "estimated_finish": (T + timedelta(days=1)).isoformat()})
    line = _status_line(row)
    assert "Earlier submission confirmed" in line and "position 1" in line
    expected = (T + timedelta(days=1)).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    assert "estimated step finish " + expected in line
    assert "final answer time unknown" in line and "no model call currently recorded" in line
    row.update(status="running", process=None, inference={"attempts": 2, "in_flight": 1})
    assert "Waiting for a result" in _status_line(row)
    assert "can't confirm yet that the model received this request" in _status_line(row)
    assert "No need to resend" in _status_line(row)
    assert "Earlier submission confirmed for this task" in _status_line(row)
    assert "Current request is a retry" not in _status_line(row)
    row["inference"].update(retries=1, in_flight_retries=0)
    assert "Current request is a new model step" in _status_line(row)
    row["inference"].update(in_flight=2, in_flight_retries=1)
    assert "Current request is" not in _status_line(row)
    assert "No need to resend" not in _status_line(dict(row, status="reconciliation"))
    row.update(sent=None, process={"estimated_finish": T.isoformat()},
               inference={"attempts": 2, "in_flight": 1, "retries": 1})
    line = _status_line(row)
    assert "1 retry" in line and "taking longer than estimated" in line
    assert "estimated step finish" not in line and "can't confirm yet that the model received this request" in line


async def test_batch_status_shows_waiting_model_and_one_consistent_handoff(settings, monkeypatch):
    started = asyncio.Event()
    release = asyncio.Event()

    async def generate(client, *_args, **_kwargs):
        started.set()
        await release.wait()
        return reply(client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    profile = RoutingConfig.model_validate({
        **settings.model_dump(), "routes": {"local": {"estimated_seconds": 30}},
    })
    rows = [simple("load", binding="local", preferences={"priority": "high"}),
            simple("urgent", binding="local", preferences={"priority": "mid"})]
    async with open_managed_batch(profile, rows) as batch:
        try:
            await asyncio.wait_for(started.wait(), 3)
            async with asyncio.timeout(4):
                while True:
                    busy, queued = batch.status()["objectives"]
                    if (queued.get("process") or {}).get("reason") == "physical pool busy":
                        break
                    await asyncio.sleep(0.02)
            assert busy["sent"] is busy["process"]["sent"] is None
            assert queued["sent"] is queued["process"]["sent"] is False
            assert "local" in busy["status_line"] and "near" in busy["status_line"]
            assert "can't confirm yet that the model received this request" in busy["status_line"]
            assert "No need to resend" in busy["status_line"]
            assert "local" in queued["status_line"] and "near" in queued["status_line"]
            assert "Not sent" in queued["status_line"] and "position 1 among waiting steps" in queued["status_line"]
            assert "estimated step finish" in queued["status_line"]
            assert "automatically" in queued["status_line"]
            assert "private" not in queued["status_line"] and "//" not in queued["status_line"]
        finally:
            release.set()
        await asyncio.wait_for(batch.wait(), 6)
        for row in batch.status()["objectives"]:
            assert row["sent"] and row["status_line"].startswith("Completed")


def test_planning_shares_only_immutable_route_evidence_after_each_jobs_checks(tmp_path):
    window = dict(seconds=60, limit=1, reserve=1)
    router = Router(config(tmp_path, account=dict(windows=[window])), clock=lambda: T)
    later = T + timedelta(seconds=11)
    future = req(objective_id="owner", process_id="later", binding="cloud",
                 scheduled=True, priority=3, start=later)
    plan = router.plan(future=(future,))
    first = req(process_id="small", binding="cloud", input_tokens=10)
    plan.choose(first)

    def cloud(request):
        return next(o for o in plan._options(request)[1] if o.node.name == "cloud")

    small = cloud(first)
    large = cloud(req(process_id="large", binding="cloud", input_tokens=110))
    assert small.candidate.reason == "scheduled quota reserve"
    assert large.attempt.tokens == small.attempt.tokens + 100
    assert small is not large and small.candidate is large.candidate
    assert cloud(req(objective_id="owner", binding="cloud")).candidate.state == "run"
    assert cloud(req(scheduled=True, priority=3, binding="cloud")).candidate.state == "run"
    assert cloud(req(binding="cloud", max_tokens=3, input_tokens=110)).candidate.state == "reject"
    assert cloud(req(binding="cloud", classification="restricted")).candidate.state == "reject"
    scheduled = cloud(req(binding="cloud", start=later + timedelta(seconds=2)))
    assert scheduled.candidate.wake_at == later + timedelta(seconds=2)
    assert small.candidate.wake_at == later
    assert router.plan().choose(first).state == "run"


def test_planning_preserves_price_speed_and_output_bounds_at_each_size(tmp_path):
    cfg = config(tmp_path)
    cfg.routes["burst"] = cfg.routes["burst"].model_copy(update={"tokens_per_second": 10})
    router = Router(cfg, clock=lambda: T)
    plan = router.plan()
    for size, cap in ((10, 60), (20, 50), (20, 70), (10, 100)):
        job = req(process_id=f"p{size}-{cap}", binding="burst", input_tokens=size, output_tokens=cap)
        result = plan.choose(job)
        option = next(c for c in result.candidates if c.binding == "burst")
        assert option.output_tokens == cap and option.estimated_microusd == 2 * (size + cap)
        assert option.estimated_seconds == cfg.routes["burst"].estimated_seconds + (size + cap) / 10
        assert result == router.choose(job)
