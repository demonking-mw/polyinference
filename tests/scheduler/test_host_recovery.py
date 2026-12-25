"""Interrupt a managed SDK host at durable boundaries, using only local scripted peers."""

import asyncio
import multiprocessing
import os
import threading
from contextlib import closing
from datetime import timedelta

import pytest
from test_workspace import body, control, wait_for

from polyinference.config import Endpoint, RuntimeConfig
from polyinference.primitives import now
from polyinference.runtime import mcp_deadline
from polyinference.runtime.inference import HTTPInference, ProviderError
from polyinference.runtime.mcp_deadline import MCPDeadline
from polyinference.runtime.storage import Records
from polyinference.scheduler.batch import HostProgram, Workflow, WorkStep, open_managed_batch
from polyinference.scheduler.batch.operator import BATCH, RESULT
from polyinference.ui_workspace import Workspace


@pytest.fixture
def settings(tmp_path):
    return RuntimeConfig(
        repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=Endpoint(model="near", inference_location="local"),
        cloud=Endpoint(model="far", inference_location="cloud"),
        role_bindings={"general": "local", "local": "local", "cloud": "cloud"},
        max_workers=1, prepare_repository=False, builtin_web_search=False,
        chatgpt_search_enrollment=str(tmp_path / "no-enrollment"), model_call_retries=0,
    )


def _read_batch(config, cut):
    if cut == "queued-batch":
        return open_managed_batch(config, [
            dict(id="supply", design="simple", task="Read the marker", task_classification="public", binding="local"),
        ])
    program = Workflow("1", (WorkStep("check", prompt="Check marker."),), "check")
    return open_managed_batch(config, [
        dict(id="supply", design="host", program="read", task="Read the marker", budget={"max_calls": 1}),
    ], programs={"read": program})


