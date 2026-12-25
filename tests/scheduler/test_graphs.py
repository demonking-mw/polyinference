"""File-backed managed graphs, scripted HTTP inference and a real MCP broker."""

import asyncio
import json
from contextlib import asynccontextmanager, closing
from copy import copy
from datetime import timedelta

import httpx
import pytest
from mcp_support import config
from test_builtin_web_search import search_peer
from test_model_retries import body

from polyinference import builtin_web_search as search
from polyinference.config import Endpoint
from polyinference.general_agents.os_v1 import V1AgentIO, _invoke, program_ref
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.runtime.kernel import KernelRuntime
from polyinference.runtime.storage import Records
from polyinference.scheduler.dispatch import Dispatcher, ManagedIO, open_managed, prepare_config
from polyinference.scheduler.graphs import ManagedSaver, invoke, managed_program_ref


class Run:
    def __init__(self, path, variant, replies, *, web=False):
        self.variant = variant
        self.replies = replies
        self.cutoff = now() + timedelta(seconds=60)
        self.calls = []
        self.web = web
        self.direct = config(path, enable=False).model_copy(update={
            "cloud": Endpoint(model="cloud", inference_location="cloud"),
            "role_bindings": {"general": "local", "cloud": "cloud", "local": "local"},
            "model_call_retries": 1, "model_retry_delay_ms": 0, "builtin_web_search": web,
        })
        self.config = prepare_config(self.direct)

    async def respond(self, request):
        self.calls.append(json.loads(request.content))
        reply = self.replies[len(self.calls) - 1]
        if reply == 503:
            return httpx.Response(503, json={"error": {"type": "temporary"}})
        payload = body("chat", reply)
        if reply == "truncated":
            payload["choices"][0]["finish_reason"] = "length"
        return httpx.Response(200, json=payload)

    @asynccontextmanager
    async def open(self, *, direct=False, **limits):
        rt = KernelRuntime(self.direct if direct else self.config)
        try:
            if direct:
                await rt.open()
            else:
                await open_managed(rt)
            for binding in ("cloud", "local"):
                await rt.clients[binding].close()
                rt.clients[binding] = HTTPInference(getattr(rt.config, binding),
                    httpx.AsyncClient(transport=httpx.MockTransport(self.respond)))
            options = dict(simple_search_tool=search.ALIAS, task_classification="public",
                           tool_egress=search.public_search_egress()) if self.web else {}
            args = (rt, self.variant, "Which PEP?", {} if self.web else {"book": "PEP 618"})
            if direct:
                yield V1AgentIO(*args, invocation_id="a", **options)
            else:
                dispatcher = Dispatcher(rt)
                dispatcher.register("a", agent="test", sequence=1, cutoff=self.cutoff,
                                    bindings={"general": "local", "cloud": "cloud", "local": "local"}, **limits)
                yield ManagedIO(*args, invocation_id="a", dispatcher=dispatcher, **options)
        finally:
            await rt.close()


@pytest.mark.parametrize("variant,replies,steps", [
    ("simple", ['{"lookup":"PEP"}', '{"final":"618"}'], ["decide-0", "lookup-0", "decide-1"]),
    ("research", ["invalid", '{"questions":["PEP"]}', "finding", "618"],
     ["plan", "plan-repair", "evidence-0", "extract-0", "report"]),
    ("supervisor", ['{"tasks":["PEP"]}', "finding", "618"], ["plan", "work-0", "synthesize"]),
    ("writer", ['{"criteria":["answer"]}', "618", '{"approved":true,"feedback":""}'],
     ["brief", "draft-0", "evaluate-0"]),
])
async def test_durable_effect_edges(tmp_path, variant, replies, steps):
    run = Run(tmp_path, variant, replies)
    async with run.open() as io:
        assert managed_program_ref(variant) != program_ref(variant)
        result = await invoke(io)
        assert result["answer"] == "618"
        records, prefix = io.runtime.records, io.saver.prefix
        assert len(records.scan(prefix + "consumed/")) == len(steps)
        for prev, step in zip(steps, steps[1:]):
            saved = records.get(prefix + "consumed/" + prev)[1]
            assert records.get(prefix + "intent/" + step)[1]["parent"] == saved["checkpoint"]
    async with run.open() as io:
        assert await invoke(io) == result
    assert len(run.calls) == len(replies)
    direct = Run(tmp_path / "direct", variant, replies)
    async with direct.open(direct=True) as io:
        assert (await _invoke(io))["answer"] == result["answer"]
    assert direct.calls == run.calls


