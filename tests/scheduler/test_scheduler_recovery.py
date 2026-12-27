"""Controlled MCP transport and managed process recovery, without services."""

import asyncio
import json
import multiprocessing
import os
import sqlite3
from datetime import timedelta

import httpx
import pytest
from mcp_support import client, process
from test_graphs import Run
from test_mcp_transport import CHECKOUT_SCHEMA, ECHO_SCHEMA, WRITE_PROGRAM, Peer, http_config

from polyinference.mcp_contracts import MCPConfig, VerifiedToolEvidence
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.runtime.kernel import KernelRuntime
from polyinference.runtime.mcp_deadline import MCPDeadline
from polyinference.scheduler.dispatch import Dispatcher, ManagedIO, open_managed, prepare_config
from polyinference.scheduler.graphs import ManagedSaver, invoke
from polyinference.scheduler.recovery import Recovery


async def test_queue_poll_skips_settled_history_but_kernel_checks_again(tmp_path, monkeypatch, mcp_extra):
    runtime = KernelRuntime(prepare_config(http_config(tmp_path)))
    try:
        await open_managed(runtime)
        records = runtime.records
        prefixes = ("effect/", "mcp/call/", "mcp/control/")
        records.compare_and_publish({}, {}, {prefix + str(i): {"state": "succeeded"}
                                              for prefix in prefixes for i in range(300)})
        recovery = Dispatcher(runtime).recovery
        scan = records.scan
        reads = []

        def counted(prefix):
            if prefix in prefixes:
                reads.append(prefix)
            return scan(prefix)

        monkeypatch.setattr(records, "scan", counted)
        for i in range(5):
            records.put_once(f"effect/other-{i}", {"state": "succeeded"})
            assert not recovery.barrier()
            assert not recovery.conflicts()("other")
            assert not recovery.workers_held()
        assert not reads
        assert not runtime.dispatch_blocked()
        assert set(reads) == set(prefixes)
        monkeypatch.setattr(runtime, "dispatch_blocked", lambda: True)
        assert recovery.barrier()
    finally:
        await runtime.close()


@pytest.mark.parametrize("prefix", ["effect/", "mcp/control/", "mcp/call/"])
async def test_queue_poll_tracks_holds_across_transaction_rollback_and_rebuild(tmp_path, prefix, mcp_extra):
    runtime = KernelRuntime(prepare_config(http_config(tmp_path)))
    key = prefix + "unknown"
    try:
        await open_managed(runtime)
        recovery = Dispatcher(runtime).recovery
        records = runtime.records
        assert not recovery.barrier()
        with pytest.raises(RuntimeError, match="simulated"):
            with records.transaction():
                records.put_once(key, {"state": "uncertain"})
                assert recovery.barrier()
                raise RuntimeError("simulated rollback")
        assert not recovery.barrier()
        records.put_once(key, {"state": "uncertain"})
        assert recovery.barrier()
        with pytest.raises(RuntimeError, match="simulated"):
            with records.transaction():
                records.compare_and_publish({key: 1}, {key: {"state": "failed"}})
                assert not recovery.barrier()
                raise RuntimeError("simulated rollback")
        assert recovery.barrier()
        records.compare_and_publish({key: 1}, {key: {"state": "failed"}})
        assert not recovery.barrier()
        records.db.execute("UPDATE records SET body=? WHERE key=?", ('{"state":"uncertain"}', key))
        assert recovery.barrier()
        # Reconstruct just the barrier, retaining the existing router.
        assert Recovery(runtime).barrier()
        records.compare_and_publish({key: 2}, {key: {"state": "failed"}})
    finally:
        await runtime.close()


@pytest.mark.parametrize("loss", ["INSERT", "UPDATE", "table"])
async def test_queue_poll_discards_damaged_temp_watch_and_keeps_journal_writable(tmp_path, loss):
    from test_routing import config

    runtime = KernelRuntime(prepare_config(config(tmp_path)))
    try:
        await open_managed(runtime)
        records = runtime.records
        db = records.db
        key = "effect/lost-watch"
        if loss == "UPDATE":
            records.put_once(key, {"state": "succeeded"})
        recovery = Dispatcher(runtime).recovery
        assert not recovery.barrier()
        if loss == "table":
            db.execute("DROP TABLE temp.scheduler_dirty")
            assert not recovery.barrier()
        else:
            db.execute(f"DROP TRIGGER temp.scheduler_watch_{loss}")
        if loss == "UPDATE":
            db.execute("UPDATE records SET body=? WHERE key=?", ('{"state":"uncertain"}', key))
        else:
            records.put_once(key, {"state": "uncertain"})
        assert runtime.dispatch_blocked() and recovery.barrier()
        assert not db.execute("SELECT name FROM sqlite_temp_master WHERE name GLOB 'scheduler_watch_*'").fetchall()
        records.compare_and_publish({key: 1}, {key: {"state": "failed"}})
        assert not recovery.barrier()
        records.put_once("effect/next", {"state": "uncertain"})
        assert recovery.barrier()
    finally:
        await runtime.close()


