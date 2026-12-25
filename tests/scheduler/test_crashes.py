"""Crash a disposable managed workspace at actual journal and transport boundaries."""

import asyncio
import json
import multiprocessing
import os
import signal
import threading
from contextlib import closing
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from polyinference.config import Endpoint, RuntimeConfig
from polyinference.primitives import canonical, digest, now
from polyinference.runtime.kernel import KernelRuntime
from polyinference.scheduler.__main__ import serve
from polyinference.scheduler.managed import ManagedIO
from polyinference.scheduler.workspace import ScheduledHost
from polyinference.ui_workspace import Workspace
from polyinference.ui_workspace_store import WorkspaceRequestError, WorkspaceStore

MESSAGE = "a" * 32
CRASH = 73


@pytest.fixture
def peer(tmp_path, monkeypatch):
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "on")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    calls = []
    received, reply = threading.Event(), threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append(request["model"])
            received.set()
            if not reply.wait(20):
                return
            data = json.dumps({
                "model": request["model"],
                "choices": [{"message": {"role": "assistant", "content": '{"final":"report ready"}'},
                             "finish_reason": "stop"}],
                "usage": {"total_tokens": 20},
            }).encode()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except (ConnectionResetError, BrokenPipeError):
                pass  # A peer can finish after the submitting host has died.

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/v1"
        config = RuntimeConfig(
            repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "workspace"),
            local=Endpoint(model="near", inference_location="local", base_url=url),
            cloud=Endpoint(model="far", inference_location="cloud", base_url=url),
            role_bindings={"general": "local", "local": "local", "cloud": "cloud"},
            max_workers=1, prepare_repository=False, model_call_retries=0, builtin_web_search=False,
        )
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield config, calls, received, reply
        finally:
            reply.set()
            server.shutdown()
            thread.join()


def _child(config, message, cut, control):
    """Only this spawned child installs hooks. Exit without unwinding any finally blocks."""
    if cut in {"accepted", "successor"}:
        accept = WorkspaceStore.accept

        def after_commit(self, row, *args, **kwargs):
            accept(self, row, *args, **kwargs)
            if (row["id"] == MESSAGE) == (cut == "accepted"):
                os._exit(CRASH)

        WorkspaceStore.accept = after_commit
    elif cut == "claimed":
        async def before_driver(self, row):
            assert row["status"] == "claimed"
            os._exit(CRASH)

        ScheduledHost._drive = before_driver
    elif cut in {"registered", "settled"}:
        execute = KernelRuntime.execute

        async def at_effect(self, request, *args, **kwargs):
            assert request.payload.kind == "model_query"
            if cut == "registered":
                os._exit(CRASH)
            result = await execute(self, request, *args, **kwargs)
            assert result.state == "succeeded"
            os._exit(CRASH)

        KernelRuntime.execute = at_effect
    elif cut == "completed":
        model = ManagedIO._model

        async def before_graph(self, *args, **kwargs):
            await model(self, *args, **kwargs)
            os._exit(CRASH)

        ManagedIO._model = before_graph
    elif cut in {"answer", "cancelled"}:
        def before_projection(self, row, status, **details):
            assert status == "completed" and details["answer"] == "report ready"
            assert self.runtime.records.get(f"general-agents/invocations/{MESSAGE}/result/simple")
            os._exit(CRASH)

        ScheduledHost._finish = before_projection
    elif cut == "projected":
        def before_successor(self, row):
            assert row["status"] == "completed"
            os._exit(CRASH)

        ScheduledHost._continue_series = before_successor

    workspace = Workspace(RuntimeConfig.model_validate_json(config, context={"resolve_environment_capacity": False}))
    assert workspace.host.managed and not workspace.host.error
    workspace.start(message)
    if cut == "cancelled":
        # A real operator action while the HTTP peer still owns the generation.
        assert control.recv() == "cancel"
        workspace.host.call(workspace.host.control, dict(
            id=MESSAGE, state_root_id=workspace.host.store.root_id, action="cancel_series", revision=1))
        control.send("cancelled")
    threading.Event().wait(20)
    os._exit(74)  # The requested transition never happened.