@pytest.mark.parametrize("variant,turn,replies", [
    ("simple", "decide-0", [503, '{"lookup":"PEP"}', '{"final":"618"}']),
    ("research", "plan", [503, '{"questions":["PEP"]}', "finding", "618"]),
    ("research", "plan-repair", ["invalid", 503, '{"questions":["PEP"]}', "finding", "618"]),
])
async def test_retry_uses_successful_query_producer(tmp_path, monkeypatch, mcp_extra, variant, turn, replies):
    peer = search_peer()
    peer.install(monkeypatch)
    run = Run(tmp_path, variant, replies, web=True)
    async with run.open() as io:
        result = await invoke(io)
        assert result["answer"] == "618"
        records = io.runtime.records
        outcome = records.get(io.saver.prefix + "consumed/" + turn)[1]["outcome"]
        assert records.get("effect/" + outcome["root"])[1]["state"] == "failed"
        assert records.get("effect/" + outcome["operation_id"])[1]["state"] == "succeeded"
        assert records.scan(io.prefix + "/search-source/")[0][2]["producer"] == outcome
    async with run.open() as io:
        assert await invoke(io) == result
    assert peer.methods().count("tools/call") == 1
    assert len(run.calls) == len(replies)


@pytest.mark.parametrize("variant,step,count", [
    ("simple", "input", 0),
    ("simple", "bootstrap", 0),
    ("simple", "decide-0", 1),
    ("simple", "lookup-0", 1),
    ("research", "plan", 1),
    ("research", "plan-repair", 2),
    ("research", "evidence-0", 2),
    ("research", "extract-0", 3),
])
async def test_failed_save_never_starts_successor(tmp_path, monkeypatch, mcp_extra, variant, step, count):
    peer = search_peer()
    peer.install(monkeypatch)
    replies = (['{"lookup":"PEP"}', '{"final":"618"}'] if variant == "simple" else
               ["invalid", '{"questions":["PEP"]}', "finding", "618"])
    run = Run(tmp_path, variant, replies, web=True)
    save = ManagedSaver.aput
    started = asyncio.Event()
    release = asyncio.Event()

    async def fail(self, config, checkpoint, metadata, new_versions):
        active = self.pending["step"] if self.pending else ("input" if not self.head else "bootstrap")
        if active == step:
            started.set()
            await release.wait()
            raise ValueError("save interrupted")
        return await save(self, config, checkpoint, metadata, new_versions)

    async with run.open() as io:
        with monkeypatch.context() as fault:
            fault.setattr(ManagedSaver, "aput", fail)
            pending = asyncio.create_task(invoke(io))
            try:
                await asyncio.wait_for(started.wait(), timeout=8)
                await asyncio.sleep(0.02)
                assert len(run.calls) == count
                assert peer.methods().count("tools/call") == int(step in {"lookup-0", "evidence-0", "extract-0"})
            finally:
                release.set()
            with pytest.raises(ValueError, match="save interrupted"):
                await pending
        assert not io.runtime.records.get(io.saver.prefix + "consumed/" + step)
    async with run.open() as io:
        assert (await invoke(io))["answer"] == "618"
    assert peer.methods().count("tools/call") == 1
    assert len(run.calls) == len(replies)


