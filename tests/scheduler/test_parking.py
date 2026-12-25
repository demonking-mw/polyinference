"""Resident capacity belongs to the OS independently of MCP pool ownership."""

import asyncio
import os
import subprocess
import sys
from datetime import datetime, timedelta

import httpx
import pytest
from mcp_support import TEMPLATE, client, process
from test_mcp_transport import Peer, http_config

from polyinference.mcp_contracts import VerifiedToolEvidence
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.runtime.kernel import KernelRuntime
from polyinference.scheduler.dispatch import Dispatcher, ManagedIO, open_managed, prepare_config
from polyinference.scheduler.graphs import invoke


def runtime_for(config):
    runtime = KernelRuntime(config)
    runtime.register_mcp_reconciler("test.echo", program=TEMPLATE["program"],
        verify=lambda row, evidence: VerifiedToolEvidence(
            effects="known", result={"text": ["read"], "structured": None}, remote_ref="verified-read",
        ) if evidence == {"reply": row["operation_id"]} else None)
    return runtime


def residents(runtime):
    return {key.removeprefix("process-residency/") for key, _, body in runtime.records.scan("process-residency/")
            if body["state"] == "resident"}


async def until(predicate):
    async def poll():
        while not predicate():
            await asyncio.sleep(0.005)

    await asyncio.wait_for(poll(), timeout=5)


async def setup(tmp_path, monkeypatch, *, lose_reply=False):
    peer = Peer()
    entered, release = asyncio.Event(), asyncio.Event()

    async def delayed(message):
        entered.set()
        await release.wait()
        if lose_reply:
            raise httpx.ReadError("reply lost")

    peer.on_call = delayed
    peer.install(monkeypatch)
    config = prepare_config(http_config(tmp_path).model_copy(update={"max_workers": 1}))
    runtime = runtime_for(config)
    await open_managed(runtime)
    gate = Dispatcher(runtime)
    gate.register("read", agent="reader", sequence=1, cutoff=now() + timedelta(seconds=30))
    process(runtime, "p", ["test.echo"], invocation="read")
    tools = client(runtime, "p", invocation="read")
    return runtime, gate, peer, tools, entered, release


