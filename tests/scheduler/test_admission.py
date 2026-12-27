"""Calendar backlog, speculative graph selection and storage boundaries."""

import asyncio
import threading
from contextlib import closing
from datetime import timedelta

import pytest
from test_workspace import answer, body, control, wait_for
from test_workspace import settings as settings
from test_workspace_resilience import shift_clock

from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler.__main__ import serve
from polyinference.scheduler.routing import Observation, RoutingConfig
from polyinference.ui_workspace import Workspace
from polyinference.ui_workspace_store import WorkspaceRequestError


def _later():
    return (now() + timedelta(minutes=1)).isoformat()


async def test_calendar_alarm_tracks_earliest_release_and_never_rearms_a_stalled_host(monkeypatch):
    from types import SimpleNamespace

    from polyinference.scheduler import dispatch

    loop, event = asyncio.get_running_loop(), asyncio.Event()
    starts, tick = dispatch.Releases(), 1.0
    at = now()
    monkeypatch.setattr(dispatch, "now", lambda: at)
    monkeypatch.setattr(dispatch, "perf_counter", lambda: tick)
    early = at + timedelta(seconds=2)
    later = at + timedelta(seconds=3)
    starts.watch(event, [(later, 1), (early, 3), (at + timedelta(milliseconds=17), None)])
    first = starts.alarm
    # No timing-based sleep. The handle may already be due on a slow runner.
    assert first.when() <= loop.time() + 0.018
    assert starts.due(at) is None and not event.is_set()
    assert starts.due(early) == 3 and event.is_set()
    assert starts.due(later) == 1
    ahead = SimpleNamespace(level=4, top_order=2)
    assert starts.delay(ahead, 3) == 0
    assert starts.delay(ahead, 1) > 0
    tick += 1
    assert starts.delay(ahead, starts.due(later)) == 0
    starts.watch(event)
    assert first.cancelled() and starts.alarm is None and starts.due(later) is None


def _account(settings):
    return RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 2,
        "accounts": {"study": {"available": False}},
        "routes": {"local": {"account": "study"}},
    })


def _recover(ws):
    def observe():
        ws.host.dispatcher.router.observe("study", Observation(
            observed_at=now(), known_until=now() + timedelta(hours=1), evidence_ref="account-ok",
            available=True, used=(),
        ), expected_revision=0)
        ws.host.wake.set()

    ws.host.call(observe)


@pytest.mark.parametrize(("priority", "arrival"), [("top", "simultaneous"), ("auto", "later"), ("top", "later")])
def test_free_provider_is_visible_behind_a_stalled_calendar(settings, monkeypatch, priority, arrival):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(_account(settings))) as ws:
        stamp = _later()
        count = 66 if arrival == "simultaneous" else 6
        ids = [ws.start(body(ws, "routine", "low", release_at=stamp))["id"] for _ in range(count)]
        other = body(ws, "independent", priority, binding="cloud", release_at=stamp)
        if arrival == "simultaneous":
            ws.start(other)
        shift_clock(monkeypatch, minutes=2)
        ws.host.call(ws.host._pump)
        if arrival == "later":
            wait_for(lambda: ws.chat(ids[-1])[0]["scheduling"]["reason"] == "unknown account availability")
            assert not calls
            ws.start(other)
        wait_for(lambda: ws.chat(other["id"])[0]["answer"] == "done")
        assert calls == ["far"]
        assert len(ws.host.tasks) <= 4
        postponed = ws.chat(ids[-1])[0]["scheduling"]
        assert postponed["status"] == "waiting" and postponed["next_event"] is None
        assert postponed["reason"] == "unknown account availability"
        if arrival == "later":
            _recover(ws)
            wait_for(lambda: all(ws.runs[i]["status"] == "completed" for i in ids), timeout=20)
            assert calls == ["far"] + ["near"] * len(ids)
            assert not ws.inspect_os()["holds"]