async def test_queue_poll_restores_startup_hold_and_temp_watch_on_savepoint_rollback(tmp_path):
    from test_routing import config

    runtime = KernelRuntime(prepare_config(config(tmp_path)))
    try:
        await open_managed(runtime)
        records = runtime.records
        db = records.db
        key = "effect/preexisting"
        records.put_once(key, {"state": "uncertain"})
        recovery = Dispatcher(runtime).recovery
        assert recovery.barrier()
        version = db.execute("PRAGMA temp.schema_version").fetchone()
        with records.transaction():
            with pytest.raises(RuntimeError, match="rollback"):
                with records.transaction():
                    db.execute("DROP TABLE temp.scheduler_dirty")
                    assert recovery.barrier()
                    records.compare_and_publish({key: 1}, {key: {"state": "failed"}})
                    assert not recovery.barrier()
                    raise RuntimeError("rollback")
            assert recovery.barrier()
        records.compare_and_publish({key: 1}, {key: {"state": "failed"}})
        assert not recovery.barrier()
        assert db.execute("PRAGMA temp.schema_version").fetchone() == version
        # Unrelated DDL retires the optimization, leaving its creator's data alone.
        db.execute("CREATE TEMP TABLE unrelated AS SELECT 1 AS value")
        assert not recovery.barrier()
        assert db.execute("SELECT value FROM temp.unrelated").fetchone() == (1,)
        assert not db.execute("SELECT name FROM sqlite_temp_master WHERE name GLOB 'scheduler_watch_*'").fetchall()
    finally:
        await runtime.close()


async def test_queue_poll_notices_a_change_from_another_connection(tmp_path):
    from test_routing import config

    runtime = KernelRuntime(prepare_config(config(tmp_path)))
    try:
        await open_managed(runtime)
        recovery = Dispatcher(runtime).recovery
        assert not recovery.barrier()
        writer = sqlite3.connect(runtime.config.state_path / "records.sqlite", isolation_level=None)
        try:
            assert not writer.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()
            writer.execute("INSERT INTO records VALUES ('effect/other', 1, ?)", ('{"state":"uncertain"}',))
            assert recovery.barrier()
            writer.execute("UPDATE records SET body=? WHERE key='effect/other'", ('{"state":"failed"}',))
            assert not recovery.barrier()
        finally:
            writer.close()
    finally:
        await runtime.close()


@pytest.mark.parametrize("response", [503, "truncated", '{"final":"618"}'])
async def test_failure_at_model_reply_retains_delivery_without_new_attempts(tmp_path, response):
    run = Run(tmp_path, "simple", [response, '{"final":"retry"}'])
    original = run.respond

    async def fail_policy(request):
        reply = await original(request)
        io.dispatcher.fail_policy(OSError("controller interrupted"))
        return reply

    run.respond = fail_policy
    async with run.open() as io:
        if response == '{"final":"618"}':
            assert (await invoke(io))["answer"] == "618"
        else:
            with pytest.raises(RuntimeError):
                await invoke(io)
        assert len(run.calls) == 1
        assert len(io.dispatcher.router.ledger.snapshot()) == 1
        assert not io.runtime.uncertain()


@pytest.mark.parametrize("phase", ["discovery", "reply"])
async def test_failure_during_mcp_discovery_stops_tool_but_retains_an_issued_reply(
        tmp_path, monkeypatch, mcp_extra, phase):
    peer = Peer()
    peer.install(monkeypatch)
    runtime = KernelRuntime(prepare_config(http_config(tmp_path)))
    try:
        await open_managed(runtime)
        gate = Dispatcher(runtime)
        gate.register("one", agent="desk", sequence=1, cutoff=now() + timedelta(seconds=30))
        process(runtime, "probe", ["test.echo"], invocation="one")
        tools = client(runtime, "probe", invocation="one")

        async def fail_policy(message):
            gate.fail_policy(OSError("controller interrupted"))

        if phase == "discovery":
            peer.on_list = fail_policy
        else:
            peer.on_call = fail_policy

        async def perform():
            return await tools.call("test.echo", {"message": "hello"}, step="read")

        result = await asyncio.wait_for(gate.start_process("one", "probe", perform), 5)
        assert gate.unavailable
        assert peer.methods().count("tools/call") == int(phase == "reply")
        if phase == "discovery":
            assert result.execution_termination == "not_started"
            assert not runtime.records.get("mcp/call/" + result.operation_id)[1].get("sent_at")
        else:
            assert result.state == "succeeded"
        assert not runtime.uncertain() and not runtime.mcp.control_holds()
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
    finally:
        await runtime.close()


def _bounded_retry(path, replies):
    # Exhaust the OS process allowance and the scheduler's independent
    # allowance on the same attempt. Delivery uses neither a second time.
    run = Run(path, "simple", replies)
    caps = run.config.limits.model_copy(update={"max_model_calls": len(replies)})
    run.config = run.config.model_copy(update={"limits": caps})
    return run


