"""End-to-end scheduling against an isolated workspace with deterministic transports."""

import asyncio
import json
import threading
from datetime import timedelta
from time import monotonic, sleep
from uuid import uuid4

import pytest

from polyinference.config import Endpoint, RuntimeConfig
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference, IncompleteGeneration, ProviderError
from polyinference.runtime.model_retries import ModelRetries
from polyinference.scheduler.__main__ import serve
from polyinference.scheduler.observations import routes
from polyinference.scheduler.routing import Router, RouteRequest, RoutingConfig
from polyinference.scheduler.routing.ledger import Attempt
from polyinference.scheduler.timing import parse_time
from polyinference.ui_workspace import Workspace
from polyinference.ui_workspace_store import WorkspaceRequestError


@pytest.fixture
def settings(tmp_path):
    return RuntimeConfig(
        repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=Endpoint(model="near", inference_location="local", max_inflight=1),
        cloud=Endpoint(model="far", inference_location="cloud", max_inflight=1),
        role_bindings={"general": "local", "local": "local", "cloud": "cloud"},
        prepare_repository=False, max_workers=1, model_call_retries=0, builtin_web_search=False,
    )


def wait_for(predicate, timeout=8):
    until = monotonic() + timeout
    while monotonic() < until:
        result = predicate()
        if result:
            return result
        sleep(0.01)
    raise AssertionError("Timed out waiting for workspace state")


def body(ws, text, priority="auto", *, binding="local", **schedule):
    return dict(id=uuid4().hex, text=text, api_version=2, state_root_id=ws.host.store.root_id,
                agent="simple", models={"general": binding}, expected_admission_revision=0,
                scheduling={"priority": priority, **schedule}, action="send")


def control(ws, id, action, **changes):
    item = next(row for row in ws.host.call(ws.host.monitor)["items"] if row["id"] == id)
    return ws.host.call(ws.host.control, dict(state_root_id=ws.host.store.root_id, id=id,
                                              revision=item["revision"], action=action, **changes))


def answer(client, text):
    return {"text": json.dumps({"final": text}), "model": client.endpoint.model, "usage": {"total_tokens": 5}}


def test_workspace_coordinator_skips_settled_effects_only_for_queue_polling(settings):
    ws = Workspace(settings)
    try:
        def inspect():
            host = ws.host
            records = host.runtime.records
            scan = records.scan
            seen = []

            def counted(prefix):
                seen.append(prefix)
                return scan(prefix)

            records.scan = counted
            try:
                assert not host.dispatcher.recovery.barrier()
                assert "effect/" not in seen
                assert not host.runtime.dispatch_blocked()
                assert "effect/" in seen
            finally:
                records.scan = scan

        ws.host.call(inspect)
    finally:
        ws.close()


def _check_workspace_guard(ws):
    def inspect():
        runtime = ws.host.runtime
        assert not runtime.records.get("runtime/managed")
        with pytest.raises(ValueError, match="activation"):
            runtime.processes.start("outside", lambda: None)

    ws.host.call(inspect)


def test_workspace_os_requires_a_current_activation_without_claiming_direct_state(settings):
    ws = Workspace(settings)
    try:
        assert not ws.host.error
        _check_workspace_guard(ws)
    finally:
        ws.close()


@pytest.mark.parametrize("stage", ["kernel", "dispatcher"])
def test_failed_workspace_startup_keeps_the_kernel_closed_to_new_processes(settings, monkeypatch, stage):
    def fail(*args, **kwargs):
        raise RuntimeError("injected startup failure")

    if stage == "kernel":
        async def fail_open(*args, **kwargs):
            await asyncio.sleep(0)
            fail()

        monkeypatch.setattr("polyinference.runtime.kernel.KernelRuntime.open", fail_open)
    else:
        monkeypatch.setattr("polyinference.scheduler.workspace.Dispatcher", fail)
    ws = Workspace(settings)
    try:
        assert "journal unavailable" in ws.host.error
        _check_workspace_guard(ws)
    finally:
        ws.close()