@pytest.mark.parametrize("count", [1, 6])
def test_one_shot_runner_returns_when_only_operator_can_unblock(settings, monkeypatch, count, capsys):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = _account(settings)
    with closing(Workspace(config)) as ws:
        at = _later()
        ids = [ws.start(body(ws, "requires new account evidence", release_at=at))["id"] for _ in range(count)]
        other = ws.start(body(ws, "ready", "top", binding="cloud", release_at=at))["id"]
    shift_clock(monkeypatch, minutes=2)
    stop = threading.Event()
    timeout = threading.Timer(5, stop.set)
    timeout.start()
    try:
        serve(config, once=True, stop=stop)
        assert not stop.is_set()
    finally:
        timeout.cancel()
    assert "account availability" in capsys.readouterr().err
    assert calls == ["far"]
    with closing(Workspace(config)) as ws:
        assert ws.runs[other]["status"] == "completed"
        assert all(ws.runs[i]["status"] in {"claimed", "queued"} for i in ids)
        _recover(ws)
        wait_for(lambda: all(ws.runs[i]["status"] == "completed" for i in ids), timeout=20)
        assert calls == ["far"] + ["near"] * count
        assert not ws.inspect_os()["holds"]


@pytest.mark.parametrize(("lost", "scheduled"), [(False, True), (True, True), (False, False)])
def test_calendar_tool_wave_leaves_a_worker_for_independent_steps(settings, monkeypatch, mcp_extra, lost, scheduled):
    import httpx
    from test_builtin_web_search import search_peer

    peer = search_peer()
    calls = []
    reply, running, release = threading.Event(), threading.Event(), threading.Event()

    async def lookup(_):
        if lost:
            raise httpx.ReadError("Lost lookup reply")
        assert await asyncio.to_thread(reply.wait, 25)

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if "independent" in str(messages):
            running.set()
            assert await asyncio.to_thread(release.wait, 15)
        elif len(calls) <= 4 + int(lost):
            return {"text": '{"lookup":"fixture"}', "model": client.endpoint.model}
        return answer(client, "done")

    peer.on_call = lookup
    peer.install(monkeypatch)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = settings.model_copy(update={
        "max_workers": 2 if lost else 1, "builtin_web_search": True, "web_search_provider": "exa",
    })
    with closing(Workspace(config)) as ws:
        gate = ws.host.dispatcher
        if lost:
            failed = ws.start(dict(body(ws, "lost"), public_search=True))["id"]
            wait_for(lambda: ws.runs[failed]["status"] == "reconciliation")
        try:
            at = _later()
            ids = [ws.start(dict(body(ws, "study", release_at=at), public_search=True))["id"] for _ in range(4)]
            shift_clock(monkeypatch, minutes=2)
            ws.host.call(ws.host._pump)

            def tool_wave():
                return (len(gate.parking.waiting) == int(not lost)
                        and sum(bool(ticket.pool) for ticket in gate.waiting.values()) == 3 + int(lost))

            wait_for(lambda: ws.host.call(tool_wave))
            assert ws.host.call(gate.parking.occupied) == 0
            # More searches must not fill an unbounded backlog of graphs.
            # The independent model needs no access to their held tool.
            ids.extend(ws.start(dict(body(ws, "more", release_at=at), public_search=True))["id"] for _ in range(3))
            destination = {"binding": "cloud", "release_at": at} if scheduled else {"binding": "local"}
            independent = ws.start(body(ws, "independent", "low", **destination))["id"]
            assert running.wait(6)
            assert ws.host.call(lambda: len(ws.host.tasks)) == 5
            assert all(ws.runs[key]["status"] == "queued" for key in ids[4:])
            assert peer.methods().count("tools/call") == 1
            if not lost:
                reply.set()
                wait_for(lambda: ws.host.call(lambda: bool(gate.parking.returning)))
                assert ws.host.call(gate.parking.occupied) == 1
                assert calls == ["near"] * 4 + ["far" if scheduled else "near"]
        finally:
            release.set()
            reply.set()
        wait_for(lambda: ws.runs[independent]["answer"] == "done")
        if lost:
            assert ws.inspect_os()["holds"] and peer.methods().count("tools/call") == 1
        else:
            wait_for(lambda: all(ws.runs[key]["status"] == "completed" for key in ids), timeout=20)
            assert peer.methods().count("tools/call") == 4
            assert not ws.inspect_os()["holds"] and not gate.parking.waiting