def _interrupt_workspace(raw, cut, pipe):
    """Kill a real driver during preparation, submission or receipt settlement."""
    publish = Records.compare_and_publish
    calls = []

    async def generate(client, messages, *args, **kwargs):
        calls.append(client.endpoint.model)
        if cut in {"retry", "published-failure"} or cut == "raw-retry" and len(calls) == 1:
            raise ProviderError("outage", category="service_unavailable")
        if cut.startswith("raw-") or cut == "published-over":
            used = 100000 if cut.endswith("-over") else 7
            text = '{"final":"A17"}' if cut != "raw-bytes" else "x" * 20000
            return {"model": client.endpoint.model, "text": text,
                    "usage": {"total_tokens": used, "output_tokens": used}}
        return {"model": client.endpoint.model, "text": '{"lookup":"Amber"}', "usage": {"total_tokens": 7}}

    def commit(records, expected, updates, immutable=None):
        # Observe a committed submission marker before the next effect
        # transition, including if the preceding writes share a commit.
        if cut == "submitting":
            for key, effect in updates.items():
                if key.startswith("effect/") and effect["state"] == "active":
                    assert not records.db.in_transaction
                    original = records.get(key)[1]
                    assert original["state"] == "submitting"
                    pipe.send((calls, original["request"]))
                    os._exit(73)
        result = publish(records, expected, updates, immutable)
        # Kill the worker between individual journal writes. With a shared
        # transaction none of the interrupted handoff can survive on its own.
        if (cut == "counted" and any(k.startswith("budget/model-calls/") for k in updates)
                or cut == "allocated" and any(k.startswith("allocation/") for k in immutable or ())
                or cut == "priced" and any(k.startswith("spend-allocation/") for k in immutable or ())):
            pipe.send((calls, records.scan("effect/")[0][2]["request"]))
            os._exit(73)
        if records.db.in_transaction:
            return result
        if cut.startswith("raw-"):
            for key in immutable or ():
                if key.startswith("model-response/"):
                    op = key.removeprefix("model-response/")
                    pipe.send((calls, records.get("effect/" + op)[1]["request"]))
                    os._exit(73)
        for key, effect in updates.items():
            if not key.startswith("effect/"):
                continue
            if cut == "settlement" and effect.get("reconciliation") == "retained_completed_response":
                pipe.send((calls, effect["request"]))
                os._exit(73)
            step = effect["request"]["logical_step_id"]
            if (cut == "published-lookup" and step == "lookup-0" and effect["state"] == "succeeded"
                    or cut in {"published-failure", "published-over"} and effect["state"] == "failed"):
                pipe.send((calls, effect["request"]))
                os._exit(73)
            if effect["state"] == "prepared" and cut in {"pause", "cancel", "stop_sending_at", "expires_at"}:
                if cut in {"pause", "cancel"}:
                    ws.host.control(dict(action=cut, id="ac" * 16, revision=1, state_root_id=ws.host.store.root_id))
                pipe.send((calls, effect["request"]))
                os._exit(73)
            if effect["state"] == "prepared" and (step == cut or cut == "retry" and step.startswith("model-retry-")):
                pipe.send((calls, effect["request"]))
                os._exit(73)
        return result

    HTTPInference.generate = generate
    Records.compare_and_publish = commit
    if cut.startswith("queued"):
        from polyinference.runtime.mcp import MCPBroker

        async def queued(broker, request):
            call = broker.records.get("mcp/call/" + request.operation_id)[1]
            assert call["state"] == "queued" and not broker.sessions
            if cut in {"queued-pause", "queued-cancel"}:
                ws.host.control(dict(action=cut.split("-")[1], id="ac" * 16, revision=1,
                                     state_root_id=ws.host.store.root_id))
            pipe.send((calls, call))
            os._exit(73)

        MCPBroker.dispatch = queued
    config = RuntimeConfig.model_validate_json(raw, context={"resolve_environment_capacity": False})
    if cut.endswith("-batch"):
        async def run():
            async with _read_batch(config, cut) as batch:
                await batch.wait(until_blocked=True)

        asyncio.run(run())
        os._exit(74)
    ws = Workspace(config)
    source = {"public_search": True} if cut.startswith("queued") else {"documents": {"item.txt": "Amber A17"}}
    window = {cut: (now() + timedelta(seconds=60)).isoformat()} if cut in {"stop_sending_at", "expires_at"} else {}
    if cut in {"raw-stop", "raw-expire", "queued-stop", "queued-expire"}:
        bound = "expires_at" if cut.endswith("-expire") else "stop_sending_at"
        window = {bound: (now() + timedelta(seconds=60)).isoformat()}
    if cut.startswith("published-"):
        window = {"expires_at": (now() + timedelta(seconds=60)).isoformat()}
    ws.start(dict(body(ws, "Read the marker", **window), id="ac" * 16, **source))
    threading.Event().wait(10)
    os._exit(74)


def _crash_workspace(settings, cut):
    context = multiprocessing.get_context("spawn")
    receive, send = context.Pipe(duplex=False)
    with receive, send:
        child = context.Process(target=_interrupt_workspace, args=(settings.model_dump_json(), cut, send))
        child.start()
        try:
            child.join(15)
            assert child.exitcode == 73
            return receive.recv()
        finally:
            if child.is_alive():
                child.kill()
                child.join()


