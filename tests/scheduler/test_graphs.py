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
from polyinference.general_agents.os_v1 import ModelOutputLimit, V1AgentIO, _invoke, program_ref
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference, IncompleteGeneration
from polyinference.runtime.kernel import KernelRuntime
from polyinference.runtime.storage import Records
from polyinference.scheduler.batch import open_managed_batch
from polyinference.scheduler.dispatch import Dispatcher, ManagedIO, open_managed, prepare_config
from polyinference.scheduler.graphs import ManagedSaver, invoke, managed_program_ref
from polyinference.scheduler.routing import RoutingConfig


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
            payload["choices"][0]["message"]["content"] = '{"final":"never publish this"}'
            payload["choices"][0]["finish_reason"] = "length"
        return httpx.Response(200, json=payload)

    @asynccontextmanager
    async def open(self, *, direct=False, inline_task=None, **limits):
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
            if inline_task is not None:
                args = (rt, self.variant, inline_task, {})
            if direct:
                yield V1AgentIO(*args, invocation_id="a", **options)
            else:
                dispatcher = Dispatcher(rt)
                dispatcher.register("a", agent="test", sequence=1, cutoff=self.cutoff,
                                    bindings={"general": "local", "cloud": "cloud", "local": "local"}, **limits)
                yield ManagedIO(*args, invocation_id="a", dispatcher=dispatcher, **options)
        finally:
            await rt.close()


@pytest.mark.parametrize("direct", [False, True])
async def test_inline_repair_survives_a_cutoff_noop_and_journal_reopen(tmp_path, direct):
    lines = [f"Row {i} of the warehouse inventory" for i in range(1, 35)]
    task = "Correct a row and return the full text.\n\n```text\n" + "\n".join(lines) + "\n```\n"
    replies = ["truncated", json.dumps({"edit": "1-1\n" + lines[0]}),
               json.dumps({"edit": "14-15\nOne repaired row"})]
    run = Run(tmp_path, "simple", replies)
    pair = run.direct.local_token_limits.model_copy(update={"output_tokens": 640})
    run.direct = run.direct.model_copy(update={"local_token_limits": pair})
    run.config = prepare_config(run.direct)
    expected = "\n".join([*lines[:13], "One repaired row", *lines[15:]]) + "\n"
    for _ in range(2):
        async with run.open(direct=direct, inline_task=task) as io:
            result = await (_invoke if direct else invoke)(io)
            assert result["answer"] == expected
            assert len(io.runtime.records.scan("effect/")) == 3
            assert not io.runtime.uncertain()
    assert len(run.calls) == 3 and all(row["max_tokens"] == 640 for row in run.calls)
    assert "copied lines 1-1 unchanged" in str(run.calls[-1])
    assert "never publish this" not in str(run.calls)


@pytest.mark.parametrize("direct", [False, True])
async def test_confirmed_cutoff_can_split_code_without_using_partial_output(tmp_path, direct):
    replies = ["truncated", 503, '{"chunk":"def twice(x):\\n"}', '{"final":"    return x * 2"}']
    run = Run(tmp_path, "simple", replies)
    drive = _invoke if direct else invoke
    for _ in range(2):
        async with run.open(direct=direct) as io:
            result = await drive(io)
            assert result["answer"] == "def twice(x):\n    return x * 2"
            effects = io.runtime.records.scan("effect/")
            assert len(effects) == 4
            assert sorted(e[2]["state"] for e in effects) == ["failed"] * 2 + ["succeeded"] * 2
            assert not io.runtime.uncertain()
            if not direct:
                assert len(io.dispatcher.router.ledger.snapshot()) == 4
    assert len(run.calls) == 4
    assert "never publish this" not in str(run.calls)
    assert 'use {"chunk"' in str(run.calls[0])
    assert "next short part" in str(run.calls[1])
    assert run.calls[1] == run.calls[2]
    assert "def twice(x)" in str(run.calls[3])


