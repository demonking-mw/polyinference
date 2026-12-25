"""Recover a managed, public Search lookup only from its own verified receipt."""

import asyncio
import json
import sqlite3
import threading
from contextlib import closing
from datetime import timedelta

import pytest
from test_workspace import body, control, wait_for
from test_workspace import settings as settings
from test_workspace_resilience import shift_clock

from polyinference.chatgpt_search.ledger import SearchLedger
from polyinference.chatgpt_search.operator import operate
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.runtime.storage import Records
from polyinference.scheduler.graphs import managed_program_ref
from polyinference.scheduler.parking import _SearchCapacity
from polyinference.ui_workspace import Workspace


@pytest.fixture
def search(settings, tmp_path, monkeypatch, mcp_extra):
    from polyinference.chatgpt_search.__main__ import dispatch
    from polyinference.runtime.mcp_transport import RESULTS, Session

    enrollment = tmp_path / "enrollment"
    enrollment.mkdir(mode=0o700)
    for name, data in {
        "enrollment.json": {"version": 1, "mode": "fixture", "identity": "managed-search-fixture"},
        "fixture.json": {"unresolved": True},
    }.items():
        path = enrollment / name
        path.write_text(json.dumps(data), encoding="utf-8")
        path.chmod(0o600)

    prompts, queries = [], []

    async def start(self):
        pass  # Keep both ends of the exchange in this test process.

    async def exchange(self, method, request_id, body, authorize_aux):
        if request_id is None:
            return
        params = json.loads(body).get("params", {})
        if method == "tools/call":
            queries.append(params["arguments"]["query"])
        return RESULTS[method].model_validate(dispatch(enrollment, method, params), strict=True)

    async def generate(client, messages, *_args, **_kwargs):
        prompts.append(messages)
        if "Plan 1-3" in str(messages):
            reply = '{"questions":["first","second"]}'
        elif "Extract only" in str(messages):
            reply = "first finding"
        elif len(prompts) == 1 and "The lookup limit has been reached." not in str(messages):
            reply = '{"lookup":"first"}'
        else:
            reply = '{"final":"done"}'
        return {"text": reply, "model": client.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(Session, "start", start)
    monkeypatch.setattr(Session, "exchange", exchange)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = settings.model_copy(update={"web_search_provider": "chatgpt", "builtin_web_search": True,
                                         "chatgpt_search_enrollment": str(enrollment)})
    return config, SearchLedger(enrollment), prompts, queries


def stopped(ws, key):
    wait_for(lambda: ws.runs[key]["status"] not in {"running", "claimed", "queued"})
    return ws.runs[key]


def pending(ws, key):
    assert stopped(ws, key)["status"] == "reconciliation"
    records = ws.host.runtime.records
    call, = [row for _, _, row in ws.host.call(records.scan, "mcp/call/") if row["state"] == "uncertain"]
    assert call["invocation"] == key
    return call


def settle(effective, call, ledger, answer="Orchid-392"):
    ledger.terminal(call["external_write_key"], proof={
        "post_status": 200, "after_detail_status": 200, "posted_user_found": True,
        "assistant_tail_text": answer, "conversation_id": "fixture-managed", "stream_event_count": 3,
    })
    assert asyncio.run(operate(effective, "reconcile", call["operation_id"]))["state"] == "settled"
    assert ledger.available()


@pytest.mark.parametrize("cancel", [False, True])
def test_account_writer_contention_does_not_fence_workspace(search, monkeypatch, cancel):
    config, ledger, prompts, queries = search
    result = {**ledger._empty_result(None), "post_status": 200, "after_detail_status": 200,
              "posted_user_found": True, "assistant_tail_text": "Orchid-392",
              "conversation_id": "fixture-managed", "stream_event_count": 3}
    (ledger.directory / "fixture.json").write_text(json.dumps({"result": result}), encoding="utf-8")
    busy = threading.Event()
    original = SearchLedger.claim

    def observed(self, *args):
        try:
            return original(self, *args)
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                busy.set()
            raise

    monkeypatch.setattr(SearchLedger, "claim", observed)
    with closing(Workspace(config)) as ws, closing(sqlite3.connect(ledger.path)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        try:
            key = ws.start(dict(body(ws, "Public task"), public_search=True))["id"]
            assert busy.wait(5)
            assert ws.host.call(lambda: ws.host.error) is None
            assert not queries and not writer.execute("SELECT 1 FROM owner").fetchall()
            call, = ws.host.call(ws.host.runtime.records.scan, "mcp/call/")
            assert call[2]["state"] == "queued" and not call[2].get("sent_at")
            if cancel:
                control(ws, key, "cancel")
                assert stopped(ws, key)["status"] == "cancelled"
                assert not queries and not writer.execute("SELECT 1 FROM receipts").fetchall()
        finally:
            writer.rollback()
        if not cancel:
            assert stopped(ws, key)["answer"] == "done"
            finished, = ws.host.call(ws.host.runtime.records.scan, "mcp/call/")
            assert finished[2]["operation_id"] == call[2]["operation_id"]
            assert queries == ["first"] and "Orchid-392" in str(prompts[1])
        assert ledger.available()
        assert not ws.host.error
        other = ws.start(body(ws, "Independent question"))["id"]
        assert stopped(ws, other)["answer"] == "done"
        assert len(prompts) == (2 if cancel else 3)


def test_busy_search_only_defers_unclaimed_account_access(search, monkeypatch):
    _, ledger, _, _ = search
    capacity = _SearchCapacity(ledger)
    row = {"operation_id": "first", "external_write_key": "test", "execution_termination": "not_started"}
    with closing(sqlite3.connect(ledger.path)) as writer:
        writer.execute("BEGIN EXCLUSIVE")
        assert not capacity.available()
        capacity.settled(row)
        with pytest.raises(sqlite3.OperationalError):
            capacity.settled(dict(row, sent_at=now().isoformat()))
        monkeypatch.setattr(ledger, "claim", lambda *_args: True)
        assert capacity.claim(None, row, {})
        with pytest.raises(sqlite3.OperationalError):
            capacity.settled(row)
        writer.rollback()
        capacity.release(row)
        writer.execute("BEGIN IMMEDIATE")
        capacity.settled(row)

    def storage_error(*_args):
        raise sqlite3.OperationalError("unrelated error")

    monkeypatch.setattr(ledger, "claim", storage_error)
    with pytest.raises(sqlite3.OperationalError, match="unrelated error"):
        capacity.claim(None, row, {})


def test_reopen_queued_search_preserves_the_original_call(search):
    from test_host_recovery import _crash_workspace

    config, ledger, prompts, queries = search
    calls, queued = _crash_workspace(config, "queued")
    key = queued["invocation"]
    with closing(Workspace(config)) as ws:
        interrupted = pending(ws, key)
        for field in ("operation_id", "process_id", "send_window", "ticket", "external_write_key"):
            assert interrupted[field] == queued[field]
        effective = ws.host.config
    assert len(calls) == 1 and queries == ["Amber"] and not prompts
    settle(effective, interrupted, ledger)
    with closing(Workspace(config)) as ws:
        assert stopped(ws, key)["status"] == "completed"
        assert queries == ["Amber"] and len(prompts) == 1 and "Orchid-392" in str(prompts[0])


@pytest.mark.parametrize("field", ["external_write_key", "principal", "resource_account", "profile_digest", "alias"])
def test_reopen_search_refuses_a_different_unsent_ticket(search, monkeypatch, field):
    from test_host_recovery import _crash_workspace

    config, ledger, prompts, queries = search
    calls, queued = _crash_workspace(config, "queued")
    get = Records.get

    def changed(records, key):
        saved = get(records, key)
        if saved and key == "mcp/call/" + queued["operation_id"]:
            saved[1][field] = "changed-" + saved[1][field]
        return saved

    with monkeypatch.context() as fault:
        fault.setattr(Records, "get", changed)
        with closing(Workspace(config)) as ws:
            assert not ws.host.error
            assert stopped(ws, queued["invocation"])["status"] == "reconciliation"
            records = ws.host.runtime.records
            assert ws.host.call(get, records, "mcp/call/" + queued["operation_id"])[1] == queued
    assert len(calls) == 1 and not queries and not prompts and ledger.available()
    with closing(Workspace(config)) as ws:
        assert pending(ws, queued["invocation"])["external_write_key"] == queued["external_write_key"]
        assert queries == ["Amber"]


@pytest.mark.parametrize("cut", ["queued-pause", "queued-cancel", "queued-expire", "queued-stop"])
def test_queued_search_obeys_inherited_controls_and_windows(search, monkeypatch, cut):
    from test_host_recovery import _crash_workspace

    from polyinference.runtime import mcp_deadline

    config, ledger, prompts, queries = search
    calls, queued = _crash_workspace(config, cut)
    key = queued["invocation"]
    if cut in {"queued-expire", "queued-stop"}:
        clock = mcp_deadline.monotonic_ns
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: clock() + 90_000_000_000)
    with closing(Workspace(config)) as ws:
        assert not ws.host.error
        if cut == "queued-pause":
            assert ws.runs[key]["scheduling"]["paused"]
        else:
            assert stopped(ws, key)["status"] == ("cancelled" if cut == "queued-cancel" else "failed")
        other = ws.start(body(ws, "Independent question"))["id"]
        assert stopped(ws, other)["status"] == "completed"
        assert len(calls) == 1 and not queries and ledger.available()
        if cut == "queued-pause":
            control(ws, key, "resume")
            assert pending(ws, key)["external_write_key"] == queued["external_write_key"]
            assert queries == ["Amber"]


@pytest.mark.parametrize("mismatch", [False, True])
async def test_reopen_batch_search_checks_queued_write_before_dispatch(search, monkeypatch, mismatch):
    from test_host_recovery import _crash_workspace, _read_batch

    config, ledger, prompts, queries = search
    calls, queued = _crash_workspace(config, "queued-batch")
    get = Records.get
    name = "mcp/call/" + queued["operation_id"]

    def changed(records, key):
        saved = get(records, key)
        if mismatch and saved and key == name:
            saved[1]["external_write_key"] = "different"
        return saved

    with monkeypatch.context() as fault:
        fault.setattr(Records, "get", changed)
        async with _read_batch(config, "queued-batch") as batch:
            row, = await asyncio.wait_for(batch.wait(until_blocked=True), 6)
            if mismatch:
                assert not queries and ledger.available()
                assert row["blocker"] == "reconciliation"
                assert get(batch.records, name)[1] == queued
            else:
                assert queries == ["Amber"] and not ledger.available()
                assert get(batch.records, name)[1]["external_write_key"] == queued["external_write_key"]
    if mismatch:
        async with _read_batch(config, "queued-batch") as batch:
            await asyncio.wait_for(batch.wait(until_blocked=True), 6)
            assert queries == ["Amber"] and not ledger.available()
            assert get(batch.records, name)[1]["external_write_key"] == queued["external_write_key"]
    assert len(calls) == 1 and not prompts


def test_verified_reply_survives_unresolved_and_incompatible_reopens(search, monkeypatch):
    config, ledger, prompts, queries = search
    with closing(Workspace(config)) as ws:
        key = ws.start(dict(body(ws, "Public task"), public_search=True))["id"]
        call = pending(ws, key)
        effective, cutoff = ws.host.config, ws.runs[key]["cutoff"]
    assert asyncio.run(operate(effective, "reconcile", call["operation_id"]))["state"] == "unresolved"
    with closing(Workspace(config)) as ws:
        assert pending(ws, key) == call and not ledger.available()
    assert len(prompts) == 1 and queries == ["first"]
    settle(effective, call, ledger)
    with monkeypatch.context() as changes:
        changed = managed_program_ref("simple").model_copy(update={"program_version": "other"})
        changes.setattr("polyinference.scheduler.workspace.managed_program_ref", lambda _: changed)
        with closing(Workspace(config)) as ws:
            assert stopped(ws, key)["status"] == "blocked"
            assert len(prompts) == 1 and queries == ["first"]

    for _ in range(2):
        with closing(Workspace(config)) as ws:
            row = stopped(ws, key)
            assert row["status"] == "completed" and row["answer"] == "done" and not row.get("error")
            assert row["cutoff"] == cutoff and row["artifact"]["classification"] == "project"
            assert len(prompts) == 2 and "Orchid-392" in str(prompts[1]) and queries == ["first"]
            records = ws.host.runtime.records
            assert ws.host.call(records.get, "budget/run")[1]["reserved_or_used"] == 10
            assert ws.host.call(records.get, "budget/steps/" + call["process_id"])[1] == {"used": 1}
            assert len(ws.host.call(records.scan, "mcp/call/")) == 1
            wait_for(lambda: ws.runs[key].get("completed_requests") == 5)  # Two models, two setup exchanges, one tool.
            receipt = ws.host.call(records.get, f"general-agents/invocations/{key}/graph/consumed/lookup-0")
            assert receipt[1]["outcome"]["operation_id"] == call["operation_id"]
            assert not ws.inspect_os()["holds"]


def test_research_prior_verified_reply_cannot_substitute_for_failed_lookup(search):
    config, ledger, prompts, queries = search
    with closing(Workspace(config)) as ws:
        request = dict(body(ws, "Public research"), public_search=True, agent="research",
                       models={"local": "local", "cloud": "cloud"})
        key = ws.start(request)["id"]
        first = pending(ws, key)
        effective = ws.host.config
    settle(effective, first, ledger)
    with closing(Workspace(config)) as ws:
        second = pending(ws, key)
        assert queries == ["first", "second"] and "Orchid-392" in str(prompts[1])
    with closing(Workspace(config)) as ws:
        assert pending(ws, key) == second
    settle(effective, second, ledger, answer="")
    with closing(Workspace(config)) as ws:
        assert stopped(ws, key)["status"] == "failed"
        assert queries == ["first", "second"] and len(prompts) == 2 and not ws.inspect_os()["holds"]
        prefix = f"general-agents/invocations/{key}/graph/consumed/"
        assert not ws.host.call(ws.host.runtime.records.get, prefix + "evidence-1")


@pytest.mark.parametrize("fault", ["expired", "closed", "missing", "changed"])
def test_verified_reply_never_restores_missing_or_expired_authority(search, monkeypatch, fault):
    config, ledger, prompts, queries = search
    with closing(Workspace(config)) as ws:
        request = body(ws, "Public task", stop_sending_at=(now() + timedelta(minutes=2)).isoformat(),
                       expires_at=(now() + timedelta(minutes=4)).isoformat())
        key = ws.start(dict(request, public_search=True))["id"]
        call = pending(ws, key)
        effective = ws.host.config
    settle(effective, call, ledger)
    if fault in {"expired", "closed"}:
        shift_clock(monkeypatch, minutes=5 if fault == "expired" else 3)
    else:
        get = Records.get

        def affected(self, name):
            saved = get(self, name)
            if name == "scheduler/scope/" + call["process_id"] and saved:
                window = saved[1].pop("send_window")
                if fault == "changed":
                    saved[1]["send_window"] = dict(window, cutoff=call["cutoff"])
            return saved

        monkeypatch.setattr(Records, "get", affected)
    with closing(Workspace(config)) as ws:
        row = stopped(ws, key)
        assert row["status"] == "failed" and not row["answer"]
        assert len(prompts) == 1 and queries == ["first"] and not ws.inspect_os()["holds"]
        records = ws.host.runtime.records
        assert ws.host.call(records.get, "effect/" + call["operation_id"])[1]["state"] == "succeeded"
        if fault == "expired":
            assert not ws.host.call(records.get, f"general-agents/invocations/{key}/graph/consumed/lookup-0")