def test_one_shot_runner_waits_for_known_recovery(settings, monkeypatch, capsys):
    calls = []
    at = now() + timedelta(minutes=1)
    recover_at = at + timedelta(minutes=1)

    async def generate(client, *_args, **_kwargs):
        calls.append(now())
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "accounts": {"study": {"cooldown_until": recover_at}},
        "routes": {"local": {"account": "study"}},
    })
    with closing(Workspace(config)) as ws:
        ws.start(body(ws, "wait for recovery", release_at=at.isoformat()))
    # Supply a clock with a known recovery less than one second ahead.
    shift_clock(monkeypatch, seconds=(recover_at - now()).total_seconds() - 0.8)
    serve(config, once=True)
    assert "account availability" not in capsys.readouterr().err
    assert len(calls) == 1 and calls[0] >= recover_at


def test_cooldown_monitor_separates_review_timer_from_later_service(settings):
    at = now() + timedelta(minutes=2)
    cfg = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 1,
        "accounts": {"study": {"cooldown_until": at}},
        "routes": {"local": {"account": "study", "estimated_seconds": 8}},
    })
    with closing(Workspace(cfg)) as ws:
        low = ws.start(body(ws, "will have to wait", "low"))["id"]
        first = ws.start(body(ws, "first scheduled", "top"))["id"]
        wait_for(lambda: ws.chat(low)[0]["scheduling"]["position"] == 2)
        rows = {row["id"]: row for row in ws.host.call(ws.host.monitor)["items"]}
        assert rows[low]["next_event"] == rows[first]["next_event"] == at.isoformat()
        assert rows[first]["estimated_start"] == at.isoformat()
        assert rows[low]["estimated_start"] == (at + timedelta(seconds=8)).isoformat()


def test_rolling_quota_monitor_separates_review_timer_from_later_service(settings):
    at = now()
    cfg = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 2,
        "accounts": {"study": {"windows": [
            {"seconds": 180, "limit": 1, "used": 1, "observed_at": at}]}},
        "routes": {"local": {"account": "study", "estimated_seconds": 8}},
    })
    ws = Workspace(cfg)
    try:
        low = ws.start(body(ws, "will have to wait", "low"))["id"]
        first = ws.start(body(ws, "first scheduled", "high"))["id"]
        second = ws.start(body(ws, "next", "mid", target_at=(at + timedelta(seconds=280)).isoformat()))["id"]
        wait_for(lambda: ws.chat(low)[0]["scheduling"]["position"] == 3)
        rows = {row["id"]: row for row in ws.host.call(ws.host.monitor)["items"]}
        for index, key in enumerate((first, second, low), 1):
            item = rows[key]
            assert item["next_event"] == (at + timedelta(seconds=180)).isoformat()
            assert item["estimated_start"] == (at + timedelta(seconds=index * 180)).isoformat()
            assert item["estimated_finish"] == (at + timedelta(seconds=index * 180 + 8)).isoformat()
            assert not item["sent"]
        assert rows[second]["target_state"] == "At risk"
    finally:
        ws.close()


