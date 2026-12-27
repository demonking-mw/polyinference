"""Workspace checkpoint, chat ordering and overdue-start regressions."""

import asyncio
import multiprocessing
import os
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from test_workspace import answer, body, control, wait_for
from test_workspace import settings as settings

from polyinference.cli import reconcile_workspace
from polyinference.config import RuntimeConfig
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference, UnknownExecution
from polyinference.runtime.kernel import KernelRuntime
from polyinference.runtime.processes import Processes
from polyinference.scheduler.__main__ import serve
from polyinference.scheduler.workspace import ScheduledHost
from polyinference.ui_workspace import Workspace
from polyinference.ui_workspace_store import WorkspaceRequestError


def shift_clock(monkeypatch, **offset):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.now(tz) + timedelta(**offset)

    monkeypatch.setattr("polyinference.primitives.datetime", Clock)


@pytest.mark.parametrize("limit", ["stop_sending_at", "expires_at"])
@pytest.mark.parametrize("reopen", [False, True])
def test_paused_turn_cannot_regain_elapsed_window_after_clock_rollback(settings, monkeypatch, limit, reopen):
    from polyinference.runtime import mcp_deadline

    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(settings)
    try:
        start = now() + timedelta(seconds=10)
        window = {limit: (start + timedelta(minutes=1)).isoformat()}
        key = ws.start(body(ws, "shift", release_at=start.isoformat(), repeat="interval",
                            interval_minutes=480, timezone="UTC", count=2, **window))["id"]
        control(ws, key, "pause")
        shift_clock(monkeypatch, seconds=11)
        ws.host.call(ws.host._pump)
        assert ws.chat(key)[0]["scheduling"]["status"] == "paused"
        if reopen:
            ws.close()
        # Ninety seconds elapsed while wall time barely advanced.
        ticks = mcp_deadline.monotonic_ns
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: ticks() + 90_000_000_000)
        if reopen:
            ws = Workspace(settings)
        ws.host.call(ws.host._pump)
        first, following = ws.chat(key)
        assert first["status"] == "failed" and first["scheduling"]["sent"] is False
        assert following["scheduling"]["status"] == "scheduled"
        assert following["scheduling"]["occurrence"] == 2 and not calls
    finally:
        ws.close()


@pytest.mark.parametrize("limit,lookup,expected", [
    ("stop_sending_at", False, "completed"),
    ("stop_sending_at", True, "failed"),
    ("expires_at", False, "failed"),
])
def test_elapsed_window_distinguishes_collection_and_new_sends(settings, monkeypatch, limit, lookup, expected):
    from polyinference.runtime import mcp_deadline

    calls = []
    ticks = mcp_deadline.monotonic_ns

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: ticks() + 90_000_000_000)
        if lookup and len(calls) == 1:
            return {"text": '{"lookup":"source"}', "model": client.endpoint.model}
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        window = {limit: (now() + timedelta(minutes=1)).isoformat()}
        key = ws.start(dict(body(ws, "shift", **window), documents={"source": "report"}))["id"]
        wait_for(lambda: ws.runs[key]["status"] in {"completed", "failed"})
    with closing(Workspace(settings)) as ws:
        turn, = ws.chat(key)
        assert turn["status"] == expected and turn["answer"] == ("done" if expected == "completed" else None)
        assert calls == ["near"] and not ws.inspect_os()["holds"]
        item, = ws.host.call(ws.host.monitor)["items"]
        assert item["sent"] and item["attempts"] == 1 and not item["unsettled_attempts"]
        assert "monotonic_cutoff_ns" not in str(item) and "clock_domain" not in str(turn)


def test_calendar_reboot_keeps_unactivated_shifts_only(settings, monkeypatch):
    from polyinference.runtime import mcp_deadline

    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        start = now() + timedelta(seconds=10)
        key = ws.start(body(ws, "shift", release_at=start.isoformat(), repeat="interval",
                            interval_minutes=5, timezone="UTC", count=3))["id"]
        control(ws, key, "pause")
        shift_clock(monkeypatch, seconds=11)
        ws.host.call(ws.host._pump)
        assert ws.chat(key)[0]["scheduling"]["status"] == "paused"
    monkeypatch.setattr(mcp_deadline, "clock_domain", lambda: "second-boot")
    with closing(Workspace(settings)) as ws:
        first, following = ws.chat(key)
        assert first["status"] == "failed" and first["scheduling"]["sent"] is False
        assert following["scheduling"]["status"] == "scheduled" and not calls
    monkeypatch.setattr(mcp_deadline, "clock_domain", lambda: "third-boot")
    shift_clock(monkeypatch, minutes=6)
    serve(settings, once=True)
    with closing(Workspace(settings)) as ws:
        first, second, third = ws.chat(key)
        assert first["status"] == "failed"
        assert second["status"] == "completed" and second["answer"] == "done"
        assert third["scheduling"]["status"] == "scheduled" and calls == ["near"]


@pytest.mark.parametrize("committed", [False, True])
@pytest.mark.parametrize("change", ["accept", "top", "pause", "cancel"])
def test_uncertain_chat_command_stops_dispatch_and_respects_the_last_commit(
        settings, monkeypatch, change, committed):
    """Simulate a write failing on either side of commit while a reply is in flight."""
    calls, entered, release = [], threading.Event(), threading.Event()

    async def generate(client, messages, *_args, **_kwargs):
        label = "first" if "first job" in str(messages) else "waiting"
        calls.append(label)
        if label == "first":
            entered.set()
            await asyncio.to_thread(release.wait, 8)
        return answer(client, label)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        try:
            first = ws.start(body(ws, "first job", "low"))["id"]
            assert entered.wait(timeout=5)
            waiting = body(ws, "waiting job", "mid")
            second = waiting["id"]
            if change != "accept":
                ws.start(waiting)
                gate = ws.host.dispatcher
                wait_for(lambda: ws.host.call(lambda: any(t.job.id == second for t in gate.waiting.values())))

            operation = "publish" if change in {"accept", "top"} else "save"
            write = getattr(ws.host.store, operation)

            def interrupt(*args, **kwargs):
                setattr(ws.host.store, operation, write)
                if committed:
                    write(*args, **kwargs)
                raise OSError("acknowledgement unavailable")

            setattr(ws.host.store, operation, interrupt)
            with pytest.raises(OSError, match="acknowledgement"):
                if change == "accept":
                    ws.start(waiting)
                elif change == "top":
                    ws.host.call(ws.host.control, dict(state_root_id=ws.host.store.root_id, action="top", chat_id=second))
                else:
                    control(ws, first if change == "cancel" else second, change)
            assert ws.host.error and ws.host.dispatcher.unavailable
            release.set()
            wait_for(lambda: ws.host.call(lambda: first not in ws.host.tasks))
            assert calls == ["first"]
        finally:
            release.set()
    with closing(Workspace(settings)) as ws:
        assert (second in ws.runs) == (committed or change != "accept")
        assert ws.start(waiting)["id"] == second
        if change == "pause" and committed:
            assert ws.runs[second]["scheduling"]["paused"]
            control(ws, second, "resume")
        wait_for(lambda: ws.runs[second]["status"] == "completed")
        expected = "cancelled" if committed and change == "cancel" else "completed"
        assert ws.runs[first]["status"] == expected
        assert ws.runs[second]["scheduling"]["priority"] == ("top" if committed and change == "top" else "mid")
        assert calls == ["first", "waiting"]