@pytest.mark.parametrize("cut", ["decide-0", "counted", "allocated", "priced", "retry", "lookup-0", "decide-1"])
def test_reopen_workspace_prepared_action_on_the_original_process(settings, monkeypatch, cut):
    if cut == "retry":
        settings = settings.model_copy(update={"model_call_retries": 1, "model_retry_delay_ms": 1})
    if cut in {"counted", "allocated", "priced"}:
        settings = settings.model_copy(update={
            "limits": settings.limits.model_copy(update={"max_model_calls": 1, "final_phase_reserve": None}),
            "local": settings.local.model_copy(update={"estimated_microusd_per_token": 1}),
        })
    calls, original = _crash_workspace(settings, cut)
    pid = original["scope"]["process_id"]

    async def generate(client, messages, *args, **kwargs):
        calls.append(client.endpoint.model)
        text = '{"final":"A17"}' if "A17" in str(messages) else '{"lookup":"Amber"}'
        return {"model": client.endpoint.model, "text": text, "usage": {"total_tokens": 7}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    for _ in range(2):
        with closing(Workspace(settings)) as ws:
            assert not ws.host.error
            row = wait_for(lambda: next((r for r in ws.runs.values() if r["status"] in {
                "completed", "failed", "reconciliation"}), None))
            assert row["status"] == "completed" and row["answer"] == "A17" and not row.get("error")
            records = ws.host.runtime.records
            saved = ws.host.call(records.get, "effect/" + original["operation_id"])[1]
            assert saved["request"] == original and saved["state"] == "succeeded"
            assert ws.host.call(records.get, "budget/steps/" + pid)[1]["used"] == (2 if cut == "retry" else 1)
            residents = ws.host.call(records.scan, "process-residency/")
            assert len(residents) == 3 and all(r["state"] == "released" for _, _, r in residents)
            assert len(calls) == (3 if cut == "retry" else 2)
            assert ws.host.call(ws.host.monitor)["items"][0]["attempts"] == len(calls)
            counters = ws.host.call(records.scan, "budget/model-calls/")
            assert sum(row["used"] for _, _, row in counters) == len(calls)
            if cut in {"counted", "allocated", "priced"}:
                assert ws.host.call(records.get, "budget/run")[1]["reserved_or_used"] == 14
                assert ws.host.call(records.get, "spend/run")[1]["estimated_microusd"] == 14


@pytest.mark.parametrize("cut", ["raw-reply", "raw-retry", "raw-stop", "raw-expire", "raw-over", "raw-bytes", "settlement"])
def test_reopen_artifact_before_effect_publication(settings, monkeypatch, cut):
    if cut == "raw-retry":
        settings = settings.model_copy(update={"model_call_retries": 1, "model_retry_delay_ms": 1})
    if cut == "raw-bytes":
        settings = settings.model_copy(update={"limits": settings.limits.model_copy(update={"max_output_bytes": 4096})})
    calls, request = _crash_workspace(settings, "raw-reply" if cut == "settlement" else cut)
    if cut == "settlement":
        repeated, recovered = _crash_workspace(settings, "settlement")
        assert repeated == [] and recovered == request
    if cut in {"raw-stop", "raw-expire"}:
        clock = mcp_deadline.monotonic_ns
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: clock() + 90_000_000_000)

    other = []

    async def unexpected(client, messages, *_args, **_kwargs):
        if "Independent question" in str(messages):
            other.append(client.endpoint.model)
            return {"text": '{"final":"yes"}', "model": client.endpoint.model, "usage": {"total_tokens": 2}}
        calls.append("repeated")
        raise AssertionError("An artifact cannot authorize a new call")

    monkeypatch.setattr(HTTPInference, "generate", unexpected)
    for reopen in range(2):
        with closing(Workspace(settings)) as ws:
            assert not ws.host.error
            key = "ac" * 16
            wait_for(lambda: ws.runs[key]["status"] not in {"running", "claimed", "queued"})
            failed = cut in {"raw-over", "raw-bytes", "raw-expire"}
            assert ws.runs[key]["status"] == ("failed" if failed else "completed")
            assert ws.runs[key]["answer"] == (None if failed else "A17")
            records = ws.host.runtime.records
            op = request["operation_id"]
            effect = ws.host.call(records.get, "effect/" + op)[1]
            assert effect["state"] == ("failed" if cut in {"raw-over", "raw-bytes"} else "succeeded")
            assert effect["reconciliation"] == "retained_completed_response"
            assert ws.host.call(records.get, "allocation/" + op)[1]["settled"]
            assert all(r["state"] == "released" for _, _, r in ws.host.call(records.scan, "reservation/"))
            expected = "hibernated" if cut in {"raw-over", "raw-bytes"} else "released"
            assert all(r["state"] == expected for _, _, r in ws.host.call(records.scan, "process-residency/"))
            assert ws.host.call(ws.host.monitor)["items"][0]["attempts"] == len(calls)
            if reopen == 1:
                second = ws.start(body(ws, "Independent question"))["id"]
                wait_for(lambda: ws.runs[second]["status"] == "completed")
                assert other == ["near"]
    assert calls == ["near"] * (2 if cut == "raw-retry" else 1)