@pytest.mark.parametrize("priority,late", [("high", 0), ("high", 10), ("top", 210)])
def test_due_quota_survives_an_older_waiter_and_a_slow_calendar_poll(settings, monkeypatch, priority, late):
    calls = []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append("planned" if "planned reminder" in str(messages) else "ordinary")
        return answer(client, calls[-1])

    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 2,
        "accounts": {"study": {"windows": [{"seconds": 180, "limit": 1, "reserve": 1}]}},
        "routes": {"local": {"account": "study", "estimated_seconds": 8}},
    })
    ws = Workspace(cfg)
    try:
        stamp = now()
        start = stamp + timedelta(seconds=90)
        high = ws.start(body(ws, "planned reminder", priority, release_at=start.isoformat()))["id"]
        wait_for(lambda: ws.host.call(lambda: high in ws.host.dispatcher.jobs))
        mid = ws.start(body(ws, "ordinary", "mid"))["id"]
        wait_for(lambda: ws.chat(mid)[0]["scheduling"]["reason"] == "scheduled quota reserve")
        assert not calls

        def release_to_existing_waiter():
            # The driver's wake can precede a host poll on the same loop.
            shift_clock(monkeypatch, seconds=90 + late)
            ws.host.dispatcher._select()
            return bool(ws.host.dispatcher.active)

        assert not ws.host.call(release_to_existing_waiter)
        wait_for(lambda: ws.chat(high)[0]["status"] == "completed")
        assert calls == ["planned"]
        wait_for(lambda: ws.chat(mid)[0]["scheduling"]["reason"] == "account window")
        shift_clock(monkeypatch, seconds=275 + late)
        ws.host.call(ws.host.dispatcher.wake)
        wait_for(lambda: ws.chat(mid)[0]["status"] == "completed")
        assert calls == ["planned", "ordinary"]
    finally:
        ws.close()


def test_expired_unstarted_calendar_turn_preserves_wait_and_caps_dependency_time(settings, monkeypatch):
    settings = _account(settings)
    start = now() + timedelta(seconds=10)
    with closing(Workspace(settings)) as ws:
        key = ws.start(body(ws, "source", release_at=start.isoformat(),
                            expires_at=(start + timedelta(seconds=30)).isoformat()))["id"]
        after = dict(body(ws, "update", binding="cloud", release_at=(start + timedelta(seconds=5)).isoformat(),
                          expires_at=(start + timedelta(seconds=35)).isoformat()), chat_id=key,
                     expected_admission_revision=1, include_previous=True, expected_tail_id=key)
        follow = ws.start(after)["id"]
        assert "edit" not in ws.chat(key)[0]["scheduling"]["actions"]
        assert "edit" in ws.chat(key)[1]["scheduling"]["actions"]
        with pytest.raises(WorkspaceRequestError):
            control(ws, key, "edit", text="not permitted")
    shift_clock(monkeypatch, seconds=20)
    serve(settings, once=True)
    with closing(Workspace(settings)) as ws:
        ws.host.call(ws.host._pump)
        shift_clock(monkeypatch, seconds=22)
        control(ws, key, "pause")
        credit = ws.chat(key)[0]["scheduling"]["eligible_seconds"]
        assert 1 < credit < 20
    shift_clock(monkeypatch, seconds=207)
    serve(settings, once=True)
    serve(settings, once=True)
    with closing(Workspace(settings)) as ws:
        items = {row["id"]: row for row in ws.host.call(ws.host.monitor)["items"]}
        assert all(row["status"] == "failed" and row["attempts"] == 0 for row in items.values())
        assert items[key]["eligible_seconds"] == credit
        assert credit <= items[key]["wait_seconds"] <= 30
        assert items[follow]["previous_reply_seconds"] == 30
        assert items[follow]["age_seconds"] > 180