@pytest.mark.parametrize("boundary", ["running", "answer"])
@pytest.mark.parametrize("committed", [False, True])
def test_workspace_recovers_interrupted_graph_write(settings, monkeypatch, boundary, committed):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "retained")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        request = body(ws, "one answer")
        key = request["id"]
        records = ws.host.runtime.records
        result_key = f"general-agents/invocations/{key}/result/simple"
        store = ws.host.store
        save, publish = store.save, records.put_once
        interrupted = threading.Event()
        close = ws.host.runtime.close_mcp_invocation
        closed = []

        async def cleanup(invocation):
            await close(invocation)
            closed.append(invocation)

        def save_turn(row):
            if row["status"] == "running" and not interrupted.is_set():
                if committed:
                    save(row)
                interrupted.set()
                raise sqlite3.OperationalError("running status interrupted")
            save(row)

        def publish_answer(name, value):
            if name == result_key and not interrupted.is_set():
                if committed:
                    publish(name, value)
                interrupted.set()
                raise OSError("answer publication interrupted")
            publish(name, value)

        monkeypatch.setattr(ws.host.runtime, "close_mcp_invocation", cleanup)
        if boundary == "running":
            monkeypatch.setattr(store, "save", save_turn)
        else:
            monkeypatch.setattr(records, "put_once", publish_answer)
        receipt = ws.start(request)
        assert interrupted.wait(5)
        wait_for(lambda: ws.host.call(lambda: key not in ws.host.tasks))
        assert calls == ([] if boundary == "running" else ["near"])
        assert ws.host.error and ws.host.dispatcher.unavailable
        assert closed == [key]
        turn, = ws.host.call(store.turns)
        assert not turn.get("terminal_error")
        assert turn["status"] == ("claimed" if boundary == "running" and not committed else "running")
        assert bool(ws.host.call(records.get, result_key)) == (boundary == "answer" and committed)
        with pytest.raises(WorkspaceRequestError):
            ws.start(body(ws, "unrelated request"))

    for _ in range(2):
        with closing(Workspace(settings)) as ws:
            assert ws.start(request) == receipt
            wait_for(lambda: ws.runs[key]["status"] in {"completed", "failed", "reconciliation"})
            turn, = ws.chat(key)
            assert (turn["status"], turn["answer"]) == ("completed", "retained")
            assert calls == ["near"] and not ws.inspect_os()["holds"]
            item, = ws.host.call(ws.host.monitor)["items"]
            assert item["attempts"] == 1 and not item["unsettled_attempts"]


@pytest.mark.parametrize("error", [TimeoutError, ConnectionError, ValueError])
def test_workspace_graph_failure_does_not_stop_the_writer(settings, monkeypatch, error):
    async def fail(io):
        raise error("graph step failed")

    async def generate(client, *_args, **_kwargs):
        return answer(client, "still available")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        with monkeypatch.context() as failure:
            failure.setattr("polyinference.scheduler.workspace.invoke", fail)
            key = ws.start(body(ws, "fails"))["id"]
            wait_for(lambda: ws.runs[key]["status"] == "failed" or ws.host.error)
            assert not ws.host.error and not ws.host.dispatcher.unavailable
            assert ws.runs[key]["terminal_error"]
        other = ws.start(body(ws, "independent request"))["id"]
        wait_for(lambda: ws.runs[other]["status"] == "completed")
        assert ws.runs[other]["answer"] == "still available"


@pytest.mark.parametrize("fault", ["admission", "completion"])
def test_failed_coordinator_fences_already_prepared_chat_until_reopen(settings, monkeypatch, fault):
    from polyinference.scheduler.routing import Observation, RoutingConfig

    settings = RoutingConfig.model_validate({
        **settings.model_dump(), "accounts": {"desk": {"available": False}},
        "routes": {"cloud": {"account": "desk"}},
    })
    calls = []
    entered = threading.Event()
    release = threading.Event()

    async def generate(client, messages, *_args, **_kwargs):
        name = "first" if "first job" in str(messages) else "second"
        calls.append(name)
        if name == "first":
            entered.set()
            await asyncio.to_thread(release.wait, 8)
        return answer(client, name)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        try:
            first = ws.start(body(ws, "first job", "mid"))["id"]
            assert entered.wait(timeout=5)
            second = ws.start(body(ws, "second job", "mid", binding="cloud"))["id"]
            gate = ws.host.dispatcher
            wait_for(lambda: ws.host.call(lambda: any(t.job.id == second for t in gate.waiting.values())))

            def interrupt(*args, **kwargs):
                raise OSError("workspace write interrupted")

            if fault == "admission":
                monkeypatch.setattr(ws.host, "_project_requests", interrupt)
                ws.host.call(ws.host.wake.set)
            else:
                save = ws.host.store.save

                def fail_first_result(row):
                    if row["id"] == first and row["status"] == "completed":
                        interrupt()
                    return save(row)

                monkeypatch.setattr(ws.host.store, "save", fail_first_result)
                release.set()
            wait_for(lambda: ws.host.error)
            def recover_account():
                gate.router.observe("desk", Observation(observed_at=now(), known_until=now() + timedelta(hours=1),
                                                        used=(), evidence_ref="available"), expected_revision=0)
                gate.wake()

            ws.host.call(recover_account)
            release.set()
            wait_for(lambda: ws.host.call(lambda: first not in ws.host.tasks))
            wait_for(lambda: calls != ["first"] or ws.host.call(lambda: gate.unavailable))
            assert calls == ["first"] and ws.host.call(lambda: gate.unavailable)
            assert ws.runs[second]["status"] == "claimed"
        finally:
            release.set()
    assert calls == ["first"]
    with closing(Workspace(settings)) as ws:
        wait_for(lambda: all(ws.runs[k]["status"] == "completed" for k in (first, second)))
        assert [ws.runs[k]["answer"] for k in (first, second)] == ["first", "second"]
        assert calls == ["first", "second"]