@pytest.mark.parametrize("fault", ["no-reply", "wrong-scope", "route", "intent", "size"])
def test_retained_reply_requires_matching_evidence(settings, monkeypatch, fault):
    calls, request = _crash_workspace(settings, "raw-reply")
    op = request["operation_id"]
    get = Records.get

    def read(records, key):
        saved = get(records, key)
        if key == "model-response/" + op and saved:
            if fault == "no-reply":
                return None
            if fault == "wrong-scope":
                saved[1]["response_ref"]["scope"]["process_id"] = "other"
            if fault == "size":
                saved[1]["response_ref"]["size_bytes"] += 1
        elif key == "scheduler/routing/attempt/" + op and saved:
            if fault == "route":
                saved[1]["binding"] = "cloud"
            if fault == "intent":
                saved[1]["intent_digest"] = "sha256:" + "0" * 64
        return saved

    async def unexpected(*args, **kwargs):
        calls.append("repeated")
        raise AssertionError("A missing or mismatched receipt cannot release a hold")

    monkeypatch.setattr(Records, "get", read)
    monkeypatch.setattr(HTTPInference, "generate", unexpected)
    with closing(Workspace(settings)) as ws:
        assert not ws.host.error and ws.runs["ac" * 16]["status"] == "reconciliation"
        records = ws.host.runtime.records
        assert ws.host.call(records.get, "effect/" + op)[1]["state"] == "uncertain"
        assert ws.host.call(records.get, "reservation/local/" + op)[1]["state"] == "held"
        assert calls == ["near"]


@pytest.mark.parametrize("cut,status", [
    ("cancel", "cancelled"), ("pause", "queued"), ("stop_sending_at", "failed"), ("expires_at", "failed"),
])
def test_inherited_preparation_cannot_strand_the_only_worker(settings, monkeypatch, cut, status):
    calls, original = _crash_workspace(settings, cut)
    key = "ac" * 16
    pid = original["scope"]["process_id"]
    if cut.endswith("_at"):
        clock = mcp_deadline.monotonic_ns
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: clock() + 90_000_000_000)

    async def generate(client, messages, *_args, **_kwargs):
        calls.append("original" if "Read the marker" in str(messages) else "other")
        return {"model": client.endpoint.model, "text": '{"final":"done"}', "usage": {"total_tokens": 7}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    for attempt in range(2):
        with closing(Workspace(settings)) as ws:
            records = ws.host.runtime.records
            active = cut == "pause" and attempt
            assert not ws.host.error
            assert ws.host.call(records.get, "process-residency/" + pid)[1]["state"] == "released"
            assert ws.runs[key]["status"] == ("completed" if active else status)
            retained = ws.host.call(records.get, "effect/" + original["operation_id"])[1]
            assert retained["request"] == original
            assert retained["state"] == ("succeeded" if active else "prepared")
            if attempt == 0:
                other = ws.start(body(ws, "Independent question"))["id"]
                wait_for(lambda: ws.runs[other]["status"] == "completed")
                assert calls == ["other"]
                if cut == "pause":
                    control(ws, key, "resume")
                    wait_for(lambda: ws.runs[key]["status"] == "completed")
    assert calls == (["other", "original"] if cut == "pause" else ["other"])


@pytest.mark.parametrize("cut", ["published-lookup", "published-failure", "published-over"])
def test_expired_published_step_does_not_retain_a_wait(settings, monkeypatch, cut):
    calls, original = _crash_workspace(settings, cut)
    pid, op = original["scope"]["process_id"], original["operation_id"]
    clock = mcp_deadline.monotonic_ns
    monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: clock() + 90_000_000_000)

    async def generate(client, messages, *_args, **_kwargs):
        calls.append("independent" if "Independent question" in str(messages) else "repeated")
        return {"text": '{"final":"yes"}', "model": client.endpoint.model, "usage": {"total_tokens": 2}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    for attempt in range(2):
        with closing(Workspace(settings)) as ws:
            assert not ws.host.error
            records = ws.host.runtime.records
            effect = ws.host.call(records.get, "effect/" + op)[1]
            assert effect["request"] == original
            assert effect["state"] == ("succeeded" if cut == "published-lookup" else "failed")
            assert ws.host.call(records.get, "process-status/" + pid)[1]["pending_operations"] == []
            assert ws.host.call(records.get, "process-residency/" + pid)[1]["state"] == "released"
            assert ws.runs["ac" * 16]["status"] == "failed"
            if not attempt:
                other = ws.start(body(ws, "Independent question"))["id"]
                wait_for(lambda: ws.runs[other]["status"] == "completed")
                prior = effect
            assert effect == prior
            assert calls == ["near", "independent"]


@pytest.mark.parametrize("fault", ["submitting", "changed_parent", "permit", "cancel"])
def test_workspace_recovery_requires_unambiguous_preparation(settings, monkeypatch, fault):
    calls, original = _crash_workspace(settings, "submitting" if fault == "submitting" else "decide-0")
    pid = original["scope"]["process_id"]
    get, scan = Records.get, Records.scan

    def read(records, key):
        saved = get(records, key)
        if fault == "changed_parent" and key.endswith("/graph/intent/decide-0") and saved:
            saved[1]["parent"] = "unrelated"
        if fault == "cancel" and key == "process-control/" + pid:
            return 1, {"cancel_requested": True}
        return saved

    def retained(records, prefix):
        rows = scan(records, prefix)
        if fault == "permit" and prefix == "permit/":
            rows.append(("permit/busy", 1, {"process_id": pid}))
        return rows

    async def generate(*args, **kwargs):
        calls.append("unexpected")
        raise AssertionError("A pending action was dispatched without proof")

    monkeypatch.setattr(Records, "get", read)
    monkeypatch.setattr(Records, "scan", retained)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        assert not ws.host.error
        assert ws.runs["ac" * 16]["status"] == "reconciliation"
        # Graph parentage controls replay, independently of whether the OS
        # can prove the inherited process had not issued its effect.
        expected = "released" if fault == "changed_parent" else "resident"
        assert ws.host.call(ws.host.runtime.records.get, "process-residency/" + pid)[1]["state"] == expected
        assert not calls


@pytest.mark.parametrize("cut", ["published-lookup", "published-failure"])
def test_incomplete_terminal_evidence_keeps_the_original_wait(settings, monkeypatch, cut):
    from polyinference.scheduler import workspace
    from polyinference.scheduler.replies import recover_replies

    _, original = _crash_workspace(settings, cut)
    op = original["operation_id"]
    status = "process-status/" + original["scope"]["process_id"]
    checked = []

    async def verify(runtime):
        records = runtime.records
        scan = records.scan
        key = "effect/" + op
        rev, effect = records.get(key)
        before = records.get(status)
        assert before[1]["pending_operations"] == [op]
        for change in (dict(operation_id="other"), dict(execution_termination="unknown"), dict(output_refs=[]),
                       dict(scope={}), dict(effects="unknown")):
            with monkeypatch.context() as fault:
                altered = dict(effect, result={**effect["result"], **change})
                fault.setattr(records, "scan", lambda prefix: [(key, rev, altered)] if prefix == "effect/" else scan(prefix))
                await recover_replies(runtime)
                assert records.get(status) == before
        checked.append(op)
        await recover_replies(runtime)
        assert not records.get(status)[1]["pending_operations"]

    clock = mcp_deadline.monotonic_ns
    monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: clock() + 90_000_000_000)
    monkeypatch.setattr(workspace, "recover_replies", verify)
    with closing(Workspace(settings)) as ws:
        assert not ws.host.error and checked == [op]