@pytest.mark.parametrize("binding,worker", [("auto", "near"), ("desk", "extra"), ("local", "near")])
def test_research_tool_uses_a_registered_owner_before_model_selection(settings, monkeypatch, binding, worker):
    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "routes": {"desk": {"endpoint": {"model": "extra", "base_url": "http://second.invalid/v1",
                                         "inference_location": "local"}, "account": "lab", "pool": "desk-2",
                             "estimated_seconds": 10}},
        "accounts": {"lab": {}},
    })
    calls = []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            reply = '{"questions":["CANAL"]}'
        else:
            assert "five vouchers" in str(messages)
            reply = "five vouchers, see ferry.txt"
        return {"text": reply, "model": client.endpoint.model, "usage": {"total_tokens": 10}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(config)
    try:
        row = dict(body(ws, "CANAL November handout"), agent="research", models={"local": binding, "cloud": "auto"},
                   documents={"canal.txt": "CANAL has four benches.", "ferry.txt": "CANAL costs five vouchers."})
        key = ws.start(row)["id"]
        wait_for(lambda: ws.chat(key)[0]["status"] in {"completed", "failed"})
        assert ws.chat(key)[0]["answer"] == "five vouchers, see ferry.txt", ws.chat(key)
        assert calls == ["far", worker, "far"]
        assert len(ws.inspect(key)["processes"]) == 4
    finally:
        ws.close()


def test_auto_research_can_extract_and_cite_a_brokered_observation(settings, monkeypatch, mcp_extra):
    from test_builtin_web_search import search_peer

    peer = search_peer()
    peer.install(monkeypatch)
    calls = []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            reply = '{"questions":["zip strict"]}'
        else:
            assert "PEP 618" in str(messages)
            reply = "PEP 618"
        return {"text": reply, "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings.model_copy(update={"builtin_web_search": True, "web_search_provider": "exa"}))
    try:
        row = dict(body(ws, "Find the PEP"), agent="research", models={"local": "auto", "cloud": "auto"},
                   public_search=True)
        key = ws.start(row)["id"]
        wait_for(lambda: ws.chat(key)[0]["status"] in {"completed", "failed"})
        assert ws.chat(key)[0]["answer"] == "PEP 618"
        assert calls == ["far", "near", "far"]
        assert peer.methods().count("tools/call") == 1
    finally:
        ws.close()


@pytest.mark.parametrize("account", [True, False])
def test_wait_estimates_follow_the_slot_never_the_expiry(settings, monkeypatch, account):
    hold, started = threading.Event(), threading.Event()

    async def generate(client, *_args, **_kwargs):
        started.set()
        assert await asyncio.to_thread(hold.wait, 10)
        return answer(client, "Done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 3,
        "accounts": {"study": {"max_inflight": 1} if account else {}},
        "routes": {"local": {"estimated_seconds": 25, "account": "study"}},
    })
    ws = Workspace(config)
    try:
        a = ws.start(body(ws, "first"))["id"]
        assert started.wait(5)
        b = ws.start(body(ws, "second", "top", target_at=(now() - timedelta(seconds=1)).isoformat()))["id"]
        c = ws.start(body(ws, "third", "high", target_at=(now() + timedelta(seconds=35)).isoformat()))["id"]
        d = ws.start(body(ws, "too late", "low", expires_at=(now() + timedelta(seconds=20)).isoformat()))["id"]
        wait_for(lambda: ws.chat(d)[0]["scheduling"]["position"] == 3)
        rows = {row["id"]: row for row in ws.host.call(ws.host.monitor)["items"]}
        assert rows[a]["reserved_tokens"] == rows[a]["tokens"] > 0
        assert parse_time(rows[a]["oldest_handoff_at"]) >= parse_time(rows[a]["created_at"])
        assert "oldest_handoff_at" not in rows[b]
        assert "model_receipt_seconds" not in rows[a]
        assert rows[a]["reported_tokens"] is rows[a]["unreported_token_estimate"] is None
        assert rows[b]["reserved_tokens"] == rows[b]["reported_tokens"] == 0
        assert rows[b]["reason"] == ("account concurrency" if account else "physical pool busy")
        assert not any(rows[key]["next_event"] for key in (a, b, c, d))
        assert rows[b]["estimated_start"] == rows[a]["estimated_finish"]
        assert rows[b]["target_state"] == "Overdue"
        assert rows[c]["target_state"] == "At risk"
        assert rows[c]["estimated_start"] == rows[b]["estimated_finish"]
        assert parse_time(rows[b]["estimated_finish"]) - parse_time(rows[b]["estimated_start"]) == timedelta(seconds=25)
        assert rows[d]["estimated_start"] is rows[d]["estimated_finish"] is None
        ws.host.call(lambda: setattr(ws.host.dispatcher, "clock", lambda: now() + timedelta(seconds=26)))
        assert ws.chat(b)[0]["scheduling"]["estimated_start"] is None
        assert ws.chat(a)[0]["scheduling"]["estimated_finish"] is None
        ws.host.call(lambda: setattr(ws.host.dispatcher, "clock", now))
        hold.set()
        wait_for(lambda: all(ws.chat(key)[0]["answer"] for key in (a, b, c, d)))
        for row in ws.host.call(ws.host.monitor)["items"]:
            assert row["reported_tokens"] == row["tokens"] == 5
            assert "oldest_handoff_at" not in row
            assert 0 <= row["model_receipt_seconds"] <= row["age_seconds"]
            assert row["reserved_tokens"] == 0 and row["unreported_token_estimate"] is None
    finally:
        hold.set()
        ws.close()


def test_agent_list_bounds_a_full_calendar_and_keeps_ordinary_followups():
    from polyinference.scheduler.controls import MAX_SCHEDULED, MAX_WAITING, WorkspaceControls

    base = now() + timedelta(days=1)
    calendar = [{"id": str(i), "status": "queued",
                 "scheduling": {"release_at": (base + timedelta(minutes=i)).isoformat()}}
                for i in reversed(range(MAX_SCHEDULED))]
    normal = [{"id": "normal", "status": "queued"}]
    visible = WorkspaceControls.waiting_window(calendar + normal)
    assert len(visible) == MAX_WAITING
    assert visible["normal"]["status"] == "queued"
    assert visible["0"] == {"status": "scheduled", "release_at": base.isoformat()}
    assert str(MAX_SCHEDULED - 1) not in visible
    assert calendar[-1]["status"] == "queued"


def test_secondary_local_monitor_uses_the_actual_bound_and_location(settings, monkeypatch):
    async def generate(client, *_args, **_kwargs):
        return answer(client, client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "accounts": {"lab": {}},
        "routes": {"desk": dict(endpoint={"model": "wide", "inference_location": "local",
                                        "base_url": "http://127.0.0.1:1", "max_inflight": 2},
                               account="lab", pool="second")},
    })
    ws = Workspace(config)
    try:
        key = ws.start(body(ws, "pinned", binding="desk"))["id"]
        wait_for(lambda: ws.chat(key)[0]["answer"] == "wide")
        for report in (ws.inspect_os(), ws.inspect(key)):
            lane = next(row for row in report["lanes"] if row["name"] == "desk")
            assert lane["token_limit"] == config.local_token_limits.context_tokens * 2
            assert lane["token_limit_owner"] == "os_local_pair"
            assert lane["location"] == "local" and lane["model"] == "wide"
    finally:
        ws.close()