@pytest.mark.parametrize("direct", [False, True])
async def test_small_reply_limit_is_known_before_first_send_and_replay(tmp_path, direct):
    run = Run(tmp_path, "simple", ['{"chunk":"def twice(x):\\n"}', '{"final":"    return x * 2"}'])
    pair = run.direct.local_token_limits.model_copy(update={"output_tokens": 640})
    endpoint = run.direct.local.model_copy(update={"reasoning_budget_tokens": 128})
    run.direct = run.direct.model_copy(update={"local_token_limits": pair, "local": endpoint})
    run.config = prepare_config(run.direct)
    for _ in range(2):
        async with run.open(direct=direct) as io:
            assert (await (_invoke if direct else invoke)(io))["answer"] == "def twice(x):\n    return x * 2"
    assert len(run.calls) == 2
    assert "Write section 2 ONLY" in str(run.calls[1])
    assert "Do not start over" in str(run.calls[1])
    for request in run.calls:
        assert "640 output tokens" in str(request) and "640 characters" in str(request)
        assert request["max_tokens"] == 640
        assert request["reasoning_budget_tokens"] == 128


@pytest.mark.parametrize(("priority", "output", "reasoning"), [
    ("low", 64, 32), ("mid", 256, 128), ("high", 512, 160)])
async def test_reasoning_budget_and_variable_output_fit_measured_wire(tmp_path, priority, output, reasoning):
    run = Run(tmp_path, "simple", ['{"final":"fits"}'])
    settings = run.direct.model_dump()
    settings["local"]["reasoning_budget_tokens"] = 160
    settings["routes"] = {"local": {"output_sizes": [64, 256, 512]}}
    run.config = prepare_config(RoutingConfig.model_validate(settings))
    async with run.open(priority=priority) as io:
        assert (await invoke(io))["answer"] == "fits"
    assert len(run.calls) == 1
    assert run.calls[0]["max_tokens"] == output
    assert run.calls[0]["reasoning_budget_tokens"] == reasoning


@pytest.mark.parametrize("direct", [False, True])
async def test_truncated_continuation_is_never_a_partial_success(tmp_path, direct):
    run = Run(tmp_path, "simple", ['{"chunk":"unfinished"}', "truncated", "truncated", "truncated"])
    async with run.open(direct=direct) as io:
        with pytest.raises(ModelOutputLimit, match="output limit"):
            await (_invoke(io) if direct else invoke(io))
        assert len(run.calls) == 4
        assert not io.runtime.records.get(io.prefix + "/result/simple")
        assert len(io.runtime.records.scan("output-retry/")) == 2
        assert not io.runtime.uncertain()


async def test_interrupted_chunk_commit_reuses_the_authorized_attempt(tmp_path, monkeypatch):
    run = Run(tmp_path, "simple", ["truncated", '{"chunk":"first "}', '{"final":"second"}'])
    save = ManagedSaver.aput

    async def interrupt(self, config, checkpoint, metadata, new_versions):
        if self.pending:
            raise OSError("chunk save interrupted")
        return await save(self, config, checkpoint, metadata, new_versions)

    async with run.open(budget={"max_calls": 3}) as io:
        with monkeypatch.context() as fault:
            fault.setattr(ManagedSaver, "aput", interrupt)
            with pytest.raises(OSError, match="chunk save interrupted"):
                await invoke(io)
        assert len(run.calls) == 2
        assert not io.runtime.records.get(io.prefix + "/result/simple")
    async with run.open(budget={"max_calls": 3}) as io:
        assert (await invoke(io))["answer"] == "first second"
        assert len(run.calls) == len(io.dispatcher.router.ledger.snapshot()) == 3