async def test_retry_handoff_requires_a_settled_unencumbered_process(tmp_path, monkeypatch):
    run = _bounded_retry(tmp_path, [503, '{"final":"618"}'])
    async with run.open() as io:
        io.dispatcher.releases.watch(asyncio.Event(), [(now() + timedelta(seconds=20), 2)])
        processes = io.runtime.processes
        records = io.runtime.records
        transition = processes.handover_retry
        seen = []

        def check(request, result, owner):
            pid = request.scope.process_id
            key = "process-residency/" + pid
            before = records.get(key)
            assert not transition(request, result, asyncio.current_task())
            for edit in ({"effects": "unknown"}, {"execution_termination": "unknown"}, {"state": "uncertain"}):
                assert not transition(request, result.model_copy(update=edit), owner)
            get, scan = records.get, records.scan
            for changed, fields in (
                ("process/" + pid, {"owner_generation": request.owner_generation + 1}),
                ("process-status/" + pid, {"cleanup_state": "uncertain"}),
                ("process-status/" + pid, {"pending_operations": ["other"]}),
                ("process-status/" + pid, {"cancellation_requested": True}),
                ("process-control/" + pid, {"cancel_requested": True}),
                ("effect/" + result.operation_id, {"result": None}),
            ):
                def read(name):
                    if name == changed:
                        rev, row = get(name) or (0, {})
                        return rev, {**row, **fields}
                    return get(name)

                with monkeypatch.context() as patch:
                    patch.setattr(records, "get", read)
                    assert not transition(request, result, owner)
            for changed, extra in (
                ("permit/", {"process_id": pid}),
                ("reservation/", {"process_id": pid, "state": "held"}),
                ("reservation/", {"process_id": pid, "state": "waiting"}),
                ("effect/", {"request": {"scope": {"process_id": pid}}, "state": "uncertain"}),
                ("mcp/control/", {"process_id": pid, "state": "dispatch_intent"}),
                ("mcp/pool/", {"holds": {"process/" + pid: "tool"}}),
            ):
                def rows(prefix):
                    return [*scan(prefix), (prefix + "other", 1, extra)] if prefix == changed else scan(prefix)

                with monkeypatch.context() as patch:
                    patch.setattr(records, "scan", rows)
                    assert not transition(request, result, owner)
            assert records.get(key) == before
            seen.append(pid)
            return transition(request, result, owner)

        monkeypatch.setattr(processes, "handover_retry", check)
        assert (await invoke(io))["answer"] == "618"
        assert len(seen) == 1 and len(run.calls) == 2


def _short_revision(path, cutoff, remaining):
    original = [f"Leave item {i} on the old shelf" for i in range(1, 45)]
    task = "Change item 23 to the new shelf and return the complete text.\nOriginal file:\n" + "\n".join(original)
    replies = ["truncated", json.dumps({"edit": "3-3\n" + original[2]}),
               json.dumps({"edit": "23-23\nLeave item 23 on the new shelf"})]
    run = Run(path, "simple", replies[-remaining:] if remaining else [])
    run.cutoff = cutoff
    pair = run.direct.local_token_limits.model_copy(update={"output_tokens": 640})
    run.direct = run.direct.model_copy(update={"local_token_limits": pair})
    run.config = prepare_config(run.direct)
    original[22] = "Leave item 23 on the new shelf"
    return run, task, "\n".join(original)


def _exit_on_revision_commit(path, cutoff, step, after):
    run, task, _ = _short_revision(path, cutoff, 3)
    advance = ManagedSaver._advance

    def crash(saver, head, immutable, *, correction=False):
        if saver.pending and saver.pending["step"] == step:
            assert len(run.calls) == (2 if step == "decide-0" else 3)
            assert correction == (step == "decide-0")
            if after:
                advance(saver, head, immutable, correction=correction)
            os._exit(78)
        advance(saver, head, immutable, correction=correction)

    async def drive():
        async with run.open(inline_task=task, budget={"max_calls": 3}) as io:
            ManagedSaver._advance = crash
            await invoke(io)

    asyncio.run(drive())


@pytest.mark.parametrize("step", ["decide-0", "decide-1"])
@pytest.mark.parametrize("after", [False, True])
async def test_hard_exit_on_revision_reuses_each_authorized_effect(tmp_path, step, after):
    cutoff = now() + timedelta(seconds=90)
    child = multiprocessing.get_context("spawn").Process(
        target=_exit_on_revision_commit, args=(tmp_path, cutoff, step, after))
    child.start()
    try:
        child.join(20)
        assert child.exitcode == 78
    finally:
        if child.is_alive():
            child.kill()
            child.join()
    remaining = int(step == "decide-0")
    run, task, expected = _short_revision(tmp_path, cutoff, remaining)
    for _ in range(2):
        async with run.open(inline_task=task, budget={"max_calls": 3}) as io:
            assert (await asyncio.wait_for(invoke(io), 8))["answer"] == expected
            assert len(run.calls) == remaining
            consumed = {key.rsplit("/", 1)[-1]: receipt.get("correction", False)
                        for key, _, receipt in io.runtime.records.scan(io.saver.prefix + "consumed/")}
            assert consumed == {"decide-0": True, "decide-1": False}
            attempts = io.dispatcher.router.ledger.snapshot()
            assert len(attempts) == 3 and sum(a.retry for a in attempts) == 1
            assert all(a.finished for a in attempts)
            assert not io.runtime.uncertain()
            assert all(r["state"] == "released" for _, _, r in io.runtime.records.scan("process-residency/"))