@pytest.mark.parametrize("peer", ["mid", "top"])
def test_ready_top_followup_after_a_chat_head_completes(settings, monkeypatch, peer):
    order, release = [], threading.Event()

    async def respond(client, messages, *_args, **_kwargs):
        text = str(messages)
        label = "follow" if "urgent correction" in text else "peer" if "other desk" in text else "original"
        order.append(label)
        if label == "original":
            assert await asyncio.to_thread(release.wait, 8)
        return answer(client, "revised")

    monkeypatch.setattr(HTTPInference, "generate", respond)
    with closing(Workspace(settings)) as ws:
        try:
            chat = ws.start(body(ws, "prepare stock totals"))["id"]
            wait_for(lambda: order == ["original"])
            follow = dict(body(ws, "urgent correction", "top"), chat_id=chat, action="queue",
                          target_invocation_id=chat, expected_admission_revision=1,
                          include_previous=True, expected_tail_id=chat, expected_tail_revision=1)
            ws.start(follow)
            other = ws.start(body(ws, "other desk", peer))["id"]
            gate = ws.host.dispatcher
            wait_for(lambda: ws.host.call(lambda: any(t.job.id == other for t in gate.waiting.values())))
        finally:
            release.set()
        wait_for(lambda: all(ws.runs[key]["status"] == "completed" for key in (chat, follow["id"], other)))
        assert order == ["original", "follow", "peer"]


def test_due_chat_heads_bind_top_followups_on_the_first_pass(settings, monkeypatch):
    async def respond(client, *_args, **_kwargs):
        return answer(client, "ready")

    monkeypatch.setattr(HTTPInference, "generate", respond)
    with closing(Workspace(settings)) as ws:
        due = (now() + timedelta(minutes=5)).isoformat()
        chat = ws.start(body(ws, "prepare notice", "mid", release_at=due))["id"]
        first = dict(body(ws, "change notice", "top", release_at=due), chat_id=chat, action="queue",
                     target_invocation_id=chat, expected_admission_revision=1,
                     include_previous=True, expected_tail_id=chat, expected_tail_revision=1)
        ws.start(first)
        second = dict(body(ws, "another change", "top", release_at=due), chat_id=chat,
                      expected_admission_revision=2, include_previous=True,
                      expected_tail_id=first["id"], expected_tail_revision=1)
        ws.start(second)

        def activate():
            shift_clock(monkeypatch, minutes=5, seconds=1)
            ws.host._pump()
            return ws.host.dispatcher.jobs[chat].top_followup

        assert ws.host.call(activate) == (first["id"], ws.runs[first["id"]]["scheduling"]["top_order"])
        wait_for(lambda: ws.chat(chat)[2]["answer"])
        assert [turn["answer"] for turn in ws.chat(chat)] == ["ready"] * 3


def test_late_chat_publication_cannot_spend_the_next_top_drivers_turn(settings, monkeypatch):
    from polyinference.scheduler import dispatch

    order, release = [], threading.Event()
    old_finish, old_drive = ScheduledHost._finish, ScheduledHost._drive
    clock = dispatch.perf_counter
    offset = 0

    async def respond(client, messages, *_args, **_kwargs):
        tag = "follow" if "revise" in str(messages) else "peer" if "checklist" in str(messages) else "notice"
        order.append(tag)
        if tag == "notice":
            assert await asyncio.to_thread(release.wait, 8)
        return answer(client, "ready")

    def publish(host, row, status, **kw):
        nonlocal offset
        result = old_finish(host, row, status, **kw)
        if row["text"] == "notice":
            # Simulate a slow synchronous commit. The follow-up becomes
            # eligible only once this answer is available.
            offset += dispatch.TOP_CALLBACK_SECONDS * 2
        return result

    async def prepare(host, row):
        if row["text"] == "revise":
            # Force a competing resource check before graph construction.
            host.dispatcher._pump()
            await asyncio.sleep(0)
        return await old_drive(host, row)

    monkeypatch.setattr(dispatch, "perf_counter", lambda: clock() + offset)
    monkeypatch.setattr(ScheduledHost, "_finish", publish)
    monkeypatch.setattr(ScheduledHost, "_drive", prepare)
    monkeypatch.setattr(HTTPInference, "generate", respond)
    with closing(Workspace(settings)) as ws:
        try:
            chat = ws.start(body(ws, "notice", "mid"))["id"]
            wait_for(lambda: order == ["notice"])
            follow = dict(body(ws, "revise", "top"), chat_id=chat, action="queue", target_invocation_id=chat,
                          expected_admission_revision=1, include_previous=True, expected_tail_id=chat,
                          expected_tail_revision=1)
            ws.start(follow)
            other = ws.start(body(ws, "checklist", "low"))["id"]
            gate = ws.host.dispatcher
            wait_for(lambda: ws.host.call(lambda: any(t.job.id == other for t in gate.waiting.values())))
        finally:
            release.set()
        wait_for(lambda: all(ws.runs[k]["status"] == "completed" for k in (chat, follow["id"], other)))
        assert order == ["notice", "follow", "peer"]


@pytest.mark.parametrize("peer", ["low", "top"])
def test_local_document_lookup_keeps_top_order_to_its_next_question(settings, monkeypatch, peer):
    order, release, waiting = [], threading.Event(), threading.Event()
    authorize = KernelRuntime._authorize_capability

    async def lookup(runtime, request, **options):
        if peer == "top":
            # A peer already waiting when the model returns may run before
            # the graph even requests a lookup. Compete during the read.
            waiting.set()
            assert await asyncio.to_thread(release.wait, 8)
        return await authorize(runtime, request, **options)

    async def respond(client, messages, *_args, **_kwargs):
        if "other desk" in str(messages):
            order.append("peer")
            return answer(client, "yes")
        if not order:
            order.append("decision")
            if peer == "low":
                waiting.set()
                assert await asyncio.to_thread(release.wait, 8)
            return {"model": client.endpoint.model, "text": '{"lookup":"Gate"}', "usage": {"total_tokens": 8}}
        assert "Amber" in str(messages)
        order.append("answer")
        return answer(client, "Amber")

    monkeypatch.setattr(KernelRuntime, "_authorize_capability", lookup)
    monkeypatch.setattr(HTTPInference, "generate", respond)
    with closing(Workspace(settings)) as ws:
        try:
            first = ws.start(dict(body(ws, "Gate correction", "top"), documents={"gate.txt": "Gate Amber"}))["id"]
            assert waiting.wait(6)
            other = ws.start(body(ws, "other desk", peer))["id"]
            gate = ws.host.dispatcher
            wait_for(lambda: ws.host.call(lambda: any(t.job.id == other for t in gate.waiting.values())))
        finally:
            release.set()
        wait_for(lambda: all(ws.runs[key]["status"] == "completed" for key in (first, other)))
        assert order == ["decision", "answer", "peer"]


@pytest.mark.parametrize("peer", ["mid", "top"])
def test_due_top_after_resource_wake_before_workspace_poll(settings, monkeypatch, peer):
    from polyinference.scheduler.routing import Observation, RoutingConfig

    order = []

    async def run(client, messages, *_args, **_kwargs):
        order.append("first" if "first turn" in str(messages) else "second")
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", run)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "accounts": {"desk": {"available": False}},
        "routes": {"local": {"account": "desk"}},
    })
    with closing(Workspace(config)) as ws:
        start = (now() + timedelta(minutes=1)).isoformat()
        first = ws.start(body(ws, "first turn", "top", release_at=start))["id"]
        second = ws.start(body(ws, "second turn", peer))["id"]
        gate = ws.host.dispatcher
        wait_for(lambda: ws.host.call(lambda: any(t.decision and t.decision.state == "wait"
                                                  for t in gate.waiting.values())))

        def recover():
            assert first not in ws.host.tasks
            shift_clock(monkeypatch, seconds=61)
            gate.router.observe("desk", Observation(observed_at=now(), known_until=now() + timedelta(hours=1),
                                                   used=(), evidence_ref="open"), expected_revision=0)
            gate._select()

        ws.host.call(recover)
        wait_for(lambda: all(ws.runs[key]["status"] == "completed" for key in (first, second)))
        assert order == ["first", "second"]