def test_future_rows_sleep_through_unrelated_steps_and_wake_on_change(settings, monkeypatch):
    from polyinference.scheduler import workspace

    calls, checks = [], []
    original = workspace.planned

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(str(messages))
        return answer(client, "done")

    def observed(row):
        if original(row):
            checks.append(row["id"])
        return original(row)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr(workspace, "planned", observed)
    with closing(Workspace(settings)) as ws:
        host = ws.host
        first = ws.start(body(ws, "draft", release_at=_later()))["id"]
        after = (now() + timedelta(minutes=3)).isoformat()
        later = ws.start(body(ws, "other day", release_at=after))["id"]
        stopped = ws.start(body(ws, "withdraw this", release_at=after))["id"]
        host.call(host._pump)
        host.call(checks.clear)
        urgent = ws.start(body(ws, "unexpected", "top"))["id"]
        wait_for(lambda: ws.runs[urgent]["status"] == "completed")
        assert len(calls) == 1 and "unexpected" in calls[0]
        assert not checks

        control(ws, first, "edit", text="updated plan")
        control(ws, later, "pause")
        control(ws, stopped, "cancel")
        host.call(host._pump)
        shift_clock(monkeypatch, minutes=2)
        host.call(host._pump)
        wait_for(lambda: ws.runs[first]["status"] == "completed")
        assert len(calls) == 2 and "updated plan" in calls[1]
        assert ws.runs[stopped]["status"] == "cancelled"
        assert not ws.runs[later]["scheduling"]["activated"]
    with closing(Workspace(settings)) as ws:
        shift_clock(monkeypatch, minutes=4)
        ws.host.call(ws.host._pump)
        assert ws.runs[later]["scheduling"]["activated"]
        assert ws.runs[later]["scheduling"]["paused"] and len(calls) == 2
        control(ws, later, "resume")
        wait_for(lambda: ws.runs[later]["status"] == "completed")
        assert len(calls) == 3 and "other day" in calls[2]


def test_late_immediate_top_after_all_speculative_tickets_block(settings, monkeypatch):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(_account(settings))) as ws:
        # Fill the calendar launch window with actual suspended graphs.
        for _ in range(4):
            ws.start(body(ws, "waiting", "low", release_at=now().isoformat()))
        wait_for(lambda: ws.host.call(lambda: len(ws.host.dispatcher.waiting)) == 4)
        extra = ws.start(body(ws, "pending", "low", release_at=now().isoformat()))["id"]
        wait_for(lambda: ws.chat(extra)[0]["scheduling"]["reason"] == "unknown account availability")
        first = ws.start(body(ws, "scheduled", "top", binding="cloud", release_at=now().isoformat()))["id"]
        second = ws.start(body(ws, "interactive", "top", binding="cloud"))["id"]
        wait_for(lambda: ws.chat(second)[0]["answer"] == "done")
        assert ws.runs[first]["status"] == "completed"
        assert calls == ["far", "far"]
        assert not ws.host.error


def test_calendar_top_keeps_order_against_immediate_top_on_busy_route(settings, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    calls = []
    older = [f"earlier-{i}" for i in range(6)]

    async def generate(client, messages, *_args, **_kwargs):
        name = next(n for n in ["occupant", "newest", "independent", *older] if n in str(messages))
        calls.append(name)
        if name == "occupant":
            entered.set()
            assert await asyncio.to_thread(release.wait, 15)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings.model_copy(update={"max_workers": 2}))) as ws:
        try:
            ws.start(body(ws, "occupant"))
            assert entered.wait(5)
            stamp = _later()
            ids = [ws.start(body(ws, name, "top", release_at=stamp))["id"] for name in older]
            shift_clock(monkeypatch, minutes=2)
            ws.host.call(ws.host._pump)
            wait_for(lambda: ws.chat(ids[-1])[0]["scheduling"]["reason"] == "physical pool busy")
            new = ws.start(body(ws, "newest", "top"))["id"]
            wait_for(lambda: ws.chat(new)[0]["scheduling"]["reason"] == "physical pool busy")
            other = ws.start(body(ws, "independent", "top", binding="cloud"))["id"]
            wait_for(lambda: ws.chat(other)[0]["answer"] == "done")
            assert calls == ["occupant", "independent"]
        finally:
            release.set()
        wait_for(lambda: all(ws.runs[k]["status"] == "completed" for k in [*ids, new]), timeout=20)
        assert calls == ["occupant", "independent", *older, "newest"]