def _interrupt_worker_handoff(path, replies, cutoff, limits, phase):
    """Hard stop on either side of a worker handoff, before the next model send."""
    run = _bounded_retry(path, replies)
    run.cutoff = cutoff

    async def drive():
        async with run.open(**limits) as io:
            # A future Top release makes the retry compete for its worker.
            io.dispatcher.releases.watch(asyncio.Event(), [(now() + timedelta(seconds=20), 2)])
            processes = io.runtime.processes
            transition = getattr(processes, phase)

            def leave(*args):
                transition(*args)
                state = io.runtime.records.scan("process-residency/")[0][2]["state"]
                assert state == ("awaiting_retry" if phase == "handover_retry" else "resident")
                assert len(run.calls) == 1
                os._exit(74)

            setattr(processes, phase, leave)
            await invoke(io)

    asyncio.run(drive())


@pytest.mark.parametrize("phase", ["handover_retry", "reattach_retry"])
@pytest.mark.parametrize("failure", [503, "truncated"])
async def test_restart_during_retry_handoff_restores_exactly_one_send(tmp_path, phase, failure):
    run = _bounded_retry(tmp_path, [failure, '{"final":"618"}'])
    limits = dict(budget={"max_calls": 2}, stop_sending_at=now() + timedelta(seconds=30))
    child = multiprocessing.get_context("spawn").Process(
        target=_interrupt_worker_handoff, args=(tmp_path, run.replies, run.cutoff, limits, phase))
    child.start()
    try:
        child.join(15)
        assert child.exitcode == 74
    finally:
        if child.is_alive():
            child.kill()
            child.join()
    run.replies = ['{"final":"618"}']
    for _ in range(2):
        async with run.open(**limits) as io:
            assert (await asyncio.wait_for(invoke(io), 8))["answer"] == "618"
            assert len(run.calls) == 1
            attempts = io.dispatcher.router.ledger.snapshot()
            assert len(attempts) == 2 and sum(a.retry for a in attempts) == 1
            assert all(a.finished for a in attempts)
            assert len(io.runtime.records.scan("scheduler/service/")) == 1
            assert [row["state"] for _, _, row in io.runtime.records.scan("process-residency/")] == ["released"]


def _exit_after_retry(path, replies, cutoff, limits):
    """Stop between the physical result commit and the kernel retry projection."""
    run = _bounded_retry(path, replies)
    run.cutoff = cutoff
    execute = KernelRuntime._execute_once

    async def execute_once(self, request, *args, **kwargs):
        result = await execute(self, request, *args, **kwargs)
        if result.state == "succeeded" and request.extensions.get("runtime/inference-root"):
            assert len(run.calls) == len(run.replies)
            assert self.records.get("effect/" + result.operation_id)[1]["state"] == "succeeded"
            assert not self.records.get("output-retry-outcome/" + self.model_retries.root(request))
            os._exit(73)
        return result

    async def drive():
        async with run.open(**limits) as io:
            await invoke(io)

    KernelRuntime._execute_once = execute_once
    asyncio.run(drive())


def _interrupted_retry(tmp_path, failures):
    run = _bounded_retry(tmp_path, [*failures, '{"final":"618"}'])
    limits = dict(budget={"max_calls": len(run.replies)}, stop_sending_at=now() + timedelta(seconds=30))
    child = multiprocessing.get_context("spawn").Process(
        target=_exit_after_retry, args=(tmp_path, run.replies, run.cutoff, limits))
    child.start()
    try:
        child.join(15)
        assert child.exitcode == 73
    finally:
        if child.is_alive():
            child.kill()
            child.join()
    return run, limits


@pytest.mark.parametrize("failures", [[503], ["truncated"], ["truncated", 503], [503, "truncated"]])
async def test_crash_after_retry_commit_replays_with_no_send_credit(tmp_path, failures):
    run, limits = _interrupted_retry(tmp_path, failures)

    for _ in range(2):
        async with run.open(**limits) as io:
            io.dispatcher.clock = lambda: limits["stop_sending_at"] + timedelta(seconds=1)
            router = io.dispatcher.router
            router.clock = io.dispatcher.clock
            before = router.ledger.snapshot()
            assert len(before) == len(run.replies)
            assert (await invoke(io))["answer"] == "618"
            assert not run.calls and not router.claims and router.ledger.snapshot() == before
            assert len(io.runtime.records.scan(io.saver.prefix + "consumed/")) == 1


async def test_crash_rejects_retry_with_inconsistent_evidence(tmp_path):
    run, limits = _interrupted_retry(tmp_path, [503])
    async with run.open(**limits) as io:
        records = io.runtime.records
        issued, = records.scan("model-retry/")
        key = "effect/" + issued[2]["request"]["operation_id"]
        version, receipt = records.get(key)
        receipt["result"]["scope"]["process_id"] = "another"
        records.compare_and_publish({key: version}, {key: receipt})
        with pytest.raises(ValueError, match="Invalid retry result"):
            await invoke(io)
        assert not io.dispatcher.router.claims and not run.calls
        assert not records.scan(io.saver.prefix + "consumed/")


