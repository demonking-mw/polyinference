"""Read subscription counters only. No turn, prompt, token, account ID or billing grant."""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory

REFRESH = timedelta(seconds=60)
RETRY = timedelta(seconds=20)


@dataclass(frozen=True)
class PlanWindow:
    minutes: int
    percent: float
    reset: datetime


@dataclass(frozen=True)
class Plan:
    observed: datetime
    windows: tuple[PlanWindow, ...]
    allowed: bool

    @property
    def refresh(self):
        return min(self.observed + REFRESH, *(w.reset for w in self.windows))

    def blocked_until(self, at):
        if at < self.observed or at >= self.refresh:
            return at + RETRY
        exhausted = [w.reset for w in self.windows if w.percent >= 100]
        if exhausted:
            return max(exhausted)
        return None if self.allowed else self.refresh


def parse_plan(payload, at):
    groups = payload.get("rateLimitsByLimitId") or {}
    group = groups.get("codex") if groups else payload.get("rateLimits")
    if not isinstance(group, dict) or group.get("limitId") not in (None, "codex"):
        raise ValueError("Missing Codex subscription limits")
    windows = []
    for name in ("primary", "secondary"):
        item = group.get(name)
        if item is None:
            continue
        pct, minutes, reset = (item[k] for k in ("usedPercent", "windowDurationMins", "resetsAt"))
        if (type(pct) not in (float, int) or not 0 <= pct <= 100 or type(minutes) is not int
                or minutes <= 0 or type(reset) is not int):
            raise ValueError("Invalid Codex window")
        until = datetime.fromtimestamp(reset, timezone.utc)
        if until <= at:
            raise ValueError("Expired Codex observation")
        windows.append(PlanWindow(minutes, pct, until))
    if not windows:
        raise ValueError("No usable Codex window")
    allowed = all(item.get("ordinaryUsageAllowed", True) is True and not item.get("rateLimitReachedType")
                  for item in (payload, group))
    return Plan(at, tuple(windows), allowed)


async def read_plan(command, clock):
    """Use the same signed-in CLI as inference, in a directory with no project configuration."""
    environment = {k: v for k, v in os.environ.items()
                   if k not in {"OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"}}
    with TemporaryDirectory() as cwd:
        proc = await asyncio.create_subprocess_exec(
            *command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, env=environment, cwd=cwd, limit=1024 * 1024)

        async def send(data):
            proc.stdin.write(json.dumps(data).encode() + b"\n")
            await proc.stdin.drain()

        async def rpc(number, method, params):
            await send({"id": number, "method": method, "params": params})
            while line := await proc.stdout.readline():
                response = json.loads(line)
                if response.get("id") == number and "method" not in response:
                    return response["result"]
            raise ValueError("Codex CLI closed before returning usage")

        try:
            await rpc(1, "initialize", {"clientInfo": {"name": "polyinference", "version": "1.0"},
                                        "capabilities": {"experimentalApi": True}})
            await send({"method": "initialized", "params": {}})
            identity = await rpc(2, "account/read", {"refreshToken": False})
            if (identity.get("account") or {}).get("type") != "chatgpt":
                raise ValueError("A subscription login is required")
            return parse_plan(await rpc(3, "account/rateLimits/read", {}), clock())
        finally:
            if proc.returncode is None:
                try:
                    proc.terminate()
                except ProcessLookupError:
                    pass
            try:
                await asyncio.wait_for(proc.wait(), 1)
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                await proc.wait()


class PlanMonitor:
    """One bounded background read per configured CLI, irrespective of model count."""

    def __init__(self, router):
        self.router = router
        self.commands = {tuple(n.endpoint.command) for n in router.nodes.values() if n.limits.codex_plan}

    async def refresh(self):
        await asyncio.gather(*(self.update(cmd) for cmd in self.commands))

    def next_delay(self):
        # Start the next read before the one-minute freshness boundary. A
        # reset is different. Wait for it to pass, then require new evidence.
        at = self.router.clock()
        delay = min((min(n.plan.refresh, n.plan.observed + REFRESH - timedelta(seconds=12)) - at
                     if n.plan else RETRY)
                    for n in self.router.nodes.values() if n.limits.codex_plan)
        return max(1, delay.total_seconds())

    async def poll(self, wake):
        while True:
            await asyncio.sleep(self.next_delay())
            await self.refresh()
            wake()

    async def update(self, command):
        try:
            plan = await asyncio.wait_for(read_plan(command, self.router.clock), 10)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, asyncio.TimeoutError):
            plan = None
        for name, node in self.router.nodes.items():
            if node.limits.codex_plan and tuple(node.endpoint.command) == command:
                self.router.nodes[name] = replace(node, plan=plan)
        self.router.observations.generation += 1