@pytest.mark.parametrize("busy", [False, True])
def test_calendar_burst_includes_an_ordinary_step_before_top_wave_ends(settings, monkeypatch, busy):
    entered, release = threading.Event(), threading.Event()
    calls = []
    urgent = [f"desk-{i:02}" for i in range(16)]

    async def generate(client, messages, *args, **kwargs):
        name = next(n for n in ["occupant", "ordinary", *urgent] if n in str(messages))
        calls.append(name)
        if name == "occupant":
            entered.set()
            assert await asyncio.to_thread(release.wait, 10)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings.model_copy(update={"max_workers": 2}))) as ws:
        try:
            if busy:
                ws.start(body(ws, "occupant"))
                assert entered.wait(5)
            stamp = _later()
            ids = [ws.start(body(ws, "ordinary", "low", release_at=stamp))["id"]]
            ids += [ws.start(body(ws, name, "top", release_at=stamp))["id"] for name in urgent]
            shift_clock(monkeypatch, minutes=2)
            ws.host.call(ws.host._pump)
        finally:
            release.set()
        wait_for(lambda: all(ws.runs[k]["status"] == "completed" for k in ids), timeout=25)
        assert [x for x in calls if x in urgent] == urgent
        assert calls.index("ordinary") - int(busy) == 8


def test_top_wave_keeps_the_graph_activation_limit(settings, monkeypatch):
    async def generate(client, *_args, **_kwargs):
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        stamp = _later()
        for _ in range(16):
            ws.start(body(ws, "routine", "top", release_at=stamp))

        def activate():
            shift_clock(monkeypatch, minutes=2)
            ws.host._pump()
            return len(ws.host.tasks)

        assert ws.host.call(activate) == 4


def test_calendar_wait_survives_restart_and_excludes_paused_time(settings, monkeypatch):
    calls = []
    older = [f"earlier-{i}" for i in range(6)]

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(next(n for n in ["newest", "paused", *older] if n in str(messages)))
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = _account(settings).model_copy(update={"max_workers": 1})
    with closing(Workspace(config)) as ws:
        stamp = _later()
        ids = [ws.start(body(ws, name, "low", release_at=stamp))["id"] for name in older]
        paused = ws.start(body(ws, "paused", "low", release_at=stamp))["id"]
        shift_clock(monkeypatch, minutes=2)
        ws.host.call(ws.host._pump)
        wait_for(lambda: ws.chat(paused)[0]["scheduling"]["reason"] == "unknown account availability")
        shift_clock(monkeypatch, minutes=2, seconds=10)
        control(ws, paused, "pause")
        frozen = ws.chat(paused)[0]["scheduling"]["eligible_seconds"]
        assert 10 <= frozen < 20
        assert not calls and not ws.host.tasks

    shift_clock(monkeypatch, minutes=6)
    with closing(Workspace(config)) as ws:
        assert ws.chat(paused)[0]["scheduling"]["eligible_seconds"] == frozen
        assert ws.chat(ids[-1])[0]["scheduling"]["eligible_seconds"] >= 240
        control(ws, paused, "resume")
        new = ws.start(body(ws, "newest", "high"))["id"]
        wait_for(lambda: ws.chat(new)[0]["scheduling"]["reason"] == "unknown account availability")
        _recover(ws)
        wait_for(lambda: all(ws.runs[k]["status"] == "completed" for k in [*ids, paused, new]), timeout=20)
        assert calls == [*older, "newest", "paused"]
        assert all(ws.chat(k)[0]["scheduling"]["eligible_seconds"] >= 240 for k in ids)
        view = ws.chat(paused)[0]["scheduling"]
        assert view["wait_seconds"] >= 240 and frozen <= view["eligible_seconds"] < 30