def test_route_windows_keep_decision_time_and_separate_first_expiry_from_fit(settings):
    at = parse_time("2026-12-25T09:15:00Z")
    observed = at - timedelta(seconds=30)
    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "routes": {"cloud": dict(account="private", output_tokens=64, verified_total_tokens=100,
                                 verification_ref="private-proof")},
        "accounts": {"private": {"windows": [
            dict(seconds=180, unit="tokens", limit=100, observed_at=observed, used=70),
            dict(seconds=3600, anchor=at, reserve=1, limit=5),
            dict(calendar="month", anchor="2026-01-31T00:00:00Z", limit=400, observed_at=observed, used=3),
        ]}},
    })
    router = Router(config, clock=lambda: at)
    for age, tokens in [(130, 25), (90, 45)]:
        start = at - timedelta(seconds=age)
        router.ledger.attempts[str(age)] = Attempt(
            operation_id=str(age), process_id="past", objective_id="past", background=False,
            binding="cloud", pool="cloud", account="private", tokens=tokens, verified=True, cost=0, rate=0,
            at=start, finished=start + timedelta(seconds=1), success=True, reported_tokens=True)
    request = RouteRequest(process_id="p", objective_id="o", role="general", phase="decide-0", binding="cloud")
    later = request.model_copy(update={"objective_id": "other", "process_id": "q", "scheduled": True,
                                       "priority": 3, "start": at + timedelta(seconds=120)})
    decision = router.choose(request, future=[later])
    router.clock = lambda: at + timedelta(days=10)
    router.ledger.attempts.clear()
    route = next(row for row in routes(router, decision) if row["id"] == "cloud")
    assert parse_time(route["evaluated_at"]) == at
    assert parse_time(route["wake_at"]) == at + timedelta(seconds=90)
    rolling, fixed, monthly = route["windows"]
    assert rolling["kind"] == "rolling" and rolling["next_reset"] is None
    assert rolling["remaining"] == 30 and rolling["expiring"] == 25 and not rolling["estimated"]
    assert parse_time(rolling["next_expiry"]) == at + timedelta(seconds=50)
    assert fixed["kind"] == "fixed" and fixed["remaining"] == 4 and fixed["protected"] == 1
    assert parse_time(fixed["next_reset"]) == at + timedelta(hours=1)
    assert monthly["kind"] == "calendar" and monthly["remaining"] == 397
    assert parse_time(monthly["next_reset"]) == parse_time("2026-12-31T00:00:00Z")
    assert "private" not in json.dumps(route) and "observed_at" not in json.dumps(route)