def _drained(batch):
    assert not batch.dispatcher.active and not batch.dispatcher.waiting
    assert not batch.dispatcher.router.claims and not batch.dispatcher.router.ledger.pending
    assert not batch.registered and not batch.tasks
    assert not batch.status()["holds"]
    assert all(row["state"] != "resident" for _, _, row in batch.records.scan("process-residency/"))


async def test_workflow_collects_saved_model_response_under_original_call_limit(settings, monkeypatch):
    config = settings.model_copy(update={"local": settings.local.model_copy(update={"estimated_microusd_per_token": 2})})
    calls, request = _crash_workspace(config, "raw-batch")

    async def repeat(*_args, **_kwargs):
        calls.append("repeat")
        raise AssertionError("The retained step must not send another query")

    monkeypatch.setattr(HTTPInference, "generate", repeat)
    for _ in range(2):
        async with _read_batch(config, "raw-batch") as batch:
            row, = await asyncio.wait_for(batch.wait(until_blocked=True), 6)
            assert row["status"] == "completed" and row["answer"] == '{"final":"A17"}'
            assert batch.records.get("effect/" + request["operation_id"])[1]["request"] == request
            assert batch.status()["objectives"][0]["inference"]["attempts"] == 1
            assert batch.records.get("budget/run")[1]["reserved_or_used"] == 7
            assert batch.records.get("spend/run")[1]["estimated_microusd"] == 14
            _drained(batch)
    assert calls == ["near"]