def test_due_paused_wave_commits_once_preserves_capacity_and_restart(settings, monkeypatch):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr("polyinference.scheduler.controls.MAX_WAITING", 3)
    with closing(Workspace(settings)) as ws:
        stamp = _later()
        ids = []
        for _ in range(9):
            key = ws.start(body(ws, "daily", "high", release_at=stamp, repeat="daily", timezone="UTC", count=4))["id"]
            ws.host.call(ws.host.control, dict(id=key, revision=1, action="pause", state_root_id=ws.host.store.root_id))
            ids.append(key)
        assert not ws.host.dispatcher.jobs

        def activate():
            queries = []
            ws.host.store.db.set_trace_callback(queries.append)
            try:
                shift_clock(monkeypatch, minutes=2)
                ws.host._expire(now())
            finally:
                ws.host.store.db.set_trace_callback(None)
            assert queries.count("COMMIT") == 1

        ws.host.call(activate)
        deadlines = {key: ws.runs[key]["cutoff"] for key in ids}
        top = ws.start(body(ws, "go", "top"))["id"]
        wait_for(lambda: ws.chat(top)[0]["answer"] == "done")
    with closing(Workspace(settings)) as ws:
        for key in ids:
            assert ws.runs[key]["scheduling"]["activated"] and ws.runs[key]["scheduling"]["paused"]
            assert ws.runs[key]["cutoff"] == deadlines[key]
        top = ws.start(body(ws, "go", "top"))["id"]
        wait_for(lambda: ws.chat(top)[0]["answer"] == "done")
        assert calls == ["near", "near"]


def test_bulk_expiry_publishes_one_successor_each_or_nothing(settings, monkeypatch):
    start = now() + timedelta(minutes=1)
    with closing(Workspace(settings)) as ws:
        keys = [ws.start(body(ws, "closed", "low", release_at=start.isoformat(),
                             expires_at=(start + timedelta(seconds=15)).isoformat(), repeat="daily",
                             timezone="UTC", count=3))["id"] for _ in range(8)]
        host = ws.host

        def sweep():
            # A failure while inserting successors cannot leave a mixture
            # of failed originals, orphan receipts or new in-memory rows.
            original = host.store._write_turn

            def interrupted(row):
                original(row)
                if row["sequence"] == len(keys) + 2:
                    raise OSError("transaction interrupted")

            with monkeypatch.context() as cut:
                cut.setattr(host.store, "_write_turn", interrupted)
                with pytest.raises(OSError, match="interrupted"):
                    host._expire(start + timedelta(minutes=1))
            assert list(ws.runs) == keys
            assert all(not row["scheduling"]["activated"] for row in host.store.turns())
            assert host.store.sequence() == len(keys) + 1
            queries = []
            host.store.db.set_trace_callback(queries.append)
            try:
                host._expire(start + timedelta(minutes=1))
            finally:
                host.store.db.set_trace_callback(None)
            assert queries.count("COMMIT") == 1

        host.call(sweep)
    with closing(Workspace(settings)) as ws:
        assert len(ws.runs) == 2 * len(keys) and not ws.host.error
        for key in keys:
            original, successor = ws.chat(key)
            assert original["status"] == "failed" and original["scheduling"]["sent"] is False
            assert successor["scheduling"]["occurrence"] == 2
            assert successor["scheduling"]["status"] == "scheduled"


def test_live_series_owns_its_slot_through_rollover(settings, monkeypatch):
    entered, release = threading.Event(), threading.Event()

    async def generate(client, *_args, **_kwargs):
        entered.set()
        assert await asyncio.to_thread(release.wait, 10)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr("polyinference.scheduler.controls.MAX_SCHEDULED", 1)
    with closing(Workspace(settings)) as ws:
        start = (now() - timedelta(seconds=1)).isoformat()
        repeat = dict(release_at=start, repeat="daily", timezone="UTC", count=2)
        key = ws.start(body(ws, "live", **repeat))["id"]
        try:
            assert entered.wait(5)
            assert ws.runs[key]["status"] == "running"
            for data in (body(ws, "other", **repeat), body(ws, "other", release_at=_later())):
                with pytest.raises(WorkspaceRequestError, match="calendar is full") as failure:
                    ws.start(data)
                assert failure.value.status == 429
        finally:
            release.set()
        wait_for(lambda: len(ws.chat(key)) == 2)
        with pytest.raises(WorkspaceRequestError, match="calendar is full"):
            ws.start(body(ws, "other", **repeat))
        control(ws, ws.chat(key)[1]["id"], "cancel")
        ws.start(body(ws, "next day", release_at=_later()))
        assert not ws.host.error
