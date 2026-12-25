"""Exact occurrence identity, recovery, and accounting for queued follow-ups."""

from contextlib import closing
from datetime import timedelta

import pytest
from test_workspace import answer, body, control, wait_for
from test_workspace import settings as settings
from test_workspace_resilience import shift_clock

from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler.routing import RoutingConfig
from polyinference.ui_workspace import Workspace
from polyinference.ui_workspace_store import WorkspaceRequestError


@pytest.fixture
def seen(monkeypatch):
    calls = []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(str(messages))
        return answer(client, f"stock report {len(calls)}")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    return calls


def _series(at, count=5):
    return dict(release_at=at.isoformat(), repeat="interval", interval_minutes=1, timezone="UTC", count=count)


def _linked(ws, key, *, parent=None, revision=1, priority="high", **settings):
    parent = parent or key
    return dict(body(ws, "specific revision", priority, **settings), chat_id=key, action="queue",
                target_invocation_id=key, expected_admission_revision=revision,
                include_previous=True, expected_tail_id=parent, expected_tail_revision=1)


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize("later", [False, True])
def test_skipped_shift_never_becomes_the_followups_input(settings, monkeypatch, seen, legacy, later):
    due = now() + timedelta(seconds=10)
    with closing(Workspace(settings)) as ws:
        key = ws.start(body(ws, "shift", **_series(due)))["id"]
        control(ws, key, "pause")
        follow = _linked(ws, key, **_series(due + timedelta(minutes=5 if later else 0), 4))
        ack = ws.start(follow)
        child = follow["id"]
        if legacy:
            def remove_pin():
                row = ws.runs[child]
                old = dict(row["scheduling"])
                old.pop("included_occurrence", None)
                ws.host._save(row, scheduling=old)

            ws.host.call(remove_pin)
        else:
            assert ws.runs[child]["scheduling"]["included_occurrence"] == 1
    shift_clock(monkeypatch, seconds=150)
    with closing(Workspace(settings)) as ws:
        assert ws.start(follow) == ack
        assert ws.runs[key]["scheduling"]["occurrence"] == 3
        assert ws.runs[child]["status"] == "failed"
        assert "occurrence" in ws.runs[child]["error"].lower()
        assert not ws.runs[child]["scheduling"]["remaining"]
        assert len(ws.chat(key)) == 2 and not seen
        control(ws, key, "resume")
        wait_for(lambda: ws.runs[key]["status"] == "completed")
    shift_clock(monkeypatch, seconds=340)
    with closing(Workspace(settings)) as ws:
        wait_for(lambda: ws.chat(key)[-1]["status"] == "completed")
        assert ws.start(follow) == ack
        assert len(seen) == 2 and not any("specific revision" in message for message in seen)
        assert len(ws.chat(key)) == 3


@pytest.mark.parametrize("expiry", [True, False])
def test_late_queue_and_preview_must_revalidate_the_selected_occurrence(settings, monkeypatch, seen, expiry):
    due = now() + timedelta(seconds=10)
    with closing(Workspace(settings)) as ws:
        window = {"expires_at": (due + timedelta(seconds=5)).isoformat()} if expiry else {}
        key = ws.start(body(ws, "shift", **_series(due), **window))["id"]
        control(ws, key, "pause")
        follow = _linked(ws, key, release_at=due.isoformat())

        def try_stale_request():
            shift_clock(monkeypatch, seconds=150)
            assert ws.runs[key]["scheduling"]["occurrence"] == 1
            with pytest.raises(WorkspaceRequestError) as preview:
                ws.host.check(follow)
            assert preview.value.code == "chat_changed"
            assert ws.runs[key]["scheduling"]["occurrence"] == 1
            with pytest.raises(WorkspaceRequestError) as error:
                ws._accept(follow)
            assert error.value.code == "chat_changed"

        ws.host.call(try_stale_request)
        ws.host.call(ws.host._pump)
        assert ws.runs[key]["scheduling"]["occurrence"] == 3
        assert not seen and len(ws.chat(key)) == (2 if expiry else 1)
        with pytest.raises(WorkspaceRequestError):
            ws.start(follow)
        if not expiry:
            follow["scheduling"]["included_occurrence"] = 1
            with pytest.raises(WorkspaceRequestError):
                ws.start(follow)
            follow["scheduling"]["included_occurrence"] = 3
            assert ws.host.call(ws.host.check, follow)["scheduling"]["included_occurrence"] == 3
            accepted = ws.start(follow)
            control(ws, key, "priority", priority="top")
            control(ws, key, "resume")
            wait_for(lambda: ws.runs[accepted["id"]]["status"] == "completed")
            assert len(seen) == 2 and "stock report 1" in seen[1]