def _crash(peer, cut, *, shifts=False):
    config, _, received, reply = peer
    config.state_path.mkdir()
    empty = WorkspaceStore(config.state_path, config.tuning.sqlite_timeout_seconds)
    with closing(empty.db):
        start = now()
        message = dict(id=MESSAGE, state_root_id=empty.root_id, api_version=2,
                       action="send", expected_admission_revision=0, text="Produce a report", agent="simple",
                       documents={"source": "retained input"}, models={"general": "local"},
                       scheduling=dict(priority="high", release_at=start.isoformat(), repeat="daily",
                                       stop_sending_at=(start + timedelta(minutes=1)).isoformat(),
                                       expires_at=(start + timedelta(minutes=5)).isoformat(),
                                       count=3, timezone="UTC"))
        if shifts:
            message["scheduling"].update(repeat="interval", interval_minutes=480, count=6)
    if cut not in {"received", "cancelled"}:
        reply.set()
    ctx = multiprocessing.get_context("spawn")
    parent, control = ctx.Pipe()
    child = ctx.Process(target=_child, args=(config.model_dump_json(), message, cut, control))
    child.start()
    control.close()
    try:
        if cut in {"received", "cancelled"}:
            assert received.wait(15), "Peer never observed a request"
        if cut == "cancelled":
            parent.send("cancel")
            assert parent.poll(5) and parent.recv() == "cancelled"
            reply.set()
        elif cut == "received":
            child.kill()
        child.join(15)
        assert child.exitcode == (-signal.SIGKILL if cut == "received" else CRASH)
    finally:
        parent.close()
        if child.is_alive():
            child.kill()
            child.join()
        reply.set()
    store = WorkspaceStore(config.state_path, config.tuning.sqlite_timeout_seconds)
    with closing(store.db):
        rows = store.turns()
        fingerprint, ack = store.submission(MESSAGE)
        assert fingerprint == digest(canonical(message))
        assert len(rows) == (2 if cut == "successor" else 1)
        assert rows[0]["status"] == {
            "accepted": "queued", "claimed": "claimed", "projected": "completed", "successor": "completed",
        }.get(cut, "running")
        return message, json.loads(ack), rows[0]["cutoff"]


def _offline(monkeypatch, minutes):
    """Advance only the wall clock between processes. Keep the OS and scheduler on the same clock."""
    class RestartClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.now(tz) + timedelta(minutes=minutes)

    monkeypatch.setattr("polyinference.primitives.datetime", RestartClock)


def _run_due(config):
    stop = threading.Event()
    timeout = threading.Timer(10, stop.set)
    timeout.start()
    try:
        serve(config, once=True, stop=stop)
        assert not stop.is_set(), "Background recovery failed to become idle"
    finally:
        timeout.cancel()
        timeout.join()


@pytest.mark.parametrize("cut", ["accepted", "claimed", "registered", "settled", "completed",
                                 "answer", "projected", "successor"])
def test_recover_recurring_turn_once(peer, cut, monkeypatch):
    config, calls, _, _ = peer
    message, ack, cutoff = _crash(peer, cut)
    if cut in {"accepted", "claimed", "registered"}:
        assert calls == []
        with monkeypatch.context() as direct:
            direct.setenv("POLYINFERENCE_SCHEDULER", "off")
            with closing(Workspace(config)) as ws:
                assert not ws.host.managed and not ws.host.error
                ws.host.call(ws.host._pump)
                assert not ws.host.tasks and ws.chat(MESSAGE)[0]["status"] == "queued"
        assert calls == []
    else:
        assert calls == ["near"]

    if cut in {"settled", "completed"}:
        _offline(monkeypatch, minutes=2)
        assert datetime.fromisoformat(message["scheduling"]["stop_sending_at"]) < now() < datetime.fromisoformat(cutoff)
    _run_due(config)
    successor = digest(canonical(["repeat/1", MESSAGE, 2]))[7:39]
    for _ in range(2):
        with closing(Workspace(config)) as ws:
            assert not ws.host.error
            assert ws.start(message) == ack
            with pytest.raises(WorkspaceRequestError, match="different inputs"):
                ws.start({**message, "text": "Changed after crash"})
            first, following = ws.chat(MESSAGE)
            assert first["status"] == "completed" and first["answer"] == "report ready"
            assert first["cutoff"] == cutoff and first["completed_requests"] == 1
            assert following["scheduling"]["status"] == "scheduled"
            assert following["scheduling"]["occurrence"] == 2 and following["scheduling"]["remaining"] == 1
            assert following["id"] == successor
            assert ws.host.call(ws.host.store.turns)[1]["input_documents"] == message["documents"]
            item = next(r for r in ws.host.call(ws.host.monitor)["items"] if r["id"] == MESSAGE)
            assert item["attempts"] == 1 and item["unsettled_attempts"] == 0 and item["sent"] is True
            assert not ws.inspect_os()["holds"]
        assert calls == ["near"]


