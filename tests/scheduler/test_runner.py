"""Interrupt the standalone runner without signalling the test process."""

import asyncio
import signal
import sys
import threading
from contextlib import closing
from datetime import timedelta
from types import SimpleNamespace

import pytest
from test_workspace import answer, body
from test_workspace import settings as settings
from test_workspace_resilience import shift_clock

from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler import __main__ as runner
from polyinference.scheduler.workspace import ScheduledHost
from polyinference.ui_workspace import Workspace


@pytest.mark.parametrize("once", [False, True])
@pytest.mark.parametrize("cancel", [False, True])
def test_headless_interrupt_during_drain(settings, monkeypatch, once, cancel):
    handlers, calls, forced = {}, [], []
    draining = asyncio.Event()
    drain = ScheduledHost._drain
    force = ScheduledHost.force_stop

    def install(sig, handler):
        previous = handlers.get(sig)
        handlers[sig] = handler
        return previous

    def interrupt():
        handlers[signal.SIGINT](signal.SIGINT, None)

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            interrupt()
            await asyncio.wait_for(draining.wait(), 5)
            if cancel:
                # A broken second interrupt times out instead of hanging pytest.
                await asyncio.sleep(2)
        return answer(client, "done")

    def force_once(host):
        forced.append(host.stopping)
        force(host)

    async def on_drain(host):
        draining.set()
        if cancel:
            interrupt()
            interrupt()
        await drain(host)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        at = (now() + timedelta(minutes=1)).isoformat()
        active = ws.start(body(ws, "first", release_at=at))["id"]
        queued = ws.start(body(ws, "second", binding="cloud", release_at=at))["id"]
    shift_clock(monkeypatch, minutes=2)
    with monkeypatch.context() as cli:
        cli.setattr(sys, "argv", ["runner", "fixture"] + (["--once"] if once else []))
        cli.setattr(signal, "signal", install)
        cli.setattr(runner, "load_saved_credentials", lambda: None)
        cli.setattr(runner, "load_config", lambda _: settings)
        cli.setattr(ScheduledHost, "_drain", on_drain)
        cli.setattr(ScheduledHost, "force_stop", force_once)
        runner.main()
    assert handlers == {signal.SIGINT: None, signal.SIGTERM: None}
    assert calls == ["near"]
    assert forced == ([True] if cancel else [])
    runner.serve(settings, once=True)
    with closing(Workspace(settings)) as ws:
        if cancel:
            assert ws.runs[active]["status"] == "reconciliation"
            assert ws.inspect_os()["unresolved"]
            assert ws.runs[queued]["status"] == "queued"
            assert calls == ["near"]
        else:
            assert ws.runs[active]["answer"] == ws.runs[queued]["answer"] == "done"
            assert not ws.inspect_os()["unresolved"]
            assert calls == ["near", "far"]


@pytest.mark.parametrize("early", [True, False])
def test_interrupt_at_drain_boundary(early):
    stop = runner._Shutdown()
    forced = []

    def cancel():
        assert workspace.closing
        forced.append(True)
        if not early:
            # The loop closed after force_stop checked it.
            raise RuntimeError("Event loop is closed")

    host = SimpleNamespace(force_stop=cancel, loop=SimpleNamespace(is_closed=lambda: not early))
    workspace = SimpleNamespace(lock=threading.RLock(), host=host, closing=False)
    stop.request(signal.SIGTERM, None)
    stop.request(signal.SIGTERM, None)
    assert stop.is_set() and not stop.force_requested
    if early:
        stop.request(signal.SIGINT, None)
    stop.begin_drain(workspace)
    assert forced == ([True] if early else [])
    stop.request(signal.SIGINT, None)
    assert forced == [True]