@pytest.mark.parametrize("condition", ["pause", "cancel", "demote", "scheduled", "earlier"])
def test_top_followup_cannot_hold_an_ineligible_place(settings, monkeypatch, condition):
    order, release = [], threading.Event()

    async def respond(client, messages, *_args, **_kwargs):
        label = "peer" if "other desk" in str(messages) else "follow" if "urgent correction" in str(messages) else "original"
        order.append(label)
        if label == "original":
            assert await asyncio.to_thread(release.wait, 8)
        return answer(client, "revised")

    monkeypatch.setattr(HTTPInference, "generate", respond)
    with closing(Workspace(settings)) as ws:
        try:
            chat = ws.start(body(ws, "prepare stock totals"))["id"]
            wait_for(lambda: order == ["original"])
            if condition == "earlier":
                other = ws.start(body(ws, "other desk", "top"))["id"]
            window = {"release_at": (now() + timedelta(minutes=3)).isoformat()} if condition == "scheduled" else {}
            follow = dict(body(ws, "urgent correction", "top", **window), chat_id=chat, action="queue",
                          target_invocation_id=chat, expected_admission_revision=1,
                          include_previous=True, expected_tail_id=chat, expected_tail_revision=1)
            key = ws.start(follow)["id"]
            gate = ws.host.dispatcher
            ws.host.call(ws.host._pump)
            if condition in {"pause", "cancel", "demote"}:
                assert gate.jobs[chat].top_followup[0] == key
                if condition == "demote":
                    control(ws, key, "priority", priority="mid")
                else:
                    control(ws, key, condition)
            if condition != "earlier":
                other = ws.start(body(ws, "other desk", "top"))["id"]
                ws.host.call(ws.host._pump)
                assert gate.jobs[chat].top_followup is None
            wait_for(lambda: ws.host.call(lambda: any(t.job.id == other for t in gate.waiting.values())))
        finally:
            release.set()
        wait_for(lambda: ws.runs[other]["status"] == "completed")
        assert order[:2] == ["original", "peer"]
        if condition in {"demote", "earlier"}:
            wait_for(lambda: ws.runs[key]["status"] == "completed")
            assert order == ["original", "peer", "follow"]
        else:
            assert key not in gate._top_callbacks and order == ["original", "peer"]


@pytest.mark.parametrize(("recovery", "workers"), [("observation", 1), ("window", 1), ("observation", 2)])
def test_deferred_top_precedes_post_send_top_when_account_recovers(settings, monkeypatch, recovery, workers):
    from polyinference.scheduler.routing import Observation, RoutingConfig

    calls = []
    names = [f"scheduled-{i}" for i in range(6)]

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(next(name for name in [*names, "promoted"] if name in str(messages)))
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    account = ({"available": False} if recovery == "observation" else
               {"windows": [{"seconds": 180, "limit": 30, "used": 30, "observed_at": now()}]})
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": workers,
        "local": {**settings.local.model_dump(), "max_inflight": workers}, "accounts": {"desk": account},
        "routes": {"local": {"account": "desk"}},
    })
    with closing(Workspace(config)) as ws:
        later = ws.start(body(ws, "promoted", "mid"))["id"]
        wait_for(lambda: ws.host.call(lambda: len(ws.host.dispatcher.waiting) == 1))
        start = (now() + timedelta(minutes=1)).isoformat()
        ids = [ws.start(body(ws, name, "top", release_at=start))["id"] for name in names]
        shift_clock(monkeypatch, seconds=61)
        ws.host.call(ws.host._pump)
        wait_for(lambda: ws.host.call(lambda: ids[-1] in ws.host.admission.deferred))
        control(ws, later, "priority", priority="top")
        wait_for(lambda: ws.host.call(lambda: len(ws.host.dispatcher.waiting) == workers + 1))
        # Only prepare the next grant's worth of calendar heads on this
        # blocked resource. The remaining turns keep their original order.
        assert ws.host.call(lambda: set(ws.host.tasks)) == {later, *ids[:workers]}
        assert not calls

        def recover():
            gate = ws.host.dispatcher
            if recovery == "observation":
                gate.router.observe("desk", Observation(observed_at=now(), known_until=now() + timedelta(hours=1),
                                                       used=(), evidence_ref="available"), expected_revision=0)
            else:
                shift_clock(monkeypatch, seconds=181)
            # The resource wake can precede the next workspace poll.
            gate.wake()
            ws.host.wake.set()

        ws.host.call(recover)
        wait_for(lambda: all(ws.runs[key]["status"] == "completed" for key in [*ids, later]), timeout=20)
        assert calls[-1] == "promoted"
        # Within a concurrent grant, transports may start in either order.
        for offset in range(0, len(names), workers):
            assert sorted(calls[offset:offset + workers]) == names[offset:offset + workers]


def test_pause_committed_before_signal_retains_credit_of_a_later_model_step(settings, monkeypatch):
    from polyinference.scheduler.routing import RoutingConfig

    calls = []

    async def generate(client, *args, **kwargs):
        calls.append(client.endpoint.model)
        return {"text": '{"lookup":"source"}', "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "accounts": {"desk": {"windows": [{"seconds": 3600, "limit": 1}]}},
        "routes": {"local": {"account": "desk"}},
    })
    with closing(Workspace(config)) as ws:
        key = ws.start(dict(body(ws, "Find source"), documents={"source.txt": "source one"}))["id"]
        wait_for(lambda: ws.chat(key)[0]["scheduling"]["reason"] == "account window")
        shift_clock(monkeypatch, seconds=5)
        before = ws.chat(key)[0]["scheduling"]["eligible_seconds"]
        assert 4 <= before < 20
        with monkeypatch.context() as patch:
            patch.setattr(ws.host, "_signal", lambda _row: None)
            control(ws, key, "pause")
        assert ws.runs[key]["scheduling"]["paused"]
    shift_clock(monkeypatch, seconds=130)
    with closing(Workspace(config)) as ws:
        assert ws.chat(key)[0]["scheduling"]["status"] == "paused"
        assert before <= ws.chat(key)[0]["scheduling"]["eligible_seconds"] < before + 5
        control(ws, key, "resume")
        wait_for(lambda: ws.chat(key)[0]["scheduling"]["reason"] == "account window")
        assert before <= ws.chat(key)[0]["scheduling"]["eligible_seconds"] < before + 10
        assert calls == ["near"]


