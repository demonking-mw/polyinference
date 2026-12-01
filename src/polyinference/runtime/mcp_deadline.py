"""A durable MCP deadline shared by the coordinator and its local workers."""

import asyncio
import os
import subprocess
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from time import monotonic_ns

from ..primitives import now

POLL_SECONDS = 0.5
_NANOSECONDS = 1_000_000_000


@lru_cache(maxsize=1)
def clock_domain():
    try:
        if sys.platform.startswith("linux"):
            identity = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        elif sys.platform == "darwin":
            identity = subprocess.check_output(
                ["/usr/sbin/sysctl", "-n", "kern.bootsessionuuid"], text=True, timeout=1,
            ).strip()
        else:
            identity = ""
        if identity:
            return str(uuid.UUID(identity))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return f"process:{os.getpid()}:{uuid.uuid4()}"


@dataclass(frozen=True)
class MCPDeadline:
    cutoff: datetime
    domain: str
    monotonic_cutoff_ns: int

    @classmethod
    def start(cls, cutoff, *, recorded_at=None):
        sampled_ticks = monotonic_ns()
        sampled = now()
        remaining = (cutoff - sampled).total_seconds()
        if recorded_at is not None:
            remaining = min(remaining, (cutoff - recorded_at).total_seconds())
        return cls(cutoff, clock_domain(), sampled_ticks + int(max(0, remaining) * _NANOSECONDS))

    @classmethod
    def load(cls, row):
        cutoff = datetime.fromisoformat(row["cutoff"])
        if "monotonic_cutoff_ns" in row:
            return cls(cutoff, row["clock_domain"], row["monotonic_cutoff_ns"])
        recorded_at = datetime.fromisoformat(row["enqueued_at"]) if "enqueued_at" in row else None
        return cls.start(cutoff, recorded_at=recorded_at)

    def fields(self):
        return {"cutoff": self.cutoff.isoformat(), "clock_domain": self.domain,
                "monotonic_cutoff_ns": self.monotonic_cutoff_ns}

    def clip(self, cutoff):
        other = self.start(min(cutoff, self.cutoff))
        return MCPDeadline(other.cutoff, self.domain, min(self.monotonic_cutoff_ns, other.monotonic_cutoff_ns))

    def remaining(self):
        if self.domain != clock_domain():
            return 0
        elapsed_remaining = (self.monotonic_cutoff_ns - monotonic_ns()) / _NANOSECONDS
        return max(0, min(elapsed_remaining, (self.cutoff - now()).total_seconds()))

    async def wait(self, awaitable):
        task = asyncio.ensure_future(awaitable)
        try:
            while remaining := self.remaining():
                done, _ = await asyncio.wait({task}, timeout=min(remaining, POLL_SECONDS))
                if done:
                    if self.remaining():
                        return task.result()
                    break
            raise asyncio.TimeoutError
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
