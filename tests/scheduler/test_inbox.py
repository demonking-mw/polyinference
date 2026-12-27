"""Stopped-batch controls must never open another coordinator or write the OS journal."""

import asyncio
import json
import stat
import sys
from datetime import timedelta

import pytest

from polyinference.config import Endpoint, RuntimeConfig
from polyinference.primitives import now
from polyinference.runtime.kernel import KernelRuntime
from polyinference.runtime.storage import Records
from polyinference.scheduler.batch import HostProgram, command, inbox, inspect_batch, open_managed_batch
from polyinference.scheduler.batch.cli import _overview
from polyinference.scheduler.batch.operator import OperatorError


@pytest.fixture
def config(tmp_path):
    return RuntimeConfig(repository=str(tmp_path), state_directory=str(tmp_path / "state"),
                         local=Endpoint(model="fixture"), cloud=Endpoint(model="fixture"),
                         role_bindings={"general": "local"}, prepare_repository=False)


@pytest.fixture
def work():
    calls = []

    async def compute(task, documents, dependencies):
        calls.append(task)
        if task == "failed":
            raise ValueError("private content")
        return "accepted"

    rows = [dict(id=key, design="host", program="copy", task=key) for key in ("first", "second")]
    return rows, {"copy": HostProgram("v1", compute)}, calls


async def paused(config, work):
    rows, programs, calls = work
    async with open_managed_batch(config, rows, programs=programs) as batch:
        for row in rows:
            batch.control(row["id"], "pause")
    assert not calls


async def test_offline_pause_is_visible_before_reopening_a_scheduled_batch(config, work):
    rows, programs, calls = work
    rows = [dict(rows[0], preferences={"release_at": (now() + timedelta(minutes=2)).isoformat()})]
    async with open_managed_batch(config, rows, programs=programs):
        pass
    root = config.state_path
    pause = {"id": "first", "action": "pause", "request_id": "private-note"}
    assert await command(root, pause) == await command(root, pause)
    snapshot = inspect_batch(root)
    line, = _overview(snapshot)["overview"]
    assert "pause requested, awaiting host confirmation" in line
    assert "continues automatically" not in line and "private-note" not in line
    assert "pause requested" in inspect_batch(root, "first")["status_line"]
    assert not snapshot["objectives"][0]["paused"]
    async with open_managed_batch(config, rows, programs=programs) as batch:
        assert batch.rows["first"]["paused"] and not calls
        confirmed, = _overview(batch.status())["overview"]
        assert "Paused" in confirmed and "awaiting host confirmation" not in confirmed


async def test_offline_cli_sequences_requests_rejects_stale_and_applies_before_first_grant(config, work):
    await paused(config, work)
    root = config.state_path
    rows, programs, calls = work
    original = inspect_batch(root)
    child = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "polyinference.cli", "scheduler-control", str(root),
        "resume", "first", "--revision", "2", "--request-id", "cli-1",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await asyncio.wait_for(child.communicate(), 15)
    assert child.returncode == 0, err
    first = json.loads(out)
    assert first["disposition"] == "requested" and first["sequence"] == 1
    assert stat.S_IMODE((root / inbox.FILE).stat().st_mode) == 0o600
    assert await command(root, {"action": "resume", "id": "first", "request_id": "cli-1"}) == first
    with pytest.raises(OperatorError, match="reused"):
        await command(root, {"action": "cancel", "id": "first", "request_id": "cli-1"})
    with pytest.raises(OperatorError, match="revision changed"):
        await command(root, {"action": "cancel", "id": "first", "revision": 1})
    await command(root, {"action": "cancel", "id": "first", "revision": 2, "request_id": "raced"})
    await command(root, {"action": "cancel", "id": "second", "request_id": "cancel"})
    report = inspect_batch(root)
    assert [item["sequence"] for item in report["controls"]["pending"]] == [1, 2, 3]
    first_line, second_line = _overview(report)["overview"]
    assert "resume, cancel" in first_line and "awaiting host confirmation" in first_line
    assert "resume to continue" not in first_line and "cli-1" not in first_line
    assert "cancel requested" in second_line and "awaiting host confirmation" in second_line
    assert all(row["paused"] and row["control_revision"] == 2 for row in report["objectives"])
    assert original["cutoff"] == report["cutoff"]
    with pytest.raises(ValueError, match="managed host"):
        Records(root / "records.sqlite")
    async with open_managed_batch(config, rows, programs=programs) as batch:
        assert not batch.records.scan("process/")
        assert batch.rows["second"]["cancelled"]
        assert not batch.rows["first"]["paused"]
        assert [item["status"] for item in await asyncio.wait_for(batch.wait(), 5)] == ["completed", "cancelled"]
    final = inspect_batch(root)["controls"]
    assert not final["pending"] and calls == ["first"]
    assert all("awaiting host confirmation" not in line for line in _overview(inspect_batch(root))["overview"])
    decisions = {item["request_id"]: item for item in final["recent"]}
    assert decisions["cli-1"]["disposition"] == decisions["cancel"]["disposition"] == "applied"
    assert decisions["raced"]["disposition"] == "rejected" and "revision" in decisions["raced"]["reason"]
    assert await command(root, {"action": "resume", "id": "first", "request_id": "cli-1"}) == decisions["cli-1"]


