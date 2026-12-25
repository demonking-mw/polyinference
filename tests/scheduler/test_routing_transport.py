"""Actual HTTP/SSE over loopback only. Scripted peer, no credentials or external model."""

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import timedelta
from statistics import median
from time import perf_counter

import pytest

from polyinference.general_agents.os_v1 import V1AgentIO
from polyinference.primitives import now
from polyinference.runtime.kernel import KernelRuntime, UncertainEffect
from polyinference.scheduler.dispatch import Dispatcher, ManagedIO, open_managed
from polyinference.scheduler.routing import Router, RouteRequest, RoutingConfig, prepare_config


@asynccontextmanager
async def loopback(*script):
    calls = []
    done = asyncio.Event()
    tasks = set()

    async def handle(reader, writer):
        tasks.add(asyncio.current_task())
        try:
            headers = (await reader.readuntil(b"\r\n\r\n")).decode().lower()
            length = int(headers.split("content-length: ")[1].split("\r\n")[0])
            payload = json.loads(await reader.readexactly(length))
            assert headers.startswith("post /chat/completions ") and "authorization" not in headers
            action = script[len(calls)] if len(calls) < len(script) else 200
            sample = {"at": perf_counter(), "payload": payload}
            calls.append(sample)
            if isinstance(action, tuple):
                arrived, release = action
                arrived.set()
                await asyncio.wait_for(release.wait(), 10)
            if action == "timeout":
                await done.wait()
                return
            if action == 429:
                writer.write(b"HTTP/1.1 429 Too Many Requests\r\nRetry-After: 0.05\r\n"
                             b"Content-Length: 2\r\nConnection: close\r\n\r\n{}")
            else:
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n")
                await writer.drain()
                await asyncio.sleep(0.02)
                sample["first"] = perf_counter()
                writer.write(b'data: {"id":"fixture","choices":[{"index":0,"delta":{"content":"yes"},'
                             b'"finish_reason":null}]}\n\n')
                await writer.drain()
                writer.write(b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
                             b'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":1,'
                             b'"total_tokens":11}}\n\ndata: [DONE]\n\n')
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()
            tasks.discard(asyncio.current_task())

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    try:
        yield f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}", calls
    finally:
        done.set()
        server.close()
        await server.wait_closed()
        await asyncio.gather(*tasks)


def config(path, url, *, timeout=5, windows=()):
    endpoint = dict(base_url=url, protocol="chat", max_inflight=1, model="echo", inference_location="local",
                    lifecycle={"transport": "sse", "first_output_seconds": timeout})
    return RoutingConfig(
        repository=str(path), state_directory=str(path / "state"), prepare_repository=False,
        local=endpoint, cloud=dict(model="unused", inference_location="cloud", base_url=url),
        role_bindings={"general": "local", "local": "local"}, model_call_retries=2,
        model_retry_delay_ms=0, accounts={"fixture": {"windows": windows}},
        routes={"local": {"account": "fixture"}})


def agent(rt, gate, name, **fields):
    gate.register(name, agent=name, sequence=len(gate.jobs) + 1, cutoff=now() + timedelta(seconds=30),
                  bindings={"general": "local"}, **fields)
    return ManagedIO(rt, "simple", "yes?", {}, invocation_id=name, dispatcher=gate)


async def test_warm_scheduler_and_provider_first_token_are_separate(tmp_path):
    async with loopback() as (url, calls):
        readings = {}
        for mode in ("direct", "managed"):
            cfg = config(tmp_path / mode, url)
            rt = KernelRuntime(prepare_config(cfg) if mode == "managed" else cfg)
            try:
                if mode == "managed":
                    await open_managed(rt)
                    gate = Dispatcher(rt)
                    io = agent(rt, gate, "question")
                else:
                    await rt.open()
                    io = V1AgentIO(rt, "simple", "yes?", {}, invocation_id="question")
                timings, policy = [], []
                for i in range(6):
                    assert await io.model("general", "answer", "yes?", str(i)) == "yes"
                    if i:  # omit the first cold turn, preserving it in the peer trace
                        timings.append(1_000 * (calls[-1]["first"] - calls[-1]["at"]))
                        if mode == "managed":
                            policy.append(gate.last_latency_ms)
                readings[mode] = median(timings)
            finally:
                await rt.close()
        assert len(calls) == 12
        assert [c["payload"] for c in calls[:6]] == [c["payload"] for c in calls[6:]]
        assert min(policy) > 0
        print(f"Median peer TTFT {readings['direct']:.2f} ms direct, {readings['managed']:.2f} ms managed, "
              f"warm scheduler {median(policy):.3f} ms")