@pytest.mark.parametrize("cut", ["accepted", "claimed", "registered", "settled", "completed",
                                 "answer", "projected", "successor"])
def test_shift_crash_reopens_only_latest_due_occurrence(peer, cut, monkeypatch):
    config, calls, _, _ = peer
    message, ack, cutoff = _crash(peer, cut, shifts=True)
    initial = list(calls)
    _offline(monkeypatch, minutes=24 * 60)
    _run_due(config)
    _run_due(config)
    start = datetime.fromisoformat(message["scheduling"]["release_at"])
    for _ in range(2):
        with closing(Workspace(config)) as ws:
            assert not ws.host.error and ws.start(message) == ack
            first, current, future = ws.chat(MESSAGE)
            assert first["cutoff"] == cutoff and first["status"] in {"failed", "completed"}
            assert current["status"] == "completed" and current["answer"] == "report ready"
            assert current["id"] == digest(canonical(["repeat/1", MESSAGE, 2]))[7:39]
            assert current["scheduling"]["occurrence"] == 4 and current["scheduling"]["missed"] == 2
            assert datetime.fromisoformat(current["scheduling"]["release_at"]) == start + timedelta(days=1)
            assert datetime.fromisoformat(current["cutoff"]) == datetime.fromisoformat(cutoff) + timedelta(days=1)
            assert future["scheduling"]["status"] == "scheduled"
            assert future["scheduling"]["occurrence"] == 5 and future["scheduling"]["remaining"] == 1
            assert future["id"] == digest(canonical(["repeat/1", MESSAGE, 5]))[7:39]
            assert not ws.inspect_os()["holds"]
        assert calls == initial + ["near"]


@pytest.mark.parametrize("cut, minutes", [("accepted", 6), ("registered", 2)])
def test_overdue_unsent_turn_expires_without_losing_series(peer, monkeypatch, cut, minutes):
    config, calls, _, _ = peer
    message, ack, cutoff = _crash(peer, cut)
    _offline(monkeypatch, minutes)
    _run_due(config)
    for _ in range(2):
        with closing(Workspace(config)) as ws:
            assert not ws.host.error and ws.start(message) == ack
            turn, following = ws.chat(MESSAGE)
            assert turn["status"] == "failed" and turn["cutoff"] == cutoff
            assert following["scheduling"]["status"] == "scheduled"
            assert following["scheduling"]["occurrence"] == 2
            assert not ws.inspect_os()["holds"]
        assert calls == []


def test_direct_reopen_cannot_override_managed_cancellation(peer, monkeypatch):
    config, calls, _, _ = peer
    message, ack, _ = _crash(peer, "cancelled")
    with monkeypatch.context() as direct:
        direct.setenv("POLYINFERENCE_SCHEDULER", "off")
        with closing(Workspace(config)) as ws:
            assert not ws.host.managed and not ws.host.error
            ws.host.call(ws.host._pump)
            assert not ws.host.tasks
    for _ in range(2):
        with closing(Workspace(config)) as ws:
            assert not ws.host.error and ws.start(message) == ack
            turn, = ws.chat(MESSAGE)
            assert turn["status"] == "cancelled" and turn["answer"] is None
            assert ws.inspect_os()["effect_counts"] == {"succeeded": 1}
        assert calls == ["near"]