def _review(settings, computed):
    async def copy(task, documents, inputs):
        computed.append(task)
        return task

    async def join(task, documents, inputs):
        computed.append(task)
        return inputs["source"] + " " + inputs["read"]

    programs = {
        "copy": HostProgram("1", copy),
        "review": Workflow("1", (WorkStep("read", prompt="Review."),
                                 WorkStep("join", ("read",), compute=join)), "join"),
    }
    rows = [dict(id="source", design="host", program="copy", task="first")]
    return open_managed_batch(settings, rows, programs=programs, allow_add=1)


def _interrupt(raw, cut):
    """Die after the write commits, without closing the kernel or running driver cleanup."""
    async def generate(client, *args, **kwargs):
        return {"model": client.endpoint.model, "text": "accepted", "usage": {"total_tokens": 7}}

    async def drive():
        async with _review(RuntimeConfig.model_validate_json(raw), []) as batch:
            batch.correct("source", expected_revision=1, task="revised")
            batch.submit(dict(id="report", design="host", task="combine", program="review",
                              depends_on=["source"], dependency_revisions={"source": 2},
                              budget={"max_calls": 1}))
            put_once = batch.records.put_once

            def publish(key, body):
                result = put_once(key, body)
                if key == cut:
                    os._exit(73)
                return result

            batch.records.put_once = publish
            await batch.wait()

    HTTPInference.generate = generate
    asyncio.run(drive())