@pytest.mark.parametrize("case", ["unsettled", "stale", "future", "expires_before_credit"])
def test_monitor_hides_unreliable_rolling_expiry(settings, case):
    at = now()
    policy = dict(seconds=180, limit=1, used=1, observed_at=at)
    account = dict(windows=[policy], unknown_allowance=1)
    if case == "future":
        policy["observed_at"] += timedelta(seconds=10)
    elif case == "unsettled":
        policy["used"] = 0
    else:
        account["known_until"] = at if case == "stale" else at + timedelta(seconds=90)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "routes": {"cloud": {"account": "lab"}}, "accounts": {"lab": account},
    })
    router = Router(config, clock=lambda: at)
    if case == "unsettled":
        router.ledger.pending["prior"] = Attempt(
            operation_id="", process_id="prior", objective_id="prior", background=False,
            binding="cloud", pool="cloud", account="lab", tokens=50, verified=True, cost=0, rate=0, at=at)
    decision = router.choose(RouteRequest(process_id="p", objective_id="o", role="general",
                                          phase="decide-0", binding="cloud"))
    route = next(row for row in routes(router, decision) if row["id"] == "cloud")
    window, = route["windows"]
    assert route["quota_known"] == (case not in {"stale", "future"})
    assert window["remaining"] == (None if case in {"stale", "future"} else 0)
    assert window["next_reset"] is None and "next_expiry" not in window


def test_preview_bounds_follow_activation_and_catch_up(settings):
    ws = Workspace(settings)
    try:
        start = now() + timedelta(days=2)
        hard = start + timedelta(milliseconds=settings.limits.max_wall_time_ms)
        for expiry in (None, start + timedelta(minutes=5), hard + timedelta(days=1)):
            data = body(ws, "next", "high", release_at=start.isoformat(),
                        expires_at=expiry.isoformat() if expiry else None)
            preview = ws.host.call(ws.host.check, data)
            assert parse_time(preview["window"]["expires_at"]) == min(hard, expiry or hard)
            assert not ws.index()["runs"]
        data = body(ws, "missed", "high", release_at=(now() - timedelta(days=2, minutes=5)).isoformat(),
                    expires_at=(now() - timedelta(days=2) + timedelta(minutes=10)).isoformat(),
                    repeat="daily", timezone="UTC", count=4)
        preview = ws.host.call(ws.host.check, data)
        assert preview["window"]["missed"] == 2
        assert preview["window"]["occurrence"] == 3
        assert parse_time(preview["window"]["next_release_at"]) == parse_time(
            data["scheduling"]["release_at"]) + timedelta(days=3)
        assert preview["window"]["last_release_at"] == preview["window"]["next_release_at"]
        assert now() < parse_time(preview["window"]["expires_at"]) < now() + timedelta(minutes=11)
        data["scheduling"].pop("repeat")
        data["scheduling"].pop("timezone")
        data["scheduling"].pop("count")
        with pytest.raises(ValueError, match="window has already closed"):
            ws.host.call(ws.host.check, data)
    finally:
        ws.close()