async def _interrupted_batch(raw, at, crash):
    from polyinference.scheduler.batch import HostProgram, Workflow, WorkStep, open_managed_batch
    from polyinference.scheduler.dispatch import Dispatcher
    from polyinference.scheduler.routing import Observation, RoutingConfig

    order = []
    config = RoutingConfig.model_validate_json(raw)
    release = {"not_before": (at + timedelta(seconds=30)).isoformat()}
    clock = at if crash else at + timedelta(seconds=31)
    top = {"priority": "top"}

    async def compute(task, documents, inputs):
        order.append(task)
        return task

    programs = {
        "ordinary": HostProgram("1", compute),
        "review": Workflow("1", (WorkStep("seed", prompt="Prepare a report.", role="local"),
                                 WorkStep("finish", ("seed",), compute=compute)), "finish"),
    }
    rows = [dict(id=f"wait-{i}", task="Later", design="simple", binding="local", documents={},
                 preferences=top, step_preferences={"decide-0": release}) for i in range(4)]
    rows.extend([dict(id="older", task="older", design="host", program="review", preferences=top,
                      step_preferences={"finish": release}),
                 dict(id="newer", task="newer", design="host", program="ordinary", preferences=top,
                      step_preferences={"run": release})])
    async with open_managed_batch(config, rows, programs=programs,
                                  controller_factory=lambda rt: Dispatcher(rt, clock=lambda: clock)) as batch:
        if crash:
            async with asyncio.timeout(8):
                while not any(t.step == "finish" for t in batch.dispatcher.waiting.values()):
                    await asyncio.sleep(.01)
            assert batch.records.get("scheduler/workflow/older/seed")
            batch.dispatcher.router.observe("offline", Observation(
                observed_at=at, known_until=at + timedelta(hours=1), evidence_ref="offline",
                available=False, used=()), expected_revision=0)
            os._exit(CRASH)
        results = await asyncio.wait_for(batch.wait(until_blocked=True), 10)
    assert all(row["blocker"] == "unknown account availability" for row in results[:-2])
    assert [row["answer"] for row in results[-2:]] == ["older", "newer"]
    return order


def _batch_child(raw, at):
    asyncio.run(_interrupted_batch(raw, at, True))


def test_recover_top_before_later_work_when_original_route_goes_offline(peer):
    from polyinference.scheduler.routing import RoutingConfig

    config, calls, _, reply = peer
    raw = RoutingConfig.model_validate({
        **config.model_dump(), "routes": {"local": {"account": "offline"}},
        "accounts": {"offline": {"available": True}},
    }).model_dump_json()
    reply.set()
    at = now()
    child = multiprocessing.get_context("spawn").Process(target=_batch_child, args=(raw, at))
    child.start()
    try:
        child.join(15)
        assert child.exitcode == CRASH
    finally:
        if child.is_alive():
            child.kill()
            child.join()
    assert calls == ["near"]
    assert asyncio.run(_interrupted_batch(raw, at, False)) == ["older", "newer"]
    assert asyncio.run(_interrupted_batch(raw, at, False)) == []
    assert calls == ["near"]


def test_peer_received_before_crash_keeps_inference_hold(peer, monkeypatch):
    config, calls, _, _ = peer
    message, ack, cutoff = _crash(peer, "received")
    _offline(monkeypatch, minutes=6)  # Expiry cannot release an uncertain physical attempt.
    for _ in range(2):
        with closing(Workspace(config)) as ws:
            assert not ws.host.error and ws.start(message) == ack
            ws.host.call(ws.host._pump)
            turn, = ws.chat(MESSAGE)
            assert turn["status"] == "reconciliation" and turn["cutoff"] == cutoff
            assert ws.index()["dispatch_blocked"]
            view = ws.inspect_os()
            effect, = view["unresolved"]
            assert view["holds"] and effect["recovery_kind"] == "inference"
            item, = ws.host.call(ws.host.monitor)["items"]
            assert item["attempts"] == item["unsettled_attempts"] == 1
            assert not ws.host.tasks
        assert calls == ["near"]