@pytest.mark.parametrize("cut,expected", [
    (BATCH + "/host-result/source", ["combine"]),
    (BATCH + "/host-result/report/join", []),
])
async def test_recover_calculation_before_process_finish(settings, monkeypatch, cut, expected):
    child = multiprocessing.get_context("spawn").Process(target=_interrupt, args=(settings.model_dump_json(), cut))
    child.start()
    try:
        child.join(15)
        assert child.exitcode == 73
    finally:
        if child.is_alive():
            child.kill()
            child.join()

    computed, sent = [], []

    async def generate(client, *args, **kwargs):
        sent.append(client.endpoint.model)
        return {"model": client.endpoint.model, "text": "accepted", "usage": {"total_tokens": 7}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    async with _review(settings, computed) as batch:
        pid = "batch-source.host-run" if expected else "batch-report.host-join"
        assert batch.records.get("process/" + pid)[1]["state"] == "running"
        saved = batch.records.get(cut)
        source, report = await asyncio.wait_for(batch.wait(), 5)
        assert source["input_revision"] == 2 and source["answer"] == "revised"
        assert report["answer"] == "revised accepted"
        assert batch.rows["report"]["dependency_revisions"] == {"source": 2}
        assert batch.records.get(BATCH + "/dependencies/report")[1]["source"] == {
            "input": batch.rows["source"]["digest"], "output": source["artifact"]["digest"]}
        assert batch.records.get(cut) == saved
        process = batch.records.get("process/" + pid)[1]
        assert process["state"] == "completed" and process["output_refs"] == [saved[1]["artifact"]]
        _drained(batch)
    async with _review(settings, computed) as batch:
        assert await batch.wait() == [source, report]
        usage = batch.status()["objectives"][1]["inference"]
        assert usage["attempts"] == 1 and usage["accounted_tokens"] == 7
        _drained(batch)
    assert computed == expected
    assert len(sent) == len(expected)


@pytest.mark.parametrize("action,status", [
    ("cancel", "cancelled"), ("expire", "expired"), ("stop_sending", "completed"),
])
async def test_collect_handoff_without_publishing_late_answers(settings, monkeypatch, action, status):
    stop = now() + timedelta(minutes=1)
    end = stop + timedelta(minutes=1)
    calls = []
    remaining = MCPDeadline.remaining

    async def generate(client, *args, **kwargs):
        calls.append(client.endpoint.model)
        if action == "cancel":
            batch.control("report", "cancel")
        else:
            closed = end if action == "expire" else stop
            monkeypatch.setattr(MCPDeadline, "remaining",
                                lambda deadline: 0 if deadline.cutoff <= closed else remaining(deadline))
        return {"model": client.endpoint.model, "text": "accepted", "usage": {"total_tokens": 7}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [dict(id="report", design="host", task="review", program="read", budget={"max_calls": 1},
                 preferences={"stop_sending_at": stop.isoformat(), "expires_at": end.isoformat()})]
    programs = {"read": Workflow("1", (WorkStep("read", prompt="Review."),), "read")}
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        [report] = await asyncio.wait_for(batch.wait(), 5)
        assert report["status"] == status
        assert batch.records.get("scheduler/workflow/report/read")
        if status == "completed":
            assert report["answer"] == "accepted"
        else:
            assert "answer" not in report and not batch.records.get(RESULT + "report")
        _drained(batch)
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        assert await batch.wait() == [report]
        [row] = batch.status()["objectives"]
        assert row["sent"] and row["inference"]["attempts"] == 1
        assert row["inference"]["in_flight"] == 0 and row["inference"]["accounted_tokens"] == 7
        _drained(batch)
    assert len(calls) == 1


@pytest.mark.parametrize("window", ["stop_sending_at", "expires_at"])
async def test_step_delivery_observes_expiry_but_can_follow_send_cutoff(settings, monkeypatch, window):
    stop = now() + timedelta(minutes=1)
    calls, joined = [], []

    async def generate(client, *args, **kwargs):
        calls.append(client.endpoint.model)
        elapsed = mcp_deadline.monotonic_ns() + 90_000_000_000
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: elapsed)
        return {"model": client.endpoint.model, "text": "accepted", "usage": {"total_tokens": 7}}

    async def join(task, documents, inputs):
        joined.append(inputs["read"])
        return inputs["read"]

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [dict(id="report", design="host", task="review", program="review",
                 step_preferences={"read": {window: stop.isoformat()}})]
    programs = {"review": Workflow("1", (WorkStep("read", prompt="Read."),
                                         WorkStep("join", ("read",), compute=join)), "join")}
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        [report] = await asyncio.wait_for(batch.wait(), 5)
        if window == "expires_at":
            assert report["status"] == "expired" and not joined
        else:
            assert report["answer"] == "accepted" and joined == ["accepted"]
        assert len(calls) == 1 and batch.records.scan("effect/")[0][2]["state"] == "succeeded"
        _drained(batch)


@pytest.mark.parametrize("reopen", [False, True])
@pytest.mark.parametrize("window", ["objective", "stop_sending_at", "expires_at"])
async def test_elapsed_cutoff_blocks_fresh_model_after_prior_handoff(settings, monkeypatch, reopen, window):
    stop = now() + timedelta(minutes=1)
    elapsed = mcp_deadline.monotonic_ns() + 90_000_000_000
    calls = []

    def roll_back_clock():
        # The wall time still precedes the saved cutoff, but its elapsed allowance is gone.
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: elapsed)

    async def generate(client, *args, **kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            if reopen:
                batch.control("report", "pause")
            else:
                roll_back_clock()
        return {"model": client.endpoint.model, "text": "accepted", "usage": {"total_tokens": 7}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [dict(id="report", design="host", task="review", program="review")]
    if window == "objective":
        rows[0]["preferences"] = {"stop_sending_at": stop.isoformat()}
    else:
        rows[0]["step_preferences"] = {"write": {window: stop.isoformat()}}
    programs = {"review": Workflow("1", (WorkStep("read", prompt="Read."),
                                        WorkStep("write", ("read",), prompt="Write.")), "write")}
    if reopen:
        async with open_managed_batch(settings, rows, programs=programs) as batch:
            for _ in range(200):
                if batch.rows["report"]["paused"] and batch.dispatcher.waiting:
                    break
                await asyncio.sleep(0.01)
            assert batch.dispatcher.waiting and batch.records.get("scheduler/workflow/report/read")
        roll_back_clock()
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        if reopen:
            batch.control("report", "resume")
        [report] = await asyncio.wait_for(batch.wait(), 5)
        assert len(calls) == 1
        assert report["status"] == "expired"
        assert batch.status()["objectives"][0]["inference"]["attempts"] == 1
        _drained(batch)


async def test_elapsed_cutoff_fences_retry_inside_a_granted_step(tmp_path, monkeypatch):
    from test_graphs import Run

    from polyinference.scheduler.graphs import invoke

    run = Run(tmp_path, "simple", [503, '{"final":"late"}'])
    respond = run.respond
    clock = MCPDeadline.start(now() + timedelta(seconds=30))

    async def temporary_failure(request):
        reply = await respond(request)
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: clock.monotonic_cutoff_ns)
        return reply

    run.respond = temporary_failure
    async with run.open(stop_sending_at=clock.cutoff, send_clock=clock) as io:
        with pytest.raises(RuntimeError):
            await invoke(io)
        assert len(run.calls) == len(io.dispatcher.router.ledger.snapshot()) == 1
        assert not io.runtime.uncertain() and not io.dispatcher.router.claims


async def test_new_tool_scope_keeps_elapsed_cutoff_during_discovery(tmp_path, monkeypatch, mcp_extra):
    from mcp_support import client, process
    from test_mcp_transport import Peer, http_config

    from polyinference.runtime.kernel import KernelRuntime
    from polyinference.scheduler.dispatch import Dispatcher, open_managed, prepare_config

    peer = Peer()
    peer.install(monkeypatch)
    runtime = KernelRuntime(prepare_config(http_config(tmp_path)))
    send = MCPDeadline.start(now() + timedelta(seconds=60))

    async def finish_window(message):
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: send.monotonic_cutoff_ns)

    peer.on_list = finish_window
    try:
        await open_managed(runtime)
        gate = Dispatcher(runtime)
        gate.register("read", agent="owner", sequence=1, cutoff=send.cutoff + timedelta(minutes=1),
                      stop_sending_at=send.cutoff, send_clock=send)
        process(runtime, "step", ["test.echo"], invocation="read")
        tools = client(runtime, "step", invocation="read")

        async def perform():
            return await tools.call("test.echo", {"message": "hello"}, step="attempt")

        # Starting this step after a rollback must not give discovery a fresh minute.
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: send.monotonic_cutoff_ns - 5_000_000_000)
        result = await asyncio.wait_for(gate.start_process("read", "step", perform), 5)
        assert "tools/list" in peer.methods() and "tools/call" not in peer.methods()
        assert (result.error_code, result.execution_termination) == ("deadline", "not_started")
        assert not runtime.uncertain() and not runtime.mcp.control_holds()
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
    finally:
        await runtime.close()