@pytest.mark.parametrize("repeat, interval", [("interval", 480), ("daily", None)])
def test_preview_uses_the_actual_series_clock_across_dst(settings, repeat, interval):
    ws = Workspace(settings)
    try:
        # Cross Toronto's next spring transition. Hourly shifts keep their
        # elapsed length, while Daily keeps the original local wall time.
        from calendar import SUNDAY, monthcalendar

        year = now().year + 1
        day = [week[SUNDAY] for week in monthcalendar(year, 3) if week[SUNDAY]][1]
        start = parse_time(f"{year}-03-{day - 1:02d}T23:00:00-05:00")
        data = body(ws, "shift", "mid", release_at=start.isoformat(), repeat=repeat, interval_minutes=interval,
                    timezone="America/Toronto", count=4)
        window = ws.host.call(ws.host.check, data)["window"]
        assert window["occurrence"] == 1
        assert parse_time(window["next_release_at"]) == start + timedelta(hours=8 if interval else 23)
        assert parse_time(window["last_release_at"]) == start + timedelta(hours=24 if interval else 71)
        limit = parse_time(window["expires_at"]) - start
        for which in ("next", "last"):
            assert parse_time(window[f"{which}_expires_at"]) == parse_time(window[f"{which}_release_at"]) + limit
        # An earlier explicit expiry is relative to each start, including
        # a local clock change. Preview never creates those requests.
        data["scheduling"]["expires_at"] = (start + timedelta(seconds=1)).isoformat()
        window = ws.host.call(ws.host.check, data)["window"]
        for which in ("next", "last"):
            assert (parse_time(window[f"{which}_expires_at"])
                    == parse_time(window[f"{which}_release_at"]) + timedelta(seconds=1))
        assert not ws.index()["runs"]
    finally:
        ws.close()


@pytest.mark.parametrize("managed", [False, True])
@pytest.mark.parametrize("failure", ["output limit", "invalid or repeated section"])
def test_exhausted_simple_cutoff_shows_safe_reason(settings, monkeypatch, managed, failure):
    if not managed:
        monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    calls = []

    async def generate(client, messages, max_output, **_kwargs):
        calls.append(messages)
        if failure == "invalid or repeated section":
            return {"text": '{"chunk":"private repeated answer"}', "model": client.endpoint.model}
        raise IncompleteGeneration(answer(client, "private incomplete answer"), "length", max_output)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        message = body(ws, "Generate a large program")
        if not managed:
            message.pop("scheduling")
        key = ws.start(message)["id"]
        wait_for(lambda: ws.chat(key)[0]["status"] == "failed")
        row = ws.chat(key)[0]
        assert failure in row["error"] and "private" not in row["error"]
        assert not row["answer"] and len(calls) == 3
    finally:
        ws.close()