async def test_private_worker_uses_send_window_but_collects_later_failure_receipt(tmp_path, monkeypatch, mcp_extra):
    from polyinference.chatgpt_search import ALIAS, install
    from polyinference.chatgpt_search.__main__ import dispatch
    from polyinference.chatgpt_search.ledger import SearchLedger
    from polyinference.runtime import mcp_deadline
    from polyinference.runtime.mcp_transport import RESULTS, Session

    directory = tmp_path / "enrollment"
    directory.mkdir(mode=0o700)
    metadata = directory / "enrollment.json"
    metadata.write_text('{"version":1,"mode":"fixture","identity":"synthetic"}')
    metadata.chmod(0o600)
    ledger = SearchLedger(directory)
    runtime = KernelRuntime(prepare_config(http_config(tmp_path)))
    grants = install(runtime, directory)
    stop = now() + timedelta(seconds=20)
    replies = []

    async def start(self):
        pass  # Exercise both sides in process with a deterministic clock.

    async def exchange(self, method, request_id, body, authorize_aux):
        if request_id is None:
            return
        params = json.loads(body).get("params", {})
        if method == "tools/call":
            args = params["arguments"]
            entry = ledger.peer_entry(args["write_key"], args)
            assert MCPDeadline.load(entry).cutoff == stop
            monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: entry["monotonic_cutoff_ns"])
        result = dispatch(directory, method, params)
        if method == "tools/call":
            replies.append(result["structuredContent"])
        return RESULTS[method].model_validate(result, strict=True)

    monkeypatch.setattr(Session, "start", start)
    monkeypatch.setattr(Session, "exchange", exchange)
    try:
        await open_managed(runtime)
        dispatcher = Dispatcher(runtime)
        dispatcher.register("search", agent="reader", sequence=1, cutoff=stop + timedelta(minutes=1),
                            stop_sending_at=stop)
        process(runtime, "find", [ALIAS], invocation="search", program=runtime.chatgpt_search_program)
        tools = runtime.bind_tools("find", "search", classification="public", tool_egress=grants,
                                   deadline=stop + timedelta(minutes=1))

        async def perform():
            return await tools.call(ALIAS, {"query": "synthetic"}, step="find")

        answer = await asyncio.wait_for(dispatcher.start_process("search", "find", perform), 4)
        assert len(replies) == 1 and replies[0]["code"] == "deadline" and replies[0]["post_status"] is None
        assert (answer.state, answer.effects) == ("failed", "none")
        assert not runtime.uncertain() and ledger.available()
    finally:
        await runtime.close()


def checkout_runtime(config):
    runtime = KernelRuntime(config)
    runtime.register_mcp_write(
        "test.echo", program=WRITE_PROGRAM,
        verify_completion=lambda row, data: data["structured"]["checkout"],
        verify_evidence=lambda row, data: VerifiedToolEvidence(
            effects="known", result={"text": ["created"], "structured": {"checkout": "fixture"}},
            remote_ref="fixture",
        ) if data == {"key": row["external_write_key"], "done": True} else None,
    )
    return runtime


@pytest.mark.parametrize("stage", ["discovery", "handoff", "reply", "lost", "pause", "other"])
async def test_cancel_managed_write_at_tool_handoff(tmp_path, monkeypatch, mcp_extra, stage):
    peer = Peer(schema=CHECKOUT_SCHEMA)
    peer.reply = {"content": [], "structuredContent": {"checkout": "fixture"}}
    peer.install(monkeypatch)
    runtime = checkout_runtime(prepare_config(http_config(tmp_path, write=True)))
    try:
        await open_managed(runtime)
        gate = Dispatcher(runtime)
        cutoff = now() + timedelta(seconds=30)
        gate.register("buy", agent="cart", sequence=1, cutoff=cutoff)
        gate.register("other", agent="cart", sequence=2, cutoff=cutoff)
        process(runtime, "purchase", ["test.echo"], invocation="buy", program=WRITE_PROGRAM)
        tools = client(runtime, "purchase", invocation="buy")

        async def intervene(message):
            if stage == "pause":
                gate.update("buy", paused=True)
                assert gate.snapshot("buy")["status"] == "pausing"
            else:
                gate.update("other" if stage == "other" else "buy", cancelled=True)
            if stage == "lost":
                raise httpx.ReadError("Reply lost after the peer committed")

        if stage == "handoff":
            claim = runtime.mcp._claim_tool

            def cancel_after_claim(*args):
                claimed = claim(*args)
                if claimed:
                    gate.update("buy", cancelled=True)
                return claimed

            monkeypatch.setattr(runtime.mcp, "_claim_tool", cancel_after_claim)
        elif stage in {"reply", "lost"}:
            peer.on_call = intervene
        else:
            peer.on_list = intervene

        async def perform():
            result = await tools.call("test.echo", {"message": "create"}, step="submit")
            if result.state == "uncertain":
                runtime.processes.finish("purchase", state="paused")
            return result

        result = await asyncio.wait_for(gate.start_process("buy", "purchase", perform), 5)
        unsent = stage in {"discovery", "handoff"}
        assert peer.methods().count("tools/call") == int(not unsent)
        assert not gate.unavailable and not runtime.mcp.control_holds()
        key = "mcp/call/" + result.operation_id
        pool = runtime.records.get("mcp/pool/endpoint")[1]
        assert not pool["queue"]
        assert pool["holds"] == ({key: "tool"} if stage == "lost" else {})
        assert runtime.uncertain() == ([result.operation_id] if stage == "lost" else [])
        permits = [row["process_id"] for _, _, row in runtime.records.scan("permit/mcp-external/") if row["process_id"]]
        assert permits == (["purchase"] if stage == "lost" else [])
        if unsent:
            assert (result.execution_termination, result.effects) == ("not_started", "none")
            assert not runtime.records.get(key)[1].get("sent_at")
            assert not runtime.records.get("effect/" + result.operation_id)[1]["result"]["usage"]
        elif stage == "lost":
            assert (result.state, result.effects) == ("uncertain", "unknown")
        else:
            assert (result.state, result.effects) == ("succeeded", "known")
    finally:
        await runtime.close()