@pytest.mark.parametrize("fail", [False, True])
async def test_cancellation_with_a_running_and_a_waiting_worker(settings, fail):
    ran = []

    async def compute(task, documents, inputs):
        ran.append(task)
        if task == "first":
            batch.control("second", "cancel")
            if fail:
                batch.control("first", "cancel")
                raise ValueError("calculation failed during cancellation")
        return task

    programs = {"copy": HostProgram("1", compute)}
    rows = [dict(id=key, design="host", task=key, program="copy", preferences={"priority": "top"})
            for key in ("first", "second", "third")]
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        results = await asyncio.wait_for(batch.wait(), 5)
        assert [r["status"] for r in results] == [
            "cancelled" if fail else "completed", "cancelled", "completed"]
        assert not batch.records.get(RESULT + "second")
        _drained(batch)
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        assert await batch.wait() == results
        _drained(batch)
    assert ran == ["first", "third"]


async def test_calculation_cannot_gain_time_between_acceptance_and_start(settings, monkeypatch):
    ticks = mcp_deadline.monotonic_ns()
    stop = now() + timedelta(minutes=1)
    ran = []

    async def compute(task, documents, inputs):
        ran.append(task)
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: ticks + 70_000_000_000)
        return "too late"

    rows = [dict(id="local", design="host", task="calculate", program="sum",
                 step_preferences={"run": {"expires_at": stop.isoformat()}})]
    async with open_managed_batch(settings, rows, programs={"sum": HostProgram("1", compute)}) as batch:
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: ticks + 50_000_000_000)
        [report] = await asyncio.wait_for(batch.wait(), 5)
        assert ran == ["calculate"] and report["status"] == "expired"
        assert not batch.records.get(BATCH + "/host-result/local")
        assert not batch.records.scan("effect/")
        _drained(batch)