async def test_restart_after_partial_drain_and_repeated_priority_are_idempotent(config, work, monkeypatch):
    await paused(config, work)
    root = config.state_path
    rows, programs, calls = work
    request = {"action": "set_priority", "id": "first", "priority": "Top", "request_id": "pin"}
    await command(root, request)
    await command(root, {"action": "resume", "id": "second"})
    assert "priority change to top requested" in _overview(inspect_batch(root))["overview"][0]
    publish = Records.compare_and_publish

    def crash(self, expected, writes, immutable=None):
        publish(self, expected, writes, immutable)
        if inbox.CURSOR in writes:
            raise RuntimeError("coordinator died after commit")

    with monkeypatch.context() as fault:
        fault.setattr(Records, "compare_and_publish", crash)
        with pytest.raises(RuntimeError, match="after commit"):
            async with open_managed_batch(config, rows, programs=programs):
                pytest.fail("No driver may run before commands settle")
    assert not calls and len(inspect_batch(root)["controls"]["pending"]) == 1
    first = inspect_batch(root, "first")
    assert first["priority"] == "top" and first["control_revision"] == 3 and first["paused"]
    async with open_managed_batch(config, rows, programs=programs) as batch:
        assert (await command(root, request))["disposition"] == "applied"
        assert batch.rows["first"]["top_order"] == first["top_order"]
        assert batch.rows["first"]["control_revision"] == 3
        live = {"action": "resume", "id": "first", "request_id": "live", "revision": 3}
        result = await command(root, live)
        assert await command(root, live) == result
        with pytest.raises(OperatorError, match="reused"):
            await command(root, {**live, "action": "cancel"})
        assert all(row["status"] == "completed" for row in await asyncio.wait_for(batch.wait(), 5))
    assert sorted(calls) == ["first", "second"]


async def test_busy_owner_and_unsafe_or_direct_state_cannot_receive_offline_controls(config, work, monkeypatch):
    rows, programs, calls = work
    root = config.state_path
    request = {"action": "pause", "id": "first"}

    async def refused(*args, **kwargs):
        raise ConnectionRefusedError

    async with open_managed_batch(config, rows, programs=programs) as batch:
        for row in rows:
            batch.control(row["id"], "pause")
        monkeypatch.setattr(asyncio, "open_unix_connection", refused)
        with pytest.raises(inbox.CoordinatorUnavailable, match="No offline"):
            await command(root, request)
        assert not (root / inbox.FILE).exists()
    with pytest.raises(OperatorError, match="identity"):
        await command(root, {**request, "batch": "foreign"})
    with pytest.raises(OperatorError, match="matching"):
        await command(root, {**request, "id": "foreign"})
    (root / inbox.FILE).chmod(0o644)
    with pytest.raises(OperatorError, match="Unsafe"):
        await command(root, request)
    direct = config.model_copy(update={"state_directory": str(root.parent / "direct")})
    direct.state_path.mkdir(mode=0o700)
    runtime = KernelRuntime(direct)
    try:
        await runtime.open()
    finally:
        await runtime.close()
    with pytest.raises(ValueError, match="No managed batch"):
        await command(direct.state_path, request)
    assert not (direct.state_path / inbox.FILE).exists()
    assert not calls


async def test_closed_objectives_reject_even_after_owner_exits(config, work):
    rows, programs, calls = work
    rows[0]["task"] = "failed"
    async with open_managed_batch(config, rows, programs=programs) as batch:
        assert [row["status"] for row in await batch.wait()] == ["failed", "completed"]
    for key in ("first", "second"):
        with pytest.raises(OperatorError, match="matching"):
            await command(config.state_path, {"action": "pause", "id": key})
    assert "private content" not in str(inspect_batch(config.state_path))
    assert not inspect_batch(config.state_path)["controls"]["pending"]


async def test_pressure_checks_duplicates_first_and_refuses_offline_edits(config, work, monkeypatch):
    await paused(config, work)
    root = config.state_path
    monkeypatch.setattr(inbox, "LIMIT", 2)
    request = {"action": "pause", "id": "first", "request_id": "repeat"}
    receipt = await command(root, request)
    await command(root, {"action": "resume", "id": "second"})
    assert await command(root, request) == receipt
    with pytest.raises(OperatorError, match="full"):
        await command(root, {"action": "cancel", "id": "first"})
    with pytest.raises(ValueError, match="unavailable"):
        await command(root, {"action": "correct", "id": "first", "task": "private", "revision": 1})
    assert "private" not in str(inspect_batch(root))


async def test_simultaneous_offline_cli_retries_share_one_receipt(config, work):
    await paused(config, work)
    root = config.state_path

    async def submit():
        child = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "polyinference.cli", "scheduler-control", str(root),
            "resume", "first", "--request-id", "same-client",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, err = await asyncio.wait_for(child.communicate(), 15)
        assert child.returncode == 0, err
        return json.loads(out)

    first, second = await asyncio.gather(submit(), submit())
    assert first == second
    assert inspect_batch(root)["controls"]["pending"] == [first]