async def ask(dispatcher, name, *, agent):
    dispatcher.register(name, agent=agent, sequence=2, cutoff=now() + timedelta(seconds=30))
    io = ManagedIO(dispatcher.runtime, "simple", "What is 6 times 7?", {}, invocation_id=name,
                   dispatcher=dispatcher)
    return await io.model("general", "decide", io.task, "decide-0")


async def test_managed_checkout_lost_reply_allows_only_independent_model(tmp_path, monkeypatch, mcp_extra):
    peer = Peer(schema=CHECKOUT_SCHEMA)
    peer.install(monkeypatch)
    effects, sent = [], []
    reached, release = asyncio.Event(), asyncio.Event()

    async def checkout(message):
        effects.append(message["params"]["arguments"]["key"])
        reached.set()
        await release.wait()
        raise httpx.ReadError("Reply lost after the peer committed")

    async def generate(client, messages, *args, **kwargs):
        sent.append(messages)
        return {"text": "42", "model": "fixture", "usage": {"total_tokens": 5}}

    peer.on_call = checkout
    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = prepare_config(http_config(tmp_path, write=True))
    runtime = checkout_runtime(config)
    cutoff = now() + timedelta(seconds=60)
    try:
        await open_managed(runtime)
        dispatcher = Dispatcher(runtime)
        dispatcher.register("buy", agent="checkout", sequence=1, cutoff=cutoff)
        process(runtime, "purchase", ["test.echo"], invocation="buy", program=WRITE_PROGRAM)
        tools = client(runtime, "purchase", invocation="buy")

        async def perform():
            result = await tools.call("test.echo", {"message": "create"}, step="submit")
            if result.state == "uncertain":
                runtime.processes.finish("purchase", state="paused")
            return result

        pending = asyncio.create_task(dispatcher.start_process("buy", "purchase", perform))
        try:
            await asyncio.wait_for(reached.wait(), 4)
            assert await asyncio.wait_for(ask(dispatcher, "math", agent="tutor"), 4) == "42"
            assert not pending.done()
        finally:
            release.set()
            result = await pending
        assert (result.state, result.effects) == ("uncertain", "unknown")
        assert runtime.uncertain() == [result.operation_id]
    finally:
        await runtime.close()

    runtime = checkout_runtime(config)
    try:
        await open_managed(runtime)
        assert runtime.dispatch_blocked()  # No scheduler proof yet.
        dispatcher = Dispatcher(runtime)
        owner = "mcp/call/" + result.operation_id
        assert not runtime.dispatch_blocked()
        assert not dispatcher.recovery.barrier()
        assert not runtime.reconcile_mcp(owner, {"key": "wrong", "done": True})
        assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {owner: "tool"}
        assert any(row["process_id"] == "purchase" for _, _, row in runtime.records.scan("permit/mcp-external/"))
        conflict = dispatcher.recovery.conflicts()
        dispatcher.recovery.bind("same", "buy", "other", cutoff)
        assert conflict("same")
        dispatcher.recovery.bind("different", "other", "unrelated", cutoff)
        assert conflict("different", "endpoint")
        assert not conflict("different")
        assert conflict("unregistered")
        with pytest.raises(ValueError, match="ownership or send deadline"):
            dispatcher.recovery.bind("purchase", "buy", "checkout", cutoff + timedelta(hours=1))
        blocked = asyncio.create_task(ask(dispatcher, "dependent", agent="checkout"))
        try:
            assert await asyncio.wait_for(ask(dispatcher, "algebra", agent="tutor"), 4) == "42"
            assert not blocked.done() and "reconciliation" in dispatcher.jobs["dependent"].reason
            assert len(sent) == 2 and "create" not in str(sent)
            assert runtime.uncertain() == [result.operation_id]
            assert len(effects) == 1
            assert runtime.reconcile_mcp(owner, {"key": effects[0], "done": True})
            dispatcher.wake()
            assert await asyncio.wait_for(blocked, 4) == "42"
        finally:
            blocked.cancel()
            await asyncio.gather(blocked, return_exceptions=True)
        assert not runtime.uncertain()
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
        assert all(not row["process_id"] for _, _, row in runtime.records.scan("permit/mcp-external/"))
        tools = client(runtime, "purchase", invocation="buy")
        answer = await tools.call("test.echo", {"message": "create"}, step="submit")
        assert answer.state == "succeeded" and answer.structured == {"checkout": "fixture"}
        assert answer == await tools.call("test.echo", {"message": "create"}, step="submit")
        assert len(effects) == peer.methods().count("tools/call") == 1
    finally:
        await runtime.close()