@pytest.mark.parametrize("committed", [False, True])
def test_lost_publication_during_send_restores_exactly_one_successor(settings, monkeypatch, seen, committed):
    due = now() + timedelta(seconds=10)
    with closing(Workspace(settings)) as ws:
        key = ws.start(body(ws, "stock", **_series(due, 4), expires_at=(due+timedelta(seconds=25)).isoformat()))["id"]
        child = ws.start(_linked(ws, key, release_at=(due+timedelta(minutes=6)).isoformat()))["id"]
        independent = body(ws, "another desk")
        validate = ws.host.validate_submission
        publish = ws.host.store.publish

        def interrupt(updates, arrivals):
            assert {r["id"] for r in updates} == {key, child}
            assert len(arrivals) == 1
            if committed:
                publish(updates, arrivals)
            raise OSError("lost calendar write acknowledgement")

        def advance_during_send(data, steers):
            shift_clock(monkeypatch, seconds=160)
            monkeypatch.setattr(ws.host.store, "publish", interrupt)
            return validate(data, steers)

        monkeypatch.setattr(ws.host, "validate_submission", advance_during_send)
        with pytest.raises(OSError, match="calendar write"):
            ws.start(independent)
        assert ws.host.error and ws.host.dispatcher.unavailable
        assert not seen
    with closing(Workspace(settings)) as ws:
        assert len(ws.runs) == 3
        assert ws.runs[key]["scheduling"]["occurrence"] == 3
        assert ws.runs[child]["status"] == ws.runs[key]["status"] == "failed"
        final = ws.chat(key)[-1]["id"]
        assert ws.runs[final]["scheduling"]["occurrence"] == 4
        assert ws.start(independent)["id"] == independent["id"]
        wait_for(lambda: len(seen) == 1 and ws.runs[independent["id"]]["status"] == "completed")
    shift_clock(monkeypatch, seconds=195)
    with closing(Workspace(settings)) as ws:
        wait_for(lambda: ws.runs[final]["status"] == "completed")
        assert len(ws.chat(key)) == 3 and len(seen) == 2
        assert "another desk" in seen[0] and "stock" in seen[1]


@pytest.mark.parametrize("number", [True, 0, 367, "3", 1])
def test_only_a_link_to_a_series_accepts_an_occurrence_number(settings, seen, number):
    with closing(Workspace(settings)) as ws:
        request = body(ws, "standalone", included_occurrence=number)
        reason = "linked recurring reply" if type(number) is int and number == 1 else "included_occurrence"
        with pytest.raises(ValueError, match=reason):
            ws.host.call(ws.host.check, request)
        with pytest.raises(ValueError, match=reason):
            ws.start(request)
        assert not seen and not ws.runs


@pytest.mark.parametrize("initially_late", [True, False])
def test_upgrade_can_establish_the_intended_shift_from_a_legacy_receipt(settings, seen, monkeypatch, initially_late):
    # Either the request arrived with the first two shifts already past,
    # or the server came back late, finished #3, then accepted a follow-up.
    start = now() + timedelta(seconds=-140 if initially_late else 10)
    with closing(Workspace(settings)) as ws:
        key = ws.start(body(ws, "stock", **_series(start, 3)))["id"]
        if not initially_late:
            shift_clock(monkeypatch, seconds=150)
            ws.host.call(ws.host._pump)
        wait_for(lambda: ws.runs[key]["status"] == "completed")
        assert ws.runs[key]["scheduling"]["occurrence"] == 3
        due = now() + timedelta(seconds=30)
        request = _linked(ws, key, included_occurrence=3, release_at=due.isoformat())
        child = ws.start(request)["id"]

        def remove_pin():
            row = ws.runs[child]
            old = dict(row["scheduling"])
            assert old.pop("included_occurrence") == 3
            ws.host._save(row, scheduling=old)

        ws.host.call(remove_pin)
    shift_clock(monkeypatch, seconds=200)
    with closing(Workspace(settings)) as ws:
        wait_for(lambda: ws.runs[child]["status"] == "completed")
        assert len(seen) == 2 and "stock report 1" in seen[1]


