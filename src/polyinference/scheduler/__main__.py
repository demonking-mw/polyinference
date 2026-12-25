"""Run the same durable workspace without an HTTP listener."""

from __future__ import annotations

import argparse
import signal
import sys
import threading

from .. import scheduler_enabled
from ..cli import load_saved_credentials
from ..ui_workspace import Workspace
from .routing import load_config


class _Shutdown(threading.Event):
    """Remember a second interrupt even if the owner hasn't begun draining."""

    def __init__(self):
        super().__init__()
        self.force_requested = False
        self.host = None

    def request(self, sig, _frame):
        if not self.is_set():
            self.set()
        elif sig == signal.SIGINT and not self.force_requested:
            self.force_requested = True
            self._cancel()

    def begin_drain(self, workspace):
        # Fence queue promotion before cancelling an active turn. A second
        # interrupt may already have arrived while we were opening the host.
        with workspace.lock:
            workspace.closing = True
        self.host = workspace.host
        self._cancel()

    def _cancel(self):
        if self.force_requested and self.host is not None:
            # Further interrupts must not cancel the recording of a hold.
            host, self.host = self.host, None
            try:
                host.force_stop()
            except RuntimeError:
                # The coordinator may have finished between its loop check
                # and the thread-safe cancellation request.
                if not host.loop.is_closed():
                    raise


def _busy(host):
    host._pump()
    gate = host.dispatcher
    if gate.unavailable:
        raise RuntimeError("Scheduling unavailable. Reopen with the pinned policy.")
    if gate.active:
        return True
    reconciliation = host.dispatch_blocked or bool(host.workspace._blocked_run())
    barrier = host.dispatch_blocked or (reconciliation and gate.recovery.workers_held())
    blocked = gate.external_waits(barrier=barrier)
    if blocked is None or host.tasks.keys() - blocked.keys():
        return True
    reason = "unknown account availability"
    if not barrier and any(d.reason != reason for d in host.admission.deferred.values()):
        return True
    if reconciliation or "reconciliation" in blocked.values():
        print("An unresolved operation needs reconciliation. "
              "Check the workspace resource holds before reopening.", file=sys.stderr)
    if not barrier and (host.admission.deferred or reason in blocked.values()):
        print("Some work is waiting for verified account availability. "
              "Update the account observation and reopen the workspace.", file=sys.stderr)
    return False


def serve(config, *, once=False, sim_haiku=False, stop=None):
    stop = stop or threading.Event()
    if not scheduler_enabled():
        raise ValueError("The background runner requires scheduling to be enabled")
    workspace = Workspace(config, sim_haiku=sim_haiku)
    host = workspace.host

    try:
        if host.error:
            raise RuntimeError(host.error)
        while not stop.is_set():
            if host.error:
                raise RuntimeError(host.error)
            if once and not host.call(_busy, host):
                return
            stop.wait(0.1 if once else 1)
    finally:
        try:
            if isinstance(stop, _Shutdown):
                stop.begin_drain(workspace)
        finally:
            workspace.close()


def main():
    parser = argparse.ArgumentParser(description="Serve scheduled chat turns without a web listener")
    parser.add_argument("config", help="The workspace server's original runtime configuration")
    parser.add_argument("--once", action="store_true", help="Process due turns, then exit when idle")
    parser.add_argument("--sim-haiku", action="store_true")
    parser.add_argument("--web-search-provider", choices=("auto", "exa", "chatgpt"))
    args = parser.parse_args()
    load_saved_credentials()
    stop = _Shutdown()
    previous = {}
    try:
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous[sig] = signal.signal(sig, stop.request)
        config = load_config(args.config)
        if args.web_search_provider:
            config = config.model_copy(update={"web_search_provider": args.web_search_provider})
        serve(config, once=args.once, sim_haiku=args.sim_haiku, stop=stop)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    main()