@pytest.mark.parametrize("stage", ["discovery", "handoff", "reply"])
async def test_send_window_is_separate_from_mcp_response_deadline(tmp_path, monkeypatch, mcp_extra, stage):
    peer = Peer()
    peer.install(monkeypatch)
    runtime = KernelRuntime(prepare_config(http_config(tmp_path)))
    stop = now() + timedelta(seconds=10)
    closed = False
    remaining = MCPDeadline.remaining

    async def close_window(message):
        nonlocal closed
        closed = True

    def budget(self):
        if self.cutoff == stop and closed:
            return 0
        return remaining(self)

    monkeypatch.setattr(MCPDeadline, "remaining", budget)
    if stage == "discovery":
        peer.on_list = close_window
    if stage == "reply":
        peer.on_call = close_window
    try:
        await open_managed(runtime)
        dispatcher = Dispatcher(runtime)
        dispatcher.register("action", agent="first", sequence=1, cutoff=stop + timedelta(seconds=20),
                            stop_sending_at=stop)
        process(runtime, "p", ["test.echo"], invocation="action")
        tools = client(runtime, "p", invocation="action")
        if stage == "handoff":
            original = runtime.mcp._claim_tool

            def claimed(*args):
                nonlocal closed
                closed = original(*args)
                return closed

            monkeypatch.setattr(runtime.mcp, "_claim_tool", claimed)

        async def perform():
            return await tools.call("test.echo", {"message": "hello"}, step="attempt")

        result = await asyncio.wait_for(dispatcher.start_process("action", "p", perform), 4)
        assert closed and not runtime.uncertain() and not runtime.mcp.control_holds()
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
        if stage == "reply":
            assert peer.methods().count("tools/call") == 1
            assert result.state == "succeeded"
        else:
            assert "tools/call" not in peer.methods()
            assert (result.error_code, result.execution_termination) == ("deadline", "not_started")
            assert not runtime.records.get("mcp/call/" + result.operation_id)[1].get("sent_at")
            assert not runtime.records.get("effect/" + result.operation_id)[1]["result"]["usage"]
    finally:
        await runtime.close()


async def test_distinct_tool_pool_and_principal_pass_a_matched_write_error(tmp_path, monkeypatch, mcp_extra):
    config = http_config(tmp_path, write=True)
    catalog = config.mcp.model_dump()
    for port, name, principal in ((2, "alias", "fixture-principal"), (3, "other", "independent")):
        catalog["servers"][name] = {
            "transport": "http", "url": f"http://127.0.0.1:3140{port}/mcp", "pool": name, "principal": principal,
        }
        catalog["tools"]["read." + name] = {"server": name, "remote": "echo", "version": 1,
            "max_classification": "public", "input_schema": ECHO_SCHEMA, "effect_class": "read"}
    config = prepare_config(config.model_copy(update={"mcp": MCPConfig.model_validate(catalog)}))
    runtime = checkout_runtime(config)
    peer = Peer(schema=CHECKOUT_SCHEMA)
    peer.install(monkeypatch)
    peer.reply = {"isError": True, "content": []}
    try:
        await open_managed(runtime)
        dispatcher = Dispatcher(runtime)
        cutoff = now() + timedelta(seconds=20)
        dispatcher.register("buy", agent="cart", sequence=1, cutoff=cutoff)
        process(runtime, "purchase", ["test.echo"], invocation="buy", program=WRITE_PROGRAM)
        async with dispatcher.admit("buy", "purchase", "fixture", pool="endpoint"):
            tools = client(runtime, "purchase", invocation="buy")
            unknown = await tools.call("test.echo", {"message": "create"}, step="buy")
        assert (unknown.effects, unknown.execution_termination) == ("unknown", "confirmed_stopped")
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
        assert not runtime.dispatch_blocked()
        process(runtime, "follower", ["read.alias"], invocation="alias")
        dispatcher.recovery.bind("follower", "alias", "alias-agent", cutoff)
        assert dispatcher.recovery.conflicts()("follower", "alias")
        blocked = runtime.bind_tools("follower", "alias", classification="public", tool_egress={
            "read.alias": {"server": "alias", "principal": "fixture-principal", "max_classification": "public"}})
        denied = await blocked.call("read.alias", {"message": "read"}, step="test")
        assert (denied.state, denied.error_code) == ("denied", "reconciliation_required")
        assert not any(request.url.port == 31402 for request in peer.requests)
        peer.schema = ECHO_SCHEMA
        peer.reply = {"content": [{"type": "text", "text": "independent read"}]}
        dispatcher.register("other", agent="second", sequence=3, cutoff=cutoff)
        process(runtime, "reader", ["read.other"], invocation="other")
        async with dispatcher.admit("other", "reader", "fixture", pool="other"):
            independent = runtime.bind_tools("reader", "other", classification="public", tool_egress={
                "read.other": {"server": "other", "principal": "independent", "max_classification": "public"}})
            answer = await asyncio.wait_for(independent.call("read.other", {"message": "read"}, step="test"), 4)
        assert answer.state == "succeeded"
        assert runtime.uncertain() == [unknown.operation_id]
        assert peer.methods().count("tools/call") == 2
        assert any(row["process_id"] == "purchase" for _, _, row in runtime.records.scan("permit/mcp-external/"))
    finally:
        await runtime.close()