def test_reconcile_local_effect_without_unrelated_remote_credentials(settings, monkeypatch):
    attempts = []

    async def disconnected(client, *_args, **_kwargs):
        attempts.append(client.endpoint.model)
        raise UnknownExecution("Fixture disconnected after submission", stage="reply")

    monkeypatch.setattr(HTTPInference, "generate", disconnected)
    monkeypatch.delenv("REMOTE_UNUSED_IN_TEST", raising=False)
    config = settings.model_copy(update={
        "cloud": settings.cloud.model_copy(update={"api_key_env": "REMOTE_UNUSED_IN_TEST"})})
    with closing(Workspace(config)) as ws:
        key = ws.start(body(ws, "local trace"))["id"]
        wait_for(lambda: ws.runs[key]["status"] == "reconciliation")
        source = ws.host.config_path
        records = ws.host.runtime.records
        operation, = ws.host.call(lambda: [
            value["request"]["operation_id"] for _, _, value in records.scan("effect/")
            if value["state"] == "uncertain"])

    with pytest.raises(ValueError, match="Supply bounded evidence"):
        asyncio.run(reconcile_workspace(source, operation, ""))
    asyncio.run(reconcile_workspace(source, operation, "The local fixture and its host have stopped."))
    with closing(Workspace(config)) as ws:
        assert ws.runs[key]["status"] == "failed" and not ws.inspect_os()["holds"]
        assert attempts == ["near"]


def _drain_once(config):
    stop = threading.Event()
    timeout = threading.Timer(10, stop.set)
    timeout.start()
    try:
        serve(config, once=True, stop=stop)
        assert not stop.is_set(), "The one-shot writer prevented offline reconciliation"
    finally:
        timeout.cancel()


def test_one_shot_yields_writer_for_reconciliation_with_a_waiting_turn(settings, monkeypatch, capsys):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if client.endpoint.model == "near":
            await asyncio.sleep(0.05)  # Let the other driver reach the worker gate.
            raise UnknownExecution("Fixture disconnected after submission", stage="reply")
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        due = (now() + timedelta(minutes=1)).isoformat()
        first = ws.start(body(ws, "interrupted", "top", release_at=due))["id"]
        other = ws.start(body(ws, "waiting", binding="cloud", release_at=due))["id"]
    shift_clock(monkeypatch, minutes=2)
    _drain_once(settings)
    assert "reconciliation" in capsys.readouterr().err
    with closing(Workspace(settings)) as ws:
        assert ws.runs[first]["status"] == "reconciliation"
        assert ws.runs[other]["status"] == "queued"
        cutoff = ws.runs[other]["cutoff"]
        assert calls == ["near"] and ws.inspect_os()["holds"]
        operation, = ws.host.call(ws.host.runtime.uncertain)
        source = ws.host.config_path

    asyncio.run(reconcile_workspace(source, operation, "The local fixture and its host have stopped."))
    _drain_once(settings)
    with closing(Workspace(settings)) as ws:
        assert ws.runs[first]["status"] == "failed"
        assert ws.runs[other]["answer"] == "done" and ws.runs[other]["cutoff"] == cutoff
        assert calls == ["near", "far"] and not ws.inspect_os()["holds"]


@pytest.mark.parametrize("workers", [1, 2])
def test_one_shot_scoped_search_hold_respects_other_workers(settings, monkeypatch, mcp_extra, capsys, workers):
    import httpx
    from test_builtin_web_search import search_peer

    from polyinference.scheduler.routing import RoutingConfig

    peer = search_peer()
    calls = []

    async def lose(_):
        raise httpx.ReadError("Lost lookup reply")

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if client.endpoint.model == "near":
            return {"text": '{"lookup":"fixture"}', "model": client.endpoint.model}
        return answer(client, "done")

    peer.on_call = lose
    peer.install(monkeypatch)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    recovery = now() + timedelta(minutes=2)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": workers, "builtin_web_search": True, "web_search_provider": "exa",
        "accounts": {"other": {"cooldown_until": recovery}},
        "routes": {"cloud": {"account": "other", "billing": "subscription"}},
    })
    with closing(Workspace(config)) as ws:
        first = ws.start(dict(body(ws, "first"), public_search=True))["id"]
        wait_for(lambda: ws.runs[first]["status"] == "reconciliation")
        assert not ws.index()["dispatch_blocked"]
        due = (recovery - timedelta(minutes=1)).isoformat()
        other = ws.start(dict(body(ws, "second", "top", release_at=due), public_search=True))["id"]
        independent = ws.start(body(ws, "independent", binding="cloud", release_at=due))["id"]
    shift_clock(monkeypatch, seconds=(recovery - now()).total_seconds() - 1)
    _drain_once(config)
    assert "reconciliation" in capsys.readouterr().err
    # A lost lookup retains its worker. With another worker, a model-only
    # chat must run through its cooldown even though the lookup pool is held.
    assert calls == (["near"] if workers == 1 else ["near", "near", "far"])
    with closing(Workspace(config)) as ws:
        assert ws.runs[independent]["answer"] == (None if workers == 1 else "done")
        assert ws.runs[other]["status"] in {"queued", "claimed", "running"}
        assert ws.inspect_os()["holds"] and peer.methods().count("tools/call") == 1


@pytest.mark.parametrize("pause", [False, True])
def test_shutdown_at_a_multistep_turn_drains_or_preserves_pause(settings, monkeypatch, pause):
    calls, draining = [], threading.Event()
    drain = ScheduledHost._drain

    async def closing_host(host):
        draining.set()
        await drain(host)

    async def generate(client, messages, *_args, **_kwargs):
        calls.append("queued" if "next request" in str(messages) else "active")
        if len(calls) == 1:
            assert await asyncio.to_thread(draining.wait, 5)
            return {"text": '{"lookup":"source"}', "model": client.endpoint.model}
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr(ScheduledHost, "_drain", closing_host)
    with closing(Workspace(settings)) as ws:
        active = ws.start(body(ws, "first request", binding="auto"))["id"]
        wait_for(lambda: calls)
        if pause:
            control(ws, active, "pause")
        queued = ws.start(body(ws, "next request"))["id"]
        wait_for(lambda: ws.host.call(lambda: bool(ws.host.dispatcher.waiting)))
        cutoff = ws.runs[active]["cutoff"]
    assert calls == (["active"] if pause else ["active", "active"])
    assert ws.runs[queued]["status"] == "queued"
    if not pause:
        assert ws.runs[active]["status"] == "completed"
    with closing(Workspace(settings)) as ws:
        wait_for(lambda: ws.chat(queued)[0]["answer"] == "done")
        view = ws.chat(active)[0]["scheduling"]
        assert view["sent"] is True and view["cutoff"] == cutoff
        if pause:
            assert view["status"] == "paused" and "resume" in view["actions"]
            control(ws, active, "resume")
        wait_for(lambda: ws.chat(active)[0]["answer"] == "done")
        assert calls.count("active") == 2 and calls.count("queued") == 1
        assert not ws.inspect_os()["holds"]