@pytest.mark.parametrize("end", ["cancel", "expire", "pause", "success"])
@pytest.mark.parametrize("restart", [False, True])
def test_chained_quota_forecast_ends_when_its_required_answer_becomes_impossible(
        settings, monkeypatch, seen, end, restart):
    cfg = RoutingConfig.model_validate({
        **settings.model_dump(),
        "accounts": {"desk": {"windows": [{"seconds": 180, "limit": 1, "reserve": 1}]}},
        "routes": {"local": {"account": "desk"}},
    })
    at = now()
    due = at + timedelta(seconds=10)
    ws = Workspace(cfg)
    try:
        window = {"expires_at": (due + timedelta(seconds=3)).isoformat()} if end == "expire" else {}
        key = ws.start(body(ws, "stock", binding="cloud", release_at=due.isoformat(), **window))["id"]
        middle = ws.start(_linked(ws, key, release_at=(due+timedelta(seconds=40)).isoformat(), priority="low"))["id"]
        child = ws.start(_linked(ws, key, parent=middle, revision=2,
                                 release_at=(due + timedelta(seconds=80)).isoformat()))["id"]
        if end == "pause":
            control(ws, key, "pause")
        ordinary = ws.start(body(ws, "independent", "mid", expires_at=(at+timedelta(seconds=50)).isoformat()))["id"]
        wait_for(lambda: ws.chat(ordinary)[0]["scheduling"]["reason"] == "scheduled quota reserve")
        if end == "cancel":
            control(ws, key, "cancel")
        if restart:
            ws.close()
        shift_clock(monkeypatch, seconds=20)
        if restart:
            ws = Workspace(cfg)
        else:
            ws.host.call(ws.host._pump)
        if end in {"cancel", "expire"}:
            assert ws.runs[middle]["status"] == ws.runs[child]["status"] == "failed"
            wait_for(lambda: ws.runs[ordinary]["status"] == "completed")
            assert len(seen) == 1 and "independent" in seen[0]
            assert not ws.host.call(lambda: ws.host.dispatcher.forecast(now()))
        else:
            if end == "success":
                wait_for(lambda: ws.runs[key]["status"] == "completed")
            wait_for(lambda: ws.chat(ordinary)[0]["scheduling"]["reason"] == "scheduled quota reserve")
            assert ws.runs[middle]["status"] == ws.runs[child]["status"] == "queued"
            assert len(seen) == int(end == "success")
    finally:
        ws.close()


@pytest.mark.parametrize("legacy", [False, True])
def test_new_link_after_failed_followup_requires_a_fresh_choice(settings, monkeypatch, seen, legacy):
    due = now() + timedelta(seconds=10)
    with closing(Workspace(settings)) as ws:
        key = ws.start(body(ws, "market", **_series(due, 3)))["id"]
        control(ws, key, "pause")
        first = _linked(ws, key, included_occurrence=1, release_at=due.isoformat())
        ack = ws.start(first)
        if legacy:
            def remove_pin():
                row = ws.runs[first["id"]]
                old = dict(row["scheduling"])
                old.pop("included_occurrence")
                ws.host._save(row, scheduling=old)

            ws.host.call(remove_pin)
    shift_clock(monkeypatch, seconds=150)
    with closing(Workspace(settings)) as ws:
        assert ws.runs[first["id"]]["status"] == "failed"
        assert "prior_occurrence" not in ws.index()["chats"][0]
        control(ws, key, "resume")
        wait_for(lambda: ws.runs[key]["status"] == "completed")
    with closing(Workspace(settings)) as ws:
        summary, = ws.index()["chats"]
        assert summary["prior_occurrence"] == key and summary["tail_invocation_id"] == first["id"]
        valid = dict(body(ws, "divide by four", included_occurrence=3), chat_id=key, include_previous=True,
                     expected_tail_id=key, expected_admission_revision=2, expected_tail_revision=1)
        for change in ({"scheduling": {}}, {"scheduling": {"included_occurrence": 1}},
                       {"expected_tail_revision": 2}, {"expected_admission_revision": 1}):
            stale = {**valid, **change}
            with pytest.raises(WorkspaceRequestError):
                ws.host.call(ws.host.check, stale)
            with pytest.raises(WorkspaceRequestError):
                ws.start(stale)
        assert len(seen) == 1
        assert ws.host.call(ws.host.check, valid)["scheduling"]["included_occurrence"] == 3
        accepted = ws.start(valid)
        wait_for(lambda: ws.runs[accepted["id"]]["status"] == "completed")
        assert len(seen) == 2 and "stock report 1" in seen[-1] and "specific revision" not in seen[-1]
        assert ws.start(first) == ack and ws.runs[first["id"]]["status"] == "failed"
        assert "prior_occurrence" not in ws.index()["chats"][0]
        with pytest.raises(WorkspaceRequestError, match="previous exchange changed"):
            ws.start(dict(valid, id="e" * 32, expected_admission_revision=3))