def test_successful_lookups_can_still_end_without_an_agent_answer(settings, monkeypatch):
    decisions = []

    async def generate(client, messages, *_args, **_kwargs):
        decisions.append(str(messages))
        return {"text": json.dumps({"lookup": f"retest.txt {len(decisions)}"}), "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        data = dict(body(ws, "use the attachment"), documents={"retest.txt": "The list now preserves zero."})
        key = ws.start(data)["id"]
        wait_for(lambda: ws.chat(key)[0]["status"] == "failed")
        result, = ws.host.call(ws.host.monitor)["items"]
        assert result["attempts"] == len(decisions) == 4
        assert result["failures"] == result["unsettled_attempts"] == 0
        assert result["status"] == "failed" and "agent could not use" in result["outcome_detail"]
        assert result["document_matches"] == [0, 0, 0]
        assert "retest.txt" not in json.dumps(result)
        assert "The list now preserves zero." not in json.dumps(result)
    finally:
        ws.close()


@pytest.mark.parametrize("attached", [True, False])
def test_monitor_distinguishes_unread_documents_from_no_documents(settings, monkeypatch, attached):
    async def generate(client, messages, *_args, **_kwargs):
        return {"text": '{"final":"unverified notice"}', "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        docs = {"update.txt": "Garden window"} if attached else {}
        key = ws.start(dict(body(ws, "Revise the notice"), documents=docs))["id"]
        wait_for(lambda: ws.chat(key)[0]["status"] == "completed")
        result, = ws.host.call(ws.host.monitor)["items"]
        if attached:
            assert result["document_matches"] == []
        else:
            assert "document_matches" not in result
        assert not any(s in json.dumps(result) for s in ("Garden", "update.txt", "Revise the notice"))
    finally:
        ws.close()


def test_monitor_keeps_lookup_after_an_invalid_model_decision(settings, monkeypatch):
    replies = iter(['{"final":{}}', '{"lookup":"garden"}', '{"final":"notice"}'])

    async def generate(client, messages, *_args, **_kwargs):
        return {"text": next(replies), "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        key = ws.start(dict(body(ws, "Revise the notice"), documents={"update.txt": "Garden window"}))["id"]
        wait_for(lambda: ws.chat(key)[0]["status"] == "completed")
        result, = ws.host.call(ws.host.monitor)["items"]
        assert result["attempts"] == 3
        assert result["document_matches"] == [1]
    finally:
        ws.close()


def test_show_only_verified_match_counts_for_the_selected_reply(settings, monkeypatch):
    replies = iter(['{"lookup":"garden"}', '{"lookup":"update.txt"}', '{"final":"notice"}'])

    async def generate(client, messages, *_args, **_kwargs):
        return {"text": next(replies), "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        key = ws.start(dict(body(ws, "Revise the notice"), documents={"update.txt": "Garden window"}))["id"]
        wait_for(lambda: ws.chat(key)[0]["status"] == "completed")
        result, = ws.host.call(ws.host.monitor)["items"]
        assert result["document_matches"] == [1, 0]
        assert not any(s in json.dumps(result) for s in ("Garden", "garden", "update.txt", "Revise the notice"))
        result["document_matches"].append(3)
        assert ws.host.call(ws.host.monitor)["items"][0]["document_matches"] == [1, 0]
    finally:
        ws.close()

    ws = Workspace(settings)
    try:
        # A damaged output or a different owner must not be reported as zero matches.
        monkeypatch.setattr(ws.host.runtime.artifacts, "read", lambda _: b"invalid")
        result, = ws.host.call(ws.host.monitor)["items"]
        assert result["document_matches"] == [None, None]
        assert result["status"] == "completed" and result["attempts"] == 3
    finally:
        ws.close()


def test_top_promotions_take_next_checkpoint_in_fcfs_order(settings, monkeypatch):
    gate, calls = threading.Event(), []

    async def generate(client, messages, *_args, **_kwargs):
        marker = next(k for k in ("host-a", "host-b", "host-c", "host-d") if k in str(messages))
        calls.append(marker)
        if marker == "host-a" and len(calls) == 1:
            assert await asyncio.to_thread(gate.wait, 8)
            return {"text": '{"lookup":"notes"}', "model": client.endpoint.model}
        return answer(client, marker)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        a = ws.start(body(ws, "host-a", "low"))["id"]
        wait_for(lambda: calls)
        b = ws.start(body(ws, "host-b", "high"))["id"]
        c = ws.start(body(ws, "host-c", "low"))["id"]
        d = ws.start(body(ws, "host-d", "mid"))["id"]
        for id in (d, c, d):
            ws.host.call(ws.host.control, {"action": "top", "chat_id": id, "state_root_id": ws.host.store.root_id})
        wait_for(lambda: ws.host.call(lambda: len(ws.host.dispatcher.waiting) == 3))
        assert calls == ["host-a"]
        assert "yield" in ws.chat(a)[0]["scheduling"]["reason"].lower()
        gate.set()
        wait_for(lambda: all(ws.chat(id)[0]["answer"] for id in (a, b, c, d)))
        assert calls == ["host-a", "host-d", "host-c", "host-b", "host-a"]
        assert not ws.inspect_os()["holds"]
    finally:
        gate.set()
        ws.close()


def test_cloud_result_overtakes_blocked_local_without_worker_starvation(settings, monkeypatch):
    gate, calls = threading.Event(), []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            assert await asyncio.to_thread(gate.wait, 8)
        return answer(client, client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings.model_copy(update={"max_workers": 2}))
    try:
        ws.start(body(ws, "first"))
        wait_for(lambda: calls)
        second = ws.start(body(ws, "second"))["id"]
        wait_for(lambda: ws.host.call(lambda: len(ws.host.dispatcher.waiting) == 1))
        urgent = ws.start(body(ws, "third", "top", binding="cloud"))["id"]
        wait_for(lambda: ws.chat(urgent)[0]["answer"] == "far")
        assert not ws.inspect(second)["processes"] and calls == ["near", "far"]
        gate.set()
        wait_for(lambda: ws.chat(second)[0]["answer"] == "near")
        assert calls == ["near", "far", "near"]
    finally:
        gate.set()
        ws.close()


@pytest.mark.parametrize("workers", [1, 2])
@pytest.mark.parametrize("failure", ["length", "outage"])
def test_top_at_settled_retry_checkpoint(settings, monkeypatch, workers, failure):
    gate, calls = threading.Event(), []

    async def generate(client, messages, max_output, **_kwargs):
        marker = "rush" if "rush order" in str(messages) else "batch"
        calls.append(marker)
        if len(calls) == 1:
            assert await asyncio.to_thread(gate.wait, 8)
            if failure == "length":
                raise IncompleteGeneration({"text": "draft", "model": client.endpoint.model}, "length", max_output)
            raise ProviderError("outage", category="service_unavailable")
        return answer(client, marker)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings.model_copy(update={"max_workers": workers, "model_call_retries": 1,
                                               "model_retry_delay_ms": 0}))
    try:
        batch = ws.start(body(ws, "batch order", "low"))["id"]
        wait_for(lambda: calls)
        top = ws.start(body(ws, "rush order", "top"))["id"]
        wait_for(lambda: ws.host.call(lambda: len(ws.host.dispatcher.waiting) == 1))
        assert calls == ["batch"]
        gate.set()
        wait_for(lambda: all(ws.chat(key)[0]["status"] in {"completed", "failed"} for key in (top, batch)))
        assert calls == ["batch", "rush", "batch"]
        assert ws.chat(top)[0]["answer"] == "rush" and ws.chat(batch)[0]["answer"] == "batch"
        assert not ws.inspect_os()["holds"]
    finally:
        gate.set()
        ws.close()


def test_retry_backoff_releases_the_only_worker_and_preserves_timer(settings, monkeypatch):
    calls = []
    delay = 1700

    async def generate(client, *_args, **_kwargs):
        calls.append((client.endpoint.model, monotonic()))
        if len(calls) == 1:
            raise ProviderError("outage", category="service_unavailable")
        return answer(client, client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings.model_copy(update={"model_call_retries": 1, "model_retry_delay_ms": delay}))
    try:
        batch = ws.start(body(ws, "background summary", "low"))["id"]
        wait_for(lambda: ws.host.call(lambda: bool(ws.host.runtime.records.scan("model-retry/"))))
        view = wait_for(lambda: (s if (s := ws.chat(batch)[0]["scheduling"]).get("next_event") else None),
                        timeout=1.1)
        assert view["status"] == "waiting" and "retry" in view["reason"]
        assert ws.host.call(lambda: [row["state"] for _, _, row in
                                     ws.host.runtime.records.scan("process-residency/")]) == ["awaiting_retry"]
        other = ws.start(body(ws, "quick answer", "top", binding="cloud"))["id"]
        wait_for(lambda: ws.chat(other)[0]["answer"] == "far")
        wait_for(lambda: ws.chat(batch)[0]["answer"] == "near")
        assert [model for model, _ in calls] == ["near", "far", "near"]
        assert calls[1][1] - calls[0][1] < delay / 1000 <= calls[2][1] - calls[0][1]
        assert ws.host.call(lambda: len(ws.host.runtime.records.scan("scheduler/service/"))) == 2
        assert not ws.inspect_os()["holds"]
    finally:
        ws.close()


@pytest.mark.parametrize("action", ["pause", "cancel"])
def test_controls_while_retry_has_yielded_its_worker(settings, monkeypatch, action):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            raise ProviderError("outage", category="service_unavailable")
        return answer(client, client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings.model_copy(update={"model_call_retries": 1, "model_retry_delay_ms": 1600}))
    try:
        batch = ws.start(body(ws, "revise stock"))["id"]
        wait_for(lambda: "retry" in ws.chat(batch)[0]["scheduling"]["reason"])
        pid = ws.host.call(lambda: next(iter(ws.host.dispatcher.waiting)))
        with pytest.raises(ValueError, match="retry owner"):
            ws.host.call(ws.host.runtime.processes.admit, pid)
        control(ws, batch, action)
        if action == "pause":
            wait_for(lambda: ws.chat(batch)[0]["scheduling"]["status"] == "paused")
            frozen = ws.chat(batch)[0]["scheduling"]["eligible_seconds"]
        else:
            wait_for(lambda: ws.chat(batch)[0]["status"] == "cancelled")
        other = ws.start(body(ws, "independent", "top", binding="cloud"))["id"]
        wait_for(lambda: ws.chat(other)[0]["answer"] == "far")
        assert calls == ["near", "far"]
        if action == "pause":
            assert ws.chat(batch)[0]["scheduling"]["eligible_seconds"] == frozen
            control(ws, batch, "resume")
            wait_for(lambda: ws.chat(batch)[0]["answer"] == "near")
            assert calls == ["near", "far", "near"]
        assert not ws.host.call(lambda: bool(ws.host.dispatcher.waiting or ws.host.dispatcher.active))
        assert not ws.host.call(lambda: bool(ws.host.runtime.model_retries.tasks))
        assert not ws.inspect_os()["holds"]
    finally:
        ws.close()


def test_cancel_during_retry_backoff_sends_no_new_attempt(settings, monkeypatch):
    backoff, proceed = threading.Event(), threading.Event()
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            raise ProviderError("outage", category="service_unavailable")
        return answer(client, "unexpected retry")

    async def wait(*args):
        backoff.set()
        assert await asyncio.to_thread(proceed.wait, 6)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr(ModelRetries, "wait_until", wait)
    ws = Workspace(settings.model_copy(update={"model_call_retries": 1, "model_retry_delay_ms": 300}))
    try:
        chat = ws.start(body(ws, "cancel during backoff"))["id"]
        assert backoff.wait(6)
        control(ws, chat, "cancel")
        proceed.set()
        wait_for(lambda: ws.chat(chat)[0]["status"] == "cancelled")
        assert calls == ["near"]
        assert ws.host.call(ws.host.monitor)["items"][0]["attempts"] == 1
    finally:
        proceed.set()
        ws.close()


def test_pause_after_current_step_cancel_and_restart_preserve_evidence(settings, monkeypatch):
    gate, calls = threading.Event(), []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(str(messages))
        if len(calls) == 1:
            assert await asyncio.to_thread(gate.wait, 8)
            return {"text": '{"lookup":"source"}', "model": client.endpoint.model}
        return answer(client, "final")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        first = ws.start(body(ws, "first"))["id"]
        wait_for(lambda: calls)
        control(ws, first, "pause")
        assert ws.chat(first)[0]["scheduling"]["status"] == "pausing"
        second = ws.start(body(ws, "second"))["id"]
        control(ws, second, "cancel")
        gate.set()
        wait_for(lambda: ws.chat(first)[0]["scheduling"]["status"] == "paused")
        wait_for(lambda: ws.chat(second)[0]["status"] == "cancelled")
        assert len(calls) == 1
    finally:
        gate.set()
        ws.close()
    ws = Workspace(settings)
    try:
        assert ws.chat(first)[0]["scheduling"]["status"] == "paused"
        control(ws, first, "resume")
        wait_for(lambda: ws.chat(first)[0]["answer"] == "final")
        assert len(calls) == 2
    finally:
        ws.close()


def test_scheduled_correction_raw_receipt_offline_runner_and_replay(settings, monkeypatch):
    calls = []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(str(messages))
        return answer(client, "completed")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        release = now() + timedelta(seconds=1)
        message = body(ws, "original request", release_at=release.isoformat(), repeat="daily", count=3,
                       timezone="America/Toronto", target_at=(release + timedelta(seconds=20)).isoformat())
        assert ws.host.call(ws.host.check, message)["routes"]
        assert not ws.index()["chats"] and not calls
        ack = ws.start(message)
        control(ws, ack["id"], "edit", text="updated request")
        assert ws.start(message) == ack
        with pytest.raises(WorkspaceRequestError, match="changed"):
            ws.host.call(ws.host.control, dict(state_root_id=ws.host.store.root_id, id=ack["id"],
                                              action="cancel", revision=1))
        assert not calls
    finally:
        ws.close()
    sleep(max(0, (release - now()).total_seconds()) + 0.02)
    serve(settings, once=True)
    serve(settings, once=True)
    ws = Workspace(settings)
    try:
        a, b = ws.chat(ack["id"])
        assert a["status"] == "completed" and a["scheduling"]["target_met"]
        assert len(calls) == 1 and "updated request" in calls[0] and "original request" not in calls[0]
        assert b["scheduling"]["status"] == "scheduled" and b["scheduling"]["remaining"] == 1
        control(ws, b["id"], "cancel_series")
    finally:
        ws.close()
    serve(settings, once=True)
    assert len(calls) == 1


def test_direct_debug_switch_never_runs_future_work(settings, monkeypatch):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "direct")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        future = ws.start(body(ws, "scheduled", release_at=(now() + timedelta(days=2)).isoformat()))
    finally:
        ws.close()
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    ws = Workspace(settings)
    try:
        assert not ws.index()["scheduler_available"]
        direct = body(ws, "new direct")
        direct.pop("scheduling")
        ack = ws.start(direct)
        wait_for(lambda: ws.chat(ack["id"])[0]["answer"] == "direct")
        assert ws.chat(future["id"])[0]["status"] == "queued"
        assert calls == ["near"]
    finally:
        ws.close()