async def test_late_write_failure_keeps_committed_heads(tmp_path, monkeypatch):
    run = Run(tmp_path, "simple", ['{"lookup":"PEP"}', '{"final":"618"}'])
    saved = ManagedSaver.aput_writes
    delayed = asyncio.Event()
    release = asyncio.Event()

    async def delay(self, config, writes, task_id, task_path=""):
        if any(k == "producing_turn" for k, _ in writes):
            delayed.set()
            await release.wait()
            await saved(self, config, writes, task_id, task_path)
            raise OSError("late callback")
        await saved(self, config, writes, task_id, task_path)

    async with run.open() as io:
        with monkeypatch.context() as fault:
            fault.setattr(ManagedSaver, "aput_writes", delay)
            pending = asyncio.create_task(invoke(io))
            try:
                await asyncio.wait_for(delayed.wait(), timeout=8)
                key = io.saver.prefix + "consumed/"
                async def committed():
                    while not io.runtime.records.get(key + "decide-1"):
                        await asyncio.sleep(0.01)
                await asyncio.wait_for(committed(), timeout=8)
                head = io.saver.head
            finally:
                release.set()
            with pytest.raises(OSError, match="late callback"):
                await pending
        assert len(io.runtime.records.scan(key)) == 3
    async with run.open() as io:
        assert (await invoke(io))["answer"] == "618"
        assert io.saver.head == head
        assert len(io.runtime.records.scan(key)) == 3
    assert len(run.calls) == 2


@pytest.mark.parametrize("variant,replies", [
    ("simple", ["invalid"]),
    ("research", ["invalid", "still invalid"]),
    ("writer", ['{"criteria":["answer"]}', "618", '{"feedback":0}']),
])
async def test_terminal_validation_rejection(tmp_path, variant, replies):
    run = Run(tmp_path, variant, replies)
    for _ in range(3):
        async with run.open() as io:
            with pytest.raises(ValueError, match="Invalid " + variant + " response"):
                await invoke(io)
            assert len(io.runtime.records.scan(io.saver.prefix + "consumed/")) == len(replies)
    assert len(run.calls) == len(replies)


@pytest.mark.parametrize("phase", ["bootstrap", "effect", "committed"])
async def test_takeover_fences_both_saver_callbacks(tmp_path, monkeypatch, phase):
    run = Run(tmp_path, "simple", ['{"final":"618"}'])
    save = ManagedSaver.aput
    async with run.open() as io:
        journal = run.config.state_path / "records.sqlite"
        second = Records(journal, coordinator=True)
        with closing(second.db):
            other = copy(io)
            other.runtime = copy(io.runtime)
            other.runtime.records = second
            # A bare second connection cannot appoint itself coordinator.
            # Exercise driver takeover within the actual lease holder as well.
            with pytest.raises(ValueError, match="managed host"):
                ManagedSaver(other)
            other.runtime = io.runtime

            async def takeover(self, config, checkpoint, metadata, new_versions):
                if (phase == "bootstrap" and not self.head) or (phase != "bootstrap" and self.pending):
                    if phase == "committed":
                        await save(self, config, checkpoint, metadata, new_versions)
                    replacement = ManagedSaver(other)
                    assert replacement.epoch == self.epoch + 1
                    with pytest.raises(RuntimeError, match="Stale graph driver"):
                        await self.aput_writes(config, [("answer", "late")], "stale")
                return await save(self, config, checkpoint, metadata, new_versions)

            with monkeypatch.context() as fault:
                fault.setattr(ManagedSaver, "aput", takeover)
                with pytest.raises(RuntimeError, match="Stale graph driver"):
                    await invoke(io)
            assert len(other.runtime.records.scan(io.saver.prefix + "consumed/")) == int(phase == "committed")
            assert len(run.calls) == int(phase != "bootstrap")
    async with run.open() as io:
        assert (await invoke(io))["answer"] == "618"
        assert len(io.runtime.records.scan(io.saver.prefix + "consumed/")) == 1
    assert len(run.calls) == 1


@pytest.mark.parametrize("fault", ["query", "receipt", "scope"])
async def test_search_fences_inconsistent_retry_evidence(tmp_path, monkeypatch, mcp_extra, fault):
    run = Run(tmp_path, "simple", [503, '{"lookup":"PEP"}'], web=True)
    peer = search_peer()
    peer.install(monkeypatch)
    lookup = ManagedIO.search_lookup

    async def corrupt(self, query, step, *, producing_turn, role):
        records = self.runtime.records
        receipt = records.get(self.saver.prefix + "consumed/" + producing_turn)[1]["outcome"]
        if fault == "query":
            query = "different"
        else:
            key = "effect/" + receipt["operation_id"]
            version, body = records.get(key)
            if fault == "receipt":
                body["state"] = "uncertain"
            else:
                body["request"]["scope"]["process_id"] = "another"
            records.compare_and_publish({key: version}, {key: body})
        return await lookup(self, query, step, producing_turn=producing_turn, role=role)

    monkeypatch.setattr(ManagedIO, "search_lookup", corrupt)
    async with run.open() as io:
        with pytest.raises(ValueError, match="query|successful outcome|different authority"):
            await invoke(io)
    assert not peer.requests
    assert len(run.calls) == 2