def test_stale_cancellation_cannot_apply_to_a_later_coalesced_shift(settings, monkeypatch):
    with closing(Workspace(settings)) as ws:
        start = now() + timedelta(seconds=10)
        key = ws.start(body(ws, "review", "low", release_at=start.isoformat(), count=6,
                            repeat="interval", interval_minutes=1, timezone="UTC"))["id"]
        control(ws, key, "pause")
        control(ws, key, "priority", priority="top")
        first = ws.chat(key)[0]["scheduling"]
        delayed = dict(state_root_id=ws.host.store.root_id, id=key, revision=first["revision"], action="cancel")
    shift_clock(monkeypatch, seconds=152)
    with closing(Workspace(settings)) as ws:
        current = ws.chat(key)[0]["scheduling"]
        assert current["occurrence"] == 3 and current["missed"] == 2 and current["status"] == "paused"
        with pytest.raises(WorkspaceRequestError, match="turn changed"):
            ws.host.call(ws.host.control, delayed)
        assert ws.chat(key)[0]["scheduling"]["priority"] == "top"
        control(ws, key, "cancel")
        stopped, upcoming = ws.chat(key)
        assert stopped["status"] == "cancelled" and stopped["scheduling"]["occurrence"] == 3
        assert upcoming["scheduling"]["occurrence"] == 4 and upcoming["scheduling"]["priority"] == "low"


def test_successor_skips_an_occupied_receipt_without_losing_repeats(settings, monkeypatch):
    from polyinference.primitives import canonical, digest

    with closing(Workspace(settings)) as ws:
        start = now() + timedelta(hours=1)
        key = ws.start(body(ws, "review", release_at=start.isoformat(), count=3, repeat="daily",
                            timezone="UTC"))["id"]
        reserved = digest(canonical(["repeat/1", key, 2]))[7:39]
        other = dict(body(ws, "other", release_at=start.isoformat()), id=reserved)
        receipt = ws.start(other)
        control(ws, key, "cancel")
        first, second = ws.chat(key)
        assert first["status"] == "cancelled" and second["scheduling"]["occurrence"] == 2
        assert second["id"] != reserved and ws.chat(reserved)[0]["text"] == "other"
    for _ in range(2):
        with closing(Workspace(settings)) as ws:
            assert ws.start(other) == receipt
            assert [r["id"] for r in ws.chat(key)] == [key, second["id"]]
            assert len(ws.host.call(ws.host.store.turns)) == 3


def test_repair_missing_successor_coalesces_before_activation(settings, monkeypatch):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    # Leave the same durable result as a crash just before successor creation.
    with monkeypatch.context() as cut:
        cut.setattr(ScheduledHost, "_continue_series", lambda *_: None)
        with closing(Workspace(settings)) as ws:
            receipt = ws.start(body(ws, "report", release_at=now().isoformat(), repeat="daily",
                                    timezone="UTC", count=5))
            wait_for(lambda: ws.chat(receipt["id"])[0]["answer"] == "done")
    shift_clock(monkeypatch, days=3, minutes=1)
    serve(settings, once=True)
    serve(settings, once=True)
    with closing(Workspace(settings)) as ws:
        assert calls == ["near", "near"]
        first, latest, future = ws.chat(receipt["id"])
        assert first["status"] == latest["status"] == "completed"
        assert latest["scheduling"]["occurrence"] == 4 and latest["scheduling"]["missed"] == 2
        assert future["scheduling"]["occurrence"] == 5 and future["scheduling"]["status"] == "scheduled"


def test_due_during_independent_turn_serializes_and_keeps_exact_dependency(settings, monkeypatch):
    calls, release = [], threading.Event()

    async def generate(client, messages, *_args, **_kwargs):
        text = str(messages)
        marker = next(key for key in ("dependent", "routine", "immediate") if key in text)
        calls.append(marker)
        if marker == "immediate":
            assert await asyncio.to_thread(release.wait, 5)
        if marker == "dependent":
            assert "reply to immediate" in text and "reply to routine" not in text
        return answer(client, "reply to " + marker)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings.model_copy(update={"max_workers": 2}))) as ws:
        try:
            chat = ws.start(body(ws, "routine", "high", release_at=(now() + timedelta(minutes=1)).isoformat()))["id"]
            prompt = dict(body(ws, "immediate", binding="cloud"), chat_id=chat, expected_admission_revision=1)
            ws.start(prompt)
            wait_for(lambda: calls)
            scheduled = ws.chat(chat)[0]["scheduling"]
            assert scheduled["next_event"] == scheduled["release_at"]
            ws.start(dict(body(ws, "dependent"), chat_id=chat, action="queue", target_invocation_id=prompt["id"],
                          expected_admission_revision=2, include_previous=True, expected_tail_id=prompt["id"]))
            shift_clock(monkeypatch, minutes=2)
            ws.host.call(ws.host._pump)
            assert ws.host.call(lambda: list(ws.host.tasks)) == [prompt["id"]]
            queued = ws.chat(chat)[0]["scheduling"]
            assert queued["status"] == "queued" and queued["next_event"] is None and queued["sent"] is False
        finally:
            release.set()
        wait_for(lambda: ws.chat(chat)[2]["answer"])
        assert calls == ["immediate", "routine", "dependent"]


def test_edit_during_claim_applies_only_to_successor_after_interrupted_publication(settings, monkeypatch):
    entered, release = threading.Event(), threading.Event()

    async def generate(client, messages, *_args, **_kwargs):
        entered.set()
        assert await asyncio.to_thread(release.wait, 15)
        return answer(client, "original answer")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    tomorrow = now() + timedelta(days=1)
    with monkeypatch.context() as cut:
        cut.setattr(ScheduledHost, "_continue_series", lambda *_: None)
        with closing(Workspace(settings)) as ws:
            key = ws.start(body(ws, "report", release_at=now().isoformat(), repeat="daily",
                                timezone="UTC", count=2))["id"]
            try:
                assert entered.wait(8)
                before = ws.runs[key]
                command = dict(state_root_id=ws.host.store.root_id, action="reschedule", request_id=uuid4().hex,
                               id=key, revision=1, occurrence=1, effective_occurrence=1, series_revision=1,
                               scheduling=dict(release_at=tomorrow.isoformat(), repeat="weekly",
                                               timezone="UTC", until_cancelled=True))
                with pytest.raises(WorkspaceRequestError):
                    ws.host.call(ws.host.control, command)
                receipt = ws.host.call(ws.host.control, dict(command, effective_occurrence=2))
                assert receipt["series_revision"] == 2
                assert ws.runs[key]["cutoff"] == before["cutoff"]
                for field in ("release_at", "expiry_clock", "count", "repeat"):
                    assert ws.runs[key]["scheduling"][field] == before["scheduling"][field]
            finally:
                release.set()
            wait_for(lambda: ws.chat(key)[0]["answer"] == "original answer")
    for _ in range(2):
        with closing(Workspace(settings)) as ws:
            first, following = ws.chat(key)
            assert first["answer"] == "original answer"
            assert following["scheduling"]["occurrence"] == 2
            assert following["scheduling"]["release_at"] == tomorrow.isoformat()
            assert following["scheduling"]["remaining"] is None and following["scheduling"]["repeat"] == "weekly"