async def test_expired_queued_send_releases_ticket_on_restart_with_clock_rollback(tmp_path, monkeypatch, mcp_extra):
    from polyinference.runtime import mcp_deadline

    config = prepare_config(http_config(tmp_path))
    peer = Peer()
    peer.install(monkeypatch)
    stop = now() + timedelta(seconds=20)
    runtime = KernelRuntime(config)
    try:
        await open_managed(runtime)
        dispatcher = Dispatcher(runtime)
        dispatcher.register("job", agent="owner", sequence=1, cutoff=stop + timedelta(minutes=2),
                            stop_sending_at=stop)
        process(runtime, "read", ["test.echo"], invocation="job")
        tools = client(runtime, "read", invocation="job")

        async def interrupted(request):
            raise RuntimeError("coordinator stopped after preparation")

        monkeypatch.setattr(runtime.mcp, "dispatch", interrupted)
        async with dispatcher.admit("job", "read", "fixture", pool="endpoint"):
            with pytest.raises(RuntimeError, match="after preparation"):
                await tools.call("test.echo", {"message": "read"}, step="read")
        [key] = runtime.records.get("mcp/pool/endpoint")[1]["queue"]
        queued = runtime.records.get(key)[1]
        assert queued["state"] == "queued"
    finally:
        await runtime.close()

    monkeypatch.setattr(mcp_deadline, "now", lambda: stop - timedelta(hours=1))
    monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: queued["send_window"]["monotonic_cutoff_ns"])
    runtime = KernelRuntime(config)
    try:
        await open_managed(runtime)
        Dispatcher(runtime)
        assert MCPDeadline.load(queued).remaining() > 0
        assert not runtime.records.get("mcp/pool/endpoint")[1]["queue"]
        tools = client(runtime, "read", invocation="job")
        result = await tools.call("test.echo", {"message": "read"}, step="read")
        assert (result.error_code, result.execution_termination) == ("deadline", "not_started")
        assert not runtime.uncertain() and not peer.requests
    finally:
        await runtime.close()


@pytest.mark.parametrize("stage", ["discovery", "unbound"])
async def test_unknown_control_or_unregistered_owner_keeps_global_hold(tmp_path, monkeypatch, mcp_extra, stage):
    runtime = KernelRuntime(prepare_config(http_config(tmp_path)))
    peer = Peer()
    peer.install(monkeypatch)

    async def interrupted(message):
        raise httpx.ReadError("reply lost")

    if stage == "discovery":
        peer.on_list = interrupted
    else:
        peer.on_call = interrupted
    try:
        await open_managed(runtime)
        dispatcher = Dispatcher(runtime)
        process(runtime, "read", ["test.echo"], invocation="read")
        cutoff = now() + timedelta(seconds=60)
        if stage == "discovery":
            dispatcher.recovery.bind("read", "read", "first", cutoff)
        await client(runtime, "read", invocation="read").call("test.echo", {"message": "test"}, step="test")
        assert bool(runtime.mcp.control_holds()) == (stage == "discovery")
        assert bool(runtime.uncertain()) == (stage == "unbound")
        dispatcher.recovery.bind("other", "model", "second", cutoff)
        assert dispatcher.recovery.barrier()
        assert runtime.dispatch_blocked() and dispatcher.recovery.conflicts()("other", None)
    finally:
        await runtime.close()


async def test_timed_write_late_reply_requires_verification_and_no_resubmission(tmp_path, monkeypatch, mcp_extra):
    from polyinference.runtime import mcp_deadline

    clock = now()
    start = clock + timedelta(seconds=10)
    stop = start + timedelta(seconds=5)
    expiry = stop + timedelta(seconds=5)
    monkeypatch.setattr(mcp_deadline, "now", lambda: clock)
    peer = Peer(schema=CHECKOUT_SCHEMA)
    peer.install(monkeypatch)
    effects = []

    async def checkout(message):
        nonlocal clock
        effects.append((clock, message["params"]["arguments"]["key"]))
        clock = expiry

    peer.on_call = checkout
    peer.reply = {"content": [], "structuredContent": {"checkout": "fixture"}}
    runtime = checkout_runtime(prepare_config(http_config(tmp_path, write=True)))
    try:
        await open_managed(runtime)
        dispatcher = Dispatcher(runtime, clock=lambda: clock)
        dispatcher.register("buy", agent="owner", sequence=1, release_at=start, cutoff=expiry,
                            stop_sending_at=stop)
        process(runtime, "order", ["test.echo"], invocation="buy", program=WRITE_PROGRAM)
        tools = runtime.bind_tools("order", "buy", classification="public", deadline=expiry, tool_egress={
            "test.echo": {"server": "fixture", "principal": "fixture-principal", "max_classification": "public"}})

        async def perform():
            async with dispatcher.admit("buy", "order", "fixture", pool="endpoint"):
                return await tools.call("test.echo", {"message": "create"}, step="buy")

        pending = asyncio.create_task(perform())
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert not peer.requests and "order" in dispatcher.waiting and not dispatcher.active
        clock = start
        dispatcher.wake()
        result = await asyncio.wait_for(pending, 4)
        assert (result.state, result.effects) == ("uncertain", "unknown")
        assert len(effects) == 1 and start <= effects[0][0] < stop
        with pytest.raises(TimeoutError):
            await perform()
        owner = "mcp/call/" + result.operation_id
        assert runtime.reconcile_mcp(owner, {"key": effects[0][1], "done": True})
        # A verified receipt can be audited after expiry. The objective stays closed.
        assert (await tools.status("buy")).structured == {"checkout": "fixture"}
        with pytest.raises(TimeoutError):
            await perform()
        assert len(effects) == 1 and peer.methods().count("tools/call") == 1
    finally:
        await runtime.close()