@pytest.mark.parametrize("source", ["draft", "document", "correction"])
async def test_batch_status_proves_a_new_simple_step_uses_saved_progress(tmp_path, monkeypatch, source):
    run = Run(tmp_path, "simple", [])
    active, finish = asyncio.Event(), asyncio.Event()

    async def generate(client, messages, max_output, **_kwargs):
        run.calls.append(max_output)
        if len(run.calls) == 1:
            answer = {"draft": '{"chunk":"private draft "}', "document": '{"lookup":"light"}',
                      "correction": '{"final":"private broken answer"'}[source]
            return {"text": answer, "model": client.endpoint.model}
        active.set()
        await asyncio.wait_for(finish.wait(), 10)
        return {"text": '{"final":"done"}', "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    row = {"id": "small", "design": "simple", "task": "Write a note", "binding": "local"}
    if source == "document":
        row["documents"] = {"file": "private light data"}
    async with open_managed_batch(run.direct, [row]) as batch:
        try:
            await asyncio.wait_for(active.wait(), 10)
            current, = batch.status()["objectives"]
            assert current["inference"]["retries"] == 0
            if source == "correction":
                assert "Correcting an invalid or repeated model reply" in current["status_line"]
                assert "saved checkpoint" not in current["status_line"]
            else:
                assert "Continuing from a saved checkpoint" in current["status_line"]
                assert "new model step" in current["status_line"]
            assert "private" not in current["status_line"]
        finally:
            finish.set()
        outcome, = await asyncio.wait_for(batch.wait(), 10)
        assert outcome["answer"] == ("private draft done" if source == "draft" else "done")
        current, = batch.status()["objectives"]
        if source == "correction":
            assert "1 reply correction" in current["status_line"]
            assert "saved checkpoint" not in current["status_line"]
        else:
            assert "Continued from a saved checkpoint" in current["status_line"]
        assert "private" not in current["status_line"]


async def test_batch_status_explains_automatic_output_recovery(tmp_path, monkeypatch):
    run = Run(tmp_path, "simple", [])
    active, finish = asyncio.Event(), asyncio.Event()

    async def generate(client, messages, max_output, **_kwargs):
        run.calls.append(max_output)
        if len(run.calls) == 1:
            raise IncompleteGeneration({"text": "private incomplete", "model": "fixture"}, "length", max_output)
        active.set()
        await asyncio.wait_for(finish.wait(), 10)
        return {"text": '{"final":"done"}', "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [{"id": "small", "design": "simple", "task": "Write a note", "binding": "local"}]
    async with open_managed_batch(run.direct, rows) as batch:
        try:
            await asyncio.wait_for(active.wait(), 10)
            current, = batch.status()["objectives"]
            totals = current["inference"]
            assert totals["output_cutoffs"] == 1 and totals["in_flight"] == 1
            assert current["sent"] is True
            assert "Earlier submission confirmed" in current["status_line"]
            assert "for this task" in current["status_line"] and "Current request is a retry" in current["status_line"]
            assert totals["in_flight_retries"] == 1
            assert "saved checkpoint" not in current["status_line"]
            assert "1 output cutoff" in current["status_line"] and "per reply" in current["status_line"]
            assert "inputs and outputs across all attempts" in current["token_accounting"]
            assert totals["reserved_tokens"] > 0
            assert totals["accounted_tokens"] == sum(
                totals[name] for name in ("reported_tokens", "unreported_token_estimate", "reserved_tokens"))
        finally:
            finish.set()
        row, = await asyncio.wait_for(batch.wait(), 10)
        assert row["answer"] == "done"
        item, = batch.status()["objectives"]
        assert len(run.calls) == 2 and run.calls[0] == run.calls[1]
        assert item["inference"]["output_recoveries"] == 1
        assert item["inference"]["reserved_tokens"] == 0
        assert "content unverified" in item["status_line"]
        assert "last model selected local" in item["status_line"]
        assert f"shorter response requested under the same {run.calls[0]}-token limit" in item["status_line"]
        assert "private" not in json.dumps(item)


@pytest.mark.parametrize("query,counts", [(None, []), ("matching", [1]), ("absent", [0])])
async def test_terminal_batch_status_explains_document_use(tmp_path, monkeypatch, query, counts):
    run = Run(tmp_path, "simple", [])
    replies = iter(([{"lookup": query}] if query else []) + [{"final": "answer"}])

    async def generate(client, *_args, **_kwargs):
        return {"text": json.dumps(next(replies)), "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [{"id": "notice", "design": "simple", "task": "Use my note", "binding": "local",
             "documents": {"morning.txt": "matching passage"}}]
    async with open_managed_batch(run.direct, rows) as batch:
        row, = await asyncio.wait_for(batch.wait(), 10)
        assert row["answer"] == "answer"
        current, = batch.status()["objectives"]
        assert current["document_matches"] == counts
        assert ("No document lookup recorded" in current["status_line"]) == (not counts)
        assert all(term not in json.dumps(current) for term in ("morning.txt", "matching", "absent", "Use my note"))


async def test_repeated_section_explains_the_failure_without_leaking_partial_text(tmp_path, monkeypatch):
    run = Run(tmp_path, "simple", [])

    async def repeat(client, messages, *args, **kwargs):
        run.calls.append(messages)
        return {"text": '{"chunk":"private first section"}', "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", repeat)
    rows = [{"id": "repeat", "design": "simple", "task": "Finish", "binding": "local"}]
    for _ in range(2):
        async with open_managed_batch(run.direct, rows) as batch:
            row, = await asyncio.wait_for(batch.wait(), 10)
            assert row["status"] == "failed" and not row.get("answer")
            assert "invalid or repeated section" in row["error"] and "private" not in row["error"]
            assert len(run.calls) == 3


@pytest.mark.parametrize("failure", ["truncated", "unfinished", "invalid"])
async def test_simple_batch_limits_also_apply_to_repairs_and_continuations(tmp_path, monkeypatch, failure):
    run = Run(tmp_path, "simple", [])

    async def generate(client, messages, max_output, **_kwargs):
        run.calls.append(messages)
        if failure == "truncated":
            raise IncompleteGeneration({"text": '{"final":"partial"}', "model": "fixture"}, "length", max_output)
        return {"text": '{"chunk":"unfinished"}' if failure == "unfinished" else "invalid", "model": "fixture"}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    count = 3 if failure == "truncated" else 1
    rows = [{"id": "limited", "design": "simple", "task": "Write a program", "binding": "local",
             "budget": {"max_calls": count}}]
    for _ in range(2):
        async with open_managed_batch(run.direct, rows) as batch:
            row, = await asyncio.wait_for(batch.wait(), 10)
            assert row["status"] == "failed" and not row.get("answer")
            if failure == "truncated":
                assert row["error"] == ModelOutputLimit.message
            assert len(run.calls) == count


@pytest.mark.parametrize("direct", [False, True])
async def test_search_can_use_a_confirmed_repaired_decision_once(tmp_path, monkeypatch, mcp_extra, direct):
    peer = search_peer()
    peer.install(monkeypatch)
    run = Run(tmp_path, "simple", ["truncated", '{"lookup":"PEP"}', '{"final":"618"}'], web=True)
    for _ in range(2):
        async with run.open(direct=direct) as io:
            result = await (_invoke(io) if direct else invoke(io))
            assert result["answer"] == "618"
    assert len(run.calls) == 3 and peer.methods().count("tools/call") == 1


@pytest.mark.parametrize("direct", [False, True])
@pytest.mark.parametrize("correction", ['{"final":"I could not compute the result."}', '{"query":"again"}'])
async def test_simple_rejects_query_shaped_final_after_two_tool_observations(
    tmp_path, monkeypatch, mcp_extra, direct, correction,
):
    peer = search_peer()
    peer.reply["content"][0]["text"] = (
        "Title: Calculation unavailable\nURL: https://example.org/fixture\nHighlights:\n"
        "Calculation error. Missing input."
    )
    peer.install(monkeypatch)
    run = Run(tmp_path, "simple", ['{"lookup":"first"}', '{"lookup":"second"}',
                                  '{"query":"again"}', correction], web=True)
    for _ in range(2):
        async with run.open(direct=direct) as io:
            drive = _invoke if direct else invoke
            if "query" in correction:
                reason = "usable decision" if direct else "Invalid simple response at decide-3"
                with pytest.raises(ValueError, match=reason):
                    await drive(io)
            else:
                assert (await drive(io))["answer"] == "I could not compute the result."
    assert len(run.calls) == 4
    assert "Correct the invalid" in str(run.calls[-1])
    assert peer.methods().count("tools/call") == 2


async def test_raw_search_model_leaves_reply_validation_to_its_caller(tmp_path, monkeypatch, mcp_extra):
    peer = search_peer()
    peer.reply["content"][0]["text"] = (
        "Title: Incomplete inputs\nURL: https://example.org/fixture\nHighlights:\n"
        "Calculation error. Need two probability rows and a positive threshold."
    )
    peer.install(monkeypatch)
    malformed = '{"query":"another calculation"}'
    run = Run(tmp_path, "simple", ['{"lookup":"first"}', '{"lookup":"second"}', malformed], web=True)
    async with run.open(direct=True) as io:
        observations = []
        for index in range(2):
            turn = f"decide-{index}"
            response = await io.search_model("general", "decide", "Request a lookup.", "Check.", turn, observations)
            observations.append(await io.simple_lookup(json.loads(response)["lookup"], f"lookup-{index}",
                                                       producing_turn=turn))
        result = await io.search_model("general", "answer", "Plain text only. No tools.",
                                       "Explain the outcome.", "decide-2", observations)
        assert result == malformed
        assert len(io.runtime.records.scan("mcp/call/")) == 2
    assert peer.methods().count("tools/call") == 2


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
    ("simple", ["invalid", "still invalid"]),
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