def test_queued_revision_retains_exact_answer_and_fresh_file_across_quota_restart(settings, monkeypatch):
    from polyinference.scheduler.routing import RoutingConfig

    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "accounts": {"stock": {"windows": [{"seconds": 60, "limit": 3}]}},
        "routes": {"local": {"account": "stock"}},
    })
    first = "54 notebooks total, 40 display, 8 welcome, 6 replacements. Morgan, west door, 08:40. No order."
    revision = "The welcome packs now need 10 notebooks. Morgan will deliver to the south door."
    calls, release = [], threading.Event()

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(str(messages))
        if len(calls) == 1:
            assert await asyncio.to_thread(release.wait, 5)
        if len(calls) in (1, 3):
            return {"text": '{"lookup":"notebooks"}', "model": client.endpoint.model}
        return answer(client, first if len(calls) == 2 else "Display 38, down 2")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(config)) as ws:
        try:
            chat = ws.start(dict(body(ws, "Opening stock note"),
                                 documents={"opening.txt": "54 notebooks from west store"}))["id"]
            wait_for(lambda: calls)
            follow = dict(body(ws, "Revise display count"), chat_id=chat, action="queue",
                          target_invocation_id=chat, expected_admission_revision=1,
                          include_previous=True, expected_tail_id=chat, expected_tail_revision=1,
                          documents={"revision.txt": revision})
            ws.start(follow)
        finally:
            release.set()
        wait_for(lambda: ws.chat(chat)[-1]["scheduling"]["reason"] == "account window")
        assert len(calls) == 3 and first in calls[2]
        assert revision not in calls[1] and revision not in calls[2]
        updated, opening = ws.host.call(ws.host.monitor)["items"]
        assert "previous_reply_seconds" not in opening
        gap = datetime.fromisoformat(opening["finished_at"]) - datetime.fromisoformat(updated["created_at"])
        assert updated["previous_reply_seconds"] == round(gap.total_seconds(), 3)
        assert "after_reply_seconds" not in updated and "after_reply_seconds" not in opening
        assert 0 <= updated["model_receipt_seconds"] <= updated["age_seconds"]
    shift_clock(monkeypatch, seconds=65)
    with closing(Workspace(config)) as ws:
        wait_for(lambda: ws.chat(chat)[-1]["answer"] == "Display 38, down 2")
        assert len(calls) == 4
        assert all(value in calls[3] for value in (first, "Revise display count", "revision.txt", revision))
        assert "54 notebooks from west store" not in calls[3]
        assert len(ws.inspect(follow["id"])["processes"]) == 3
        reopened, _ = ws.host.call(ws.host.monitor)["items"]
        assert reopened["previous_reply_seconds"] == updated["previous_reply_seconds"]
        assert reopened["age_seconds"] - reopened["previous_reply_seconds"] >= 60
        elapsed = datetime.fromisoformat(reopened["finished_at"]) - datetime.fromisoformat(opening["finished_at"])
        assert reopened["after_reply_seconds"] == round(elapsed.total_seconds(), 3)
        assert ws.chat(chat)[-1]["scheduling"]["after_reply_seconds"] == reopened["after_reply_seconds"]
        assert 0 <= reopened["model_receipt_seconds"] < reopened["after_reply_seconds"] - 60


@pytest.mark.parametrize(("binding", "late", "can_recover", "expected"), [
    ("auto", True, True, "near"),
    ("auto", False, True, "far"),
    ("cloud", True, True, "far"),
    ("auto", True, False, "far"),
])
def test_reopen_avoids_retroactive_spend_but_respects_send_cutoffs_and_pins(
    settings, monkeypatch, binding, late, can_recover, expected,
):
    from polyinference.scheduler.routing import RoutingConfig

    sent = []

    async def generate(client, *args, **kwargs):
        sent.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    at = now()
    profile = RoutingConfig.model_validate({
        **settings.model_dump(),
        "cloud": {**settings.cloud.model_dump(), "estimated_microusd_per_token": 2},
        "accounts": {"device": {"cooldown_until": at + timedelta(minutes=10)}},
        "routes": {"local": {"account": "device"}, "cloud": {"output_tokens": 200}},
    })
    with closing(Workspace(profile)) as ws:
        request = body(ws, "Prepare the inventory", "high", binding=binding,
                       release_at=(at + timedelta(minutes=1)).isoformat(),
                       target_at=(at + timedelta(minutes=3)).isoformat(),
                       stop_sending_at=(at + timedelta(minutes=20 if can_recover else 7)).isoformat(),
                       expires_at=(at + timedelta(minutes=25)).isoformat())
        key = ws.start(request)["id"]
        assert not sent
    shift_clock(monkeypatch, minutes=4 if late else 2)
    with closing(Workspace(profile)) as ws:
        if expected == "near":
            wait_for(lambda: ws.chat(key)[0]["scheduling"]["status"] == "waiting")
            assert not sent
            shift_clock(monkeypatch, minutes=11)
            ws.host.call(ws.host.dispatcher.wake)
        wait_for(lambda: ws.runs[key]["status"] in {"completed", "failed"})
        assert ws.runs[key]["status"] == "completed"
        assert sent == [expected]
    with closing(Workspace(profile)) as ws:
        assert ws.runs[key]["answer"] == "done"
        assert sent == [expected]


def test_blocked_future_allows_independent_work_and_expires_without_dispatch(settings, monkeypatch):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    release = now() + timedelta(minutes=1)
    with closing(Workspace(settings)) as ws:
        chat = ws.start(body(ws, "scheduled", "high", release_at=release.isoformat(),
                             expires_at=(release + timedelta(minutes=2)).isoformat()))["id"]
        ws.host.call(lambda: ws.host._save(ws.runs[chat], config_pin="not-the-original"))
    with closing(Workspace(settings)) as ws:
        ws.host.call(ws.host._pump)
        assert ws.chat(chat)[0]["status"] == "blocked"
        assert chat not in ws.host.dispatcher.jobs
        ws.start(dict(body(ws, "immediate", binding="cloud"), chat_id=chat, expected_admission_revision=1))
        wait_for(lambda: ws.chat(chat)[1]["answer"] == "done", timeout=3)
        shift_clock(monkeypatch, minutes=2)
        ws.host.call(ws.host._pump)
        assert ws.chat(chat)[0]["status"] == "blocked" and not ws.host.tasks
        shift_clock(monkeypatch, minutes=4)
        ws.host.call(ws.host._pump)
        expired = ws.chat(chat)[0]["scheduling"]
        assert expired["status"] == "failed" and expired["sent"] is False
        assert calls == ["far"]