async def test_single_worker_services_accepted_model_before_mcp_read_returns(tmp_path, monkeypatch, mcp_extra):
    runtime, gate, peer, tools, entered, release = await setup(tmp_path, monkeypatch)

    async def read():
        answer = await tools.call("test.echo", {"message": "test"}, step="read")
        assert residents(runtime) == {"p"}
        return answer

    async def generate(self, messages, *args, **kwargs):
        assert not release.is_set() and len(residents(runtime)) == 1 and "p" not in residents(runtime)
        assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {owner: "tool"}
        return {"text": '{"final":"42"}', "model": "fixture", "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    pending = asyncio.create_task(gate.start_process("read", "p", read))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        row = runtime.records.get("process-residency/p")[1]
        assert row["state"] == "awaiting_mcp"
        owner = "mcp/call/" + row["operation_id"]
        assert runtime.records.get(owner)[1]["state"] == "dispatch_intent"
        assert gate.parking.occupied() == 0 and not residents(runtime)
        assert gate.active["p"].blocked and gate.parking.blocked(gate.active["p"])
        with pytest.raises(ValueError, match="awaiting settlement"):
            runtime.processes.admit("p")
        with pytest.raises(ValueError, match="paused"):
            runtime.processes.hibernate("p")
        gate.register("math", agent="tutor", sequence=2, priority="top", cutoff=now() + timedelta(seconds=30))
        io = ManagedIO(runtime, "simple", "What is 6 times 7?", {}, invocation_id="math", dispatcher=gate)
        assert (await asyncio.wait_for(invoke(io), 5))["answer"] == "42"
        assert not pending.done() and not residents(runtime)
        release.set()
        assert (await pending).state == "succeeded"
        assert not residents(runtime) and not gate.parking.waiting
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
        assert peer.methods().count("tools/call") == 1
    finally:
        release.set()
        await asyncio.gather(pending, return_exceptions=True)
        await runtime.close()


@pytest.mark.parametrize("ending", ["delivery", "cancel", "expiry"])
async def test_resident_reattaches_before_delivery_or_cancellation_cleanup(tmp_path, monkeypatch, mcp_extra, ending):
    runtime, gate, peer, tools, entered, release = await setup(tmp_path, monkeypatch)
    holder = asyncio.Event()
    events = []

    async def read():
        try:
            result = await tools.call("test.echo", {"message": "test"}, step="read")
            events.append("delivered")
            return result
        finally:
            events.append(("cleanup", residents(runtime)))

    async def occupy():
        await holder.wait()

    async def later():
        events.append("later")

    for key in ("holder", "later"):
        gate.register(key, agent=key, sequence=2, priority="top", cutoff=now() + timedelta(seconds=120))
        process(runtime, key, [])
    tasks = [asyncio.create_task(gate.start_process("read", "p", read))]
    try:
        await asyncio.wait_for(entered.wait(), 5)
        tasks.append(asyncio.create_task(gate.start_process("holder", "holder", occupy)))
        await until(lambda: residents(runtime) == {"holder"})
        if ending == "cancel":
            tasks[0].cancel()
        else:
            release.set()
        await until(lambda: bool(gate.parking.returning))
        assert residents(runtime) == {"holder"} and not events
        if ending == "expiry":
            from polyinference.runtime.mcp_deadline import MCPDeadline

            assert (await tools.status("read")).state == "succeeded"
            gate.clock = lambda: gate.jobs["read"].cutoff
            # Also exhaust the call's transport clock while the holder drains.
            op = gate.parking.waiting["p"]
            cutoff = MCPDeadline.load(runtime.records.get("mcp/call/" + op)[1]).cutoff
            prior = MCPDeadline.remaining
            monkeypatch.setattr(MCPDeadline, "remaining", lambda self: 0 if self.cutoff == cutoff else prior(self))
            await asyncio.sleep(0.025)
            assert not events and residents(runtime) == {"holder"}
        tasks.append(asyncio.create_task(gate.start_process("later", "later", later)))
        await until(lambda: "later" in gate.waiting)
        holder.set()
        await asyncio.wait_for(tasks[1], 5)
        if ending == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(tasks[0], 5)
            assert runtime.records.get("mcp/pool/endpoint")[1]["holds"]
            with pytest.raises(ValueError, match="settled effects"):
                runtime.processes.hibernate("p")
            release.set()
            await until(lambda: not runtime.records.get("mcp/pool/endpoint")[1]["holds"])
            await until(lambda: not runtime.settlement("p")["pending_operations"])
            runtime.processes.hibernate("p")
            gate.wake()
        elif ending == "expiry":
            with pytest.raises(TimeoutError, match="retained after objective expiry"):
                await asyncio.wait_for(tasks[0], 5)
            assert (await tools.status("read")).state == "succeeded"
            runtime.processes.hibernate("p")
            gate.wake()
        else:
            assert (await asyncio.wait_for(tasks[0], 5)).state == "succeeded"
        await asyncio.wait_for(tasks[2], 5)
        assert events == (["delivered"] if ending == "delivery" else []) + [("cleanup", {"p"}), "later"]
        assert not residents(runtime) and peer.methods().count("tools/call") == 1
    finally:
        release.set()
        holder.set()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await runtime.close()


async def test_unknown_reply_reclaims_residency_and_holds_until_verified(tmp_path, monkeypatch, mcp_extra):
    runtime, gate, peer, tools, entered, release = await setup(tmp_path, monkeypatch, lose_reply=True)

    async def read():
        result = await tools.call("test.echo", {"message": "test"}, step="read")
        assert result.state == "uncertain" and residents(runtime) == {"p"}
        runtime.processes.finish("p", state="paused")
        return result

    task = asyncio.create_task(gate.start_process("read", "p", read))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert not residents(runtime)
        release.set()
        result = await asyncio.wait_for(task, 5)
        owner = "mcp/call/" + result.operation_id
        assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {owner: "tool"}
        assert residents(runtime) == {"p"}
        assert not runtime.reconcile_mcp(owner, {"reply": "other"})
        with pytest.raises(ValueError, match="settled effects"):
            runtime.processes.hibernate("p")
        assert runtime.reconcile_mcp(owner, {"reply": result.operation_id})
        runtime.processes.hibernate("p")
        assert not residents(runtime) and not runtime.uncertain()
        assert (await tools.status("read")).state == "succeeded"
        assert peer.methods().count("tools/call") == 1
    finally:
        release.set()
        await asyncio.gather(task, return_exceptions=True)
        await runtime.close()


async def test_detached_child_cannot_release_live_parent(tmp_path, monkeypatch, mcp_extra):
    runtime, gate, peer, tools, entered, release = await setup(tmp_path, monkeypatch)

    async def perform():
        child = asyncio.create_task(tools.call("test.echo", {"message": "test"}, step="read"))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            assert gate.parking.occupied() == 1 and residents(runtime) == {"p"}
            assert not gate.active["p"].blocked and gate.parking.blocked(gate.active["p"])
        finally:
            release.set()
        return await child

    try:
        result = await asyncio.wait_for(gate.start_process("read", "p", perform), 5)
        assert result.state == "succeeded" and not gate.parking.waiting
    finally:
        release.set()
        await runtime.close()


async def test_crash_in_peer_cannot_repeat_read_or_forge_reattachment(tmp_path, monkeypatch, mcp_extra):
    script = """
import asyncio, os, sys
from pathlib import Path
import pytest
from test_parking import setup

async def crash():
    runtime, gate, peer, tools, _, _ = await setup(Path(sys.argv[1]), pytest.MonkeyPatch())
    async def stop(message):
        assert runtime.records.get("process-residency/p")[1]["state"] == "awaiting_mcp"
        os._exit(78)
    peer.on_call = stop
    async def read():
        return await tools.call("test.echo", {"message":"test"}, step="read")
    await gate.start_process("read", "p", read)
asyncio.run(crash())
"""
    search = os.pathsep.join(sys.path)
    child = subprocess.run([sys.executable, "-c", script, str(tmp_path)], timeout=25, check=False,
                           env={**os.environ, "PYTHONPATH": search})
    assert child.returncode == 78
    peer = Peer()
    peer.install(monkeypatch)
    runtime = runtime_for(prepare_config(http_config(tmp_path).model_copy(update={"max_workers": 1})))
    try:
        await open_managed(runtime)
        gate = Dispatcher(runtime)
        [op] = runtime.uncertain()
        owner = "mcp/call/" + op
        assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {owner: "tool"}
        assert not residents(runtime)
        with pytest.raises(ValueError, match="waiting continuation"):
            runtime.processes.reattach_read("p", op)
        with pytest.raises(ValueError, match="awaiting settlement"):
            runtime.processes.admit("p")
        assert runtime.reconcile_mcp(owner, {"reply": op})
        tools = client(runtime, "p", invocation="read")
        cutoff = gate.recovery.send_window("p")["cutoff"]
        gate.register("read", agent="reader", sequence=1, cutoff=datetime.fromisoformat(cutoff))

        async def read():
            assert residents(runtime) == {"p"}
            return await tools.call("test.echo", {"message": "test"}, step="read")

        result = await asyncio.wait_for(gate.start_process("read", "p", read), 5)
        assert result.state == "succeeded" and result.operation_id == op
        assert not peer.requests and not residents(runtime)
    finally:
        await runtime.close()