@pytest.mark.parametrize("first", [503, "truncated"])
async def test_delivery_after_send_cutoff_needs_no_fresh_credit(tmp_path, monkeypatch, first):
    run = Run(tmp_path, "simple", [first, '{"final":"618"}'])
    limits = dict(budget={"max_calls": 2}, stop_sending_at=now() + timedelta(seconds=30))
    save = ManagedSaver.aput

    async def interrupt(self, config, checkpoint, metadata, new_versions):
        if self.pending:
            raise OSError("graph commit failed")
        return await save(self, config, checkpoint, metadata, new_versions)

    async with run.open(**limits) as io:
        with monkeypatch.context() as fault:
            fault.setattr(ManagedSaver, "aput", interrupt)
            with pytest.raises(OSError, match="graph commit failed"):
                await invoke(io)
        ledger = io.dispatcher.router.ledger
        assert len(ledger.snapshot()) == 2
    async with run.open(**limits) as io:
        io.dispatcher.clock = lambda: limits["stop_sending_at"] + timedelta(seconds=1)
        io.dispatcher.router.clock = io.dispatcher.clock
        assert (await invoke(io))["answer"] == "618"
        assert len(io.dispatcher.router.ledger.snapshot()) == 2
        consumed = io.runtime.records.get(io.saver.prefix + "consumed/decide-0")[1]["outcome"]
        assert consumed["operation_id"] != consumed["root"]
    assert len(run.calls) == 2


@pytest.mark.parametrize("variant,replies", [
    ("simple", ['{"lookup":"PEP"}', '{"final":"618"}']),
    ("research", ["invalid", '{"questions":["PEP","author"]}', "finding", "other finding", "618"]),
])
async def test_search_prompt_and_evidence_parity(tmp_path, monkeypatch, mcp_extra, variant, replies):
    peer = search_peer()
    peer.install(monkeypatch)
    managed = Run(tmp_path / "managed", variant, replies, web=True)
    direct = Run(tmp_path / "direct", variant, replies, web=True)
    async with managed.open() as io:
        answer = await invoke(io)
    async with direct.open(direct=True) as io:
        baseline = await _invoke(io)
    assert baseline["answer"] == answer["answer"]
    assert baseline["artifact"]["classification"] == answer["artifact"]["classification"]
    assert direct.calls == managed.calls
    assert peer.methods().count("tools/call") == (4 if variant == "research" else 2)


async def test_foreign_parent_and_changed_task_writes_are_inert(tmp_path):
    run = Run(tmp_path, "simple", ['{"final":"618"}'])
    async with run.open() as io:
        assert (await invoke(io))["answer"] == "618"
        saver, records = io.saver, io.runtime.records
        head = records.get(saver.key)
        row = records.get(saver.prefix + "snapshot/" + saver.head["id"])[1]
        parent, checkpoint = row["parent"], row["checkpoint"]
        config = saver._config(parent)
        task_id, _ = saver.writes[parent]
        writes = [(key, checkpoint["channel_values"][key]) for key in checkpoint["updated_channels"]]
        await saver.aput_writes(config, writes, task_id)
        with pytest.raises(ValueError, match="Conflicting"):
            await saver.aput_writes(config, [("answer", "changed")], task_id)
        with pytest.raises(ValueError, match="Foreign"):
            await saver.aput_writes(saver._config("other"), writes, task_id)
        await saver.aput(config, checkpoint, row["metadata"], {})
        with pytest.raises(ValueError, match="parent"):
            await saver.aput(config, {**checkpoint, "id": "sibling"}, row["metadata"], {})
        assert records.get(saver.key) == head
        assert len(records.scan(saver.prefix + "consumed/")) == 1
    assert len(run.calls) == 1