async def test_busy_free_slot_only_sends_tight_deadline_to_paid_peer(tmp_path):
    arrived, release = asyncio.Event(), asyncio.Event()
    async with loopback((arrived, release)) as (url, near), loopback() as (metered, paid):
        base = config(tmp_path, url, timeout=15)
        cfg = RoutingConfig.model_validate({
            **base.model_dump(), "max_workers": 3,
            "cloud": {**base.local.model_dump(), "base_url": metered, "inference_location": "cloud",
                      "estimated_microusd_per_token": 2},
            "role_bindings": {**base.role_bindings, "cloud": "cloud"},
            "routes": {"local": {"estimated_seconds": 5}, "cloud": {"output_tokens": 128}},
        })
        rt = KernelRuntime(prepare_config(cfg))
        tasks = []
        try:
            await open_managed(rt)
            gate = Dispatcher(rt)

            def send(name, target, priority):
                gate.register(name, agent=name, sequence=len(gate.jobs) + 1, priority=priority,
                              cutoff=now() + timedelta(seconds=30), target_at=now() + timedelta(seconds=target))
                io = ManagedIO(rt, "simple", name, {}, invocation_id=name, dispatcher=gate)
                tasks.append(asyncio.create_task(io.model("general", "answer", name, "first")))

            send("owner", 20, "low")
            await asyncio.wait_for(arrived.wait(), 5)
            send("routine", 25, "mid")

            async def until_waiting():
                while gate.jobs["routine"].reason != "physical pool busy":
                    await asyncio.sleep(0.01)

            await asyncio.wait_for(until_waiting(), 3)
            assert not paid
            send("synchronous", 3, "top")
            assert await asyncio.wait_for(tasks[-1], 4) == "yes"
            assert len(paid) == 1 and "synchronous" in str(paid[0]["payload"])
            assert len(near) == 1 and not any(task.done() for task in tasks[:2])
            release.set()
            assert await asyncio.wait_for(asyncio.gather(*tasks), 5) == ["yes"] * 3
            assert len(near) == 2 and "routine" in str(near[1]["payload"])
            assert len(paid) == 1
            costs = {a.objective_id: a.cost for a in gate.router.ledger.snapshot()}
            assert costs == {"owner": 0, "routine": 0, "synchronous": 22}
        finally:
            release.set()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await rt.close()


async def test_real_429_retry_after_and_rolling_reset(tmp_path):
    async with loopback(429, 429, 200, 200) as (url, calls):
        cfg = config(tmp_path, url, windows=[dict(seconds=1, limit=3)])
        rt = KernelRuntime(prepare_config(cfg))
        try:
            await open_managed(rt)
            gate = Dispatcher(rt)
            first = agent(rt, gate, "first", budget={"max_calls": 3})
            assert await first.model("general", "answer", "yes?", "first") == "yes"
            assert len(calls) == len(gate.router.ledger.snapshot()) == 3
            second = agent(rt, gate, "second")
            assert await second.model("general", "answer", "yes?", "second") == "yes"
            assert len(calls) == 4
            assert all(calls[i+1]["at"] - calls[i]["at"] >= 0.049 for i in range(2))
            assert calls[3]["at"] - calls[0]["at"] >= 0.95
        finally:
            await rt.close()


async def test_transport_timeout_retains_hold_across_managed_reopen(tmp_path):
    async with loopback("timeout") as (url, calls):
        cfg = prepare_config(config(tmp_path, url, timeout=0.1))
        rt = KernelRuntime(cfg)
        try:
            await open_managed(rt)
            gate = Dispatcher(rt)
            with pytest.raises(UncertainEffect):
                await agent(rt, gate, "lost").model("general", "answer", "yes?", "first")
            assert rt.uncertain() and rt.admission["local"].active == 1
        finally:
            await rt.close()
        reopened = KernelRuntime(cfg)
        try:
            await open_managed(reopened)
            decision = Router(reopened).choose(RouteRequest(
                process_id="new", objective_id="new", role="general", phase="second"))
            assert decision.state == "wait" and decision.reason == "physical pool busy"
            assert reopened.uncertain() and reopened.admission["local"].active == 1
            assert len(calls) == 1
        finally:
            await reopened.close()