def _interrupt_before_effect(config, action):
    """Exit a disposable coordinator with a resident driver before the first handoff."""
    entered = threading.Event()

    async def stop_before_execute(*_args, **_kwargs):
        entered.set()
        await asyncio.Event().wait()

    if action == "admitted":
        admit = Processes.admit

        def stop_before_driver(processes, pid):
            admit(processes, pid)
            os._exit(73)

        Processes.admit = stop_before_driver

    KernelRuntime.execute = stop_before_execute
    ws = Workspace(RuntimeConfig.model_validate_json(config, context={"resolve_environment_capacity": False}))
    message = dict(body(ws, "interrupted"), id="a" * 32)
    ws.start(message)
    assert entered.wait(8)
    control(ws, message["id"], action)
    os._exit(73)


@pytest.mark.parametrize("action", ["pause", "cancel", "admitted"])
def test_interrupted_control_frees_settled_residency_without_losing_intent(settings, monkeypatch, action):
    child = multiprocessing.get_context("spawn").Process(
        target=_interrupt_before_effect, args=(settings.model_dump_json(), action))
    child.start()
    try:
        child.join(15)
        assert child.exitcode == 73
    finally:
        if child.is_alive():
            child.kill()
            child.join()
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        chat = "a" * 32
        if action == "admitted":
            wait_for(lambda: ws.chat(chat)[0]["status"] in {"reconciliation", "completed"})
            assert ws.chat(chat)[0]["answer"] == "done"
            assert calls == ["near"]
            return
        item = ws.chat(chat)[0]["scheduling"]
        assert item["status"] == ("paused" if action == "pause" else "cancelled")
        assert not ws.host.call(lambda: ws.host.dispatcher.router.claims)
        assert ws.host.call(lambda: not any(value["state"] == "resident" for _, _, value
                                            in ws.host.runtime.records.scan("process-residency/")))
        independent = ws.start(body(ws, "independent", "top", binding="cloud"))["id"]
        wait_for(lambda: ws.chat(independent)[0]["answer"] == "done")
        assert calls == ["far"]
        if action == "pause":
            control(ws, chat, "resume")
            wait_for(lambda: ws.chat(chat)[0]["answer"] == "done")
            assert calls == ["far", "near"]
        assert not ws.inspect_os()["holds"]


def test_paused_overdue_start_retains_cutoff_and_coalesced_identity(settings, monkeypatch):
    async def unexpected(*_args, **_kwargs):
        pytest.fail("Paused work must not dispatch")

    monkeypatch.setattr(HTTPInference, "generate", unexpected)
    with closing(Workspace(settings)) as ws:
        start = now() + timedelta(minutes=1)
        chat = ws.start(body(ws, "report", "high", release_at=start.isoformat(),
                             repeat="daily", count=4, timezone="UTC"))["id"]
        control(ws, chat, "pause")
        control(ws, chat, "priority", priority="top")
    shift_clock(monkeypatch, days=2, hours=3)
    with closing(Workspace(settings)) as ws:
        view = ws.chat(chat)[0]["scheduling"]
        assert view["status"] == "paused" and view["priority"] == "top"
        assert view["occurrence"] == 3 and view["missed"] == 2
        cutoff = view["cutoff"]
        assert datetime.fromisoformat(cutoff) > now()
    shift_clock(monkeypatch, days=2, hours=5)
    with closing(Workspace(settings)) as ws:
        expired, pending = ws.chat(chat)
        assert expired["cutoff"] == cutoff and expired["status"] == "failed"
        assert expired["scheduling"]["sent"] is False
        assert pending["scheduling"]["occurrence"] == 4 and pending["scheduling"]["status"] == "scheduled"


def test_follow_up_can_select_just_the_answered_occurrence_before_next_release(settings, monkeypatch):
    calls = []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(str(messages))
        return answer(client, f"Receipt {len(calls)}")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        request = body(ws, "report", "high", repeat="weekly", timezone="America/Toronto", count=3,
                       release_at=(now() - timedelta(minutes=1)).isoformat())
        chat = ws.start(request)["id"]
        wait_for(lambda: len(ws.chat(chat)) == 2)
        summary, = ws.index()["chats"]
        assert summary["prior_occurrence"] == chat != summary["tail_invocation_id"]
        assert summary["series_totals"]["answers"] == 1
        follow = dict(body(ws, "follow"), chat_id=chat, expected_admission_revision=2, include_previous=True,
                      expected_tail_id=chat, expected_tail_revision=1)
        ws.start(follow)
        wait_for(lambda: ws.chat(chat)[-1]["answer"] == "Receipt 2")
        assert len(calls) == 2 and "Receipt 1" in calls[1]
        assert ws.chat(chat)[1]["scheduling"]["status"] == "scheduled"
        with pytest.raises(WorkspaceRequestError, match="previous exchange changed"):
            ws.start(dict(follow, id="e" * 32, expected_admission_revision=3))


def test_legacy_queue_placeholder_preserves_revision_checks_for_new_drafts(settings, monkeypatch):
    async def generate(client, *_args, **_kwargs):
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        first = ws.start(body(ws, "starter"))["id"]
        wait_for(lambda: ws.chat(first)[0]["status"] == "completed")
        draft = dict(body(ws, "follow"), chat_id=first, target_invocation_id=first, action="queue",
                     include_previous=True, expected_tail_id=first)
        with pytest.raises(WorkspaceRequestError, match="chat changed"):
            ws.start(draft)
        legacy = {k: v for k, v in draft.items() if k != "scheduling"}
        accepted = ws.start(legacy)
        assert ws.start(legacy) == accepted
        wait_for(lambda: ws.chat(first)[-1]["answer"] == "done")
        for stale in (dict(legacy, id="e" * 32), dict(draft, id="d" * 32, include_previous=False,
                                                      expected_admission_revision=1)):
            with pytest.raises(WorkspaceRequestError, match="changed"):
                ws.start(stale)
        assert len(ws.chat(first)) == 2


def test_waiting_dependency_does_not_block_independent_current_turn(settings, monkeypatch):
    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        future = ws.start(body(ws, "future", release_at=(now() + timedelta(days=1)).isoformat()))["id"]
        ws.start(dict(body(ws, "dependent"), chat_id=future, expected_admission_revision=1,
                      include_previous=True, expected_tail_id=future))
        ws.start(dict(body(ws, "independent", binding="cloud"), chat_id=future, expected_admission_revision=2))
        wait_for(lambda: ws.chat(future)[2]["answer"] == "done")
        assert ws.chat(future)[1]["scheduling"]["reason"] == "Waiting for the included exchange"
        shift_clock(monkeypatch, seconds=37)
        _, pending, _ = ws.host.call(ws.host.monitor)["items"]
        assert pending["previous_reply_seconds"] == pending["age_seconds"] >= 37
        assert pending["wait_seconds"] == 0
        control(ws, future, "cancel")
        wait_for(lambda: ws.chat(future)[1]["status"] == "failed")
        assert "Previous exchange unavailable" in ws.chat(future)[1]["error"]
        _, stopped, _ = ws.host.call(ws.host.monitor)["items"]
        assert pending["age_seconds"] <= stopped["previous_reply_seconds"] <= stopped["age_seconds"]
        assert calls == ["far"]
