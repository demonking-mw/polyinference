"""Run the direct application in a fresh interpreter, without relying on import caches."""

import asyncio
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing, redirect_stdout
from datetime import timedelta
from pathlib import Path
from time import monotonic, sleep

import pytest


def _config(root):
    from polyinference.config import Endpoint, RuntimeConfig

    return RuntimeConfig(
        repository=str(root / "unused"), state_directory=str(root / "workspace"),
        local=Endpoint(model="near", inference_location="local", max_inflight=1),
        cloud=Endpoint(model="far", inference_location="cloud", max_inflight=1),
        role_bindings={"general": "local", "local": "local", "cloud": "cloud"},
        prepare_repository=False, max_workers=2, model_call_retries=0, builtin_web_search=False,
    )


def _wait_for_answer(ws, key):
    until = monotonic() + 8
    while monotonic() < until:
        row = ws.chat(key)[-1]
        if row["status"] == "completed":
            return row["answer"]
        assert row["status"] in {"running", "claimed", "queued"}, row
        sleep(0.01)
    raise AssertionError(ws.chat(key))


def _direct_workspace(root, patch):
    from polyinference.runtime.inference import HTTPInference
    from polyinference.ui_workspace import Workspace

    calls = []

    async def generate(client, *args, **kwargs):
        calls.append(client.endpoint.model)
        return {"text": '{"final":"original answer"}', "model": client.endpoint.model}

    patch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(_config(root))
    try:
        assert not ws.index()["scheduler_available"]
        first = {"id": "a" * 32, "agent": "simple", "text": "First question", "models": {"general": "local"}}
        ws.start(first)
        assert _wait_for_answer(ws, first["id"]) == "original answer"
        # Simulate shutdown between durable acceptance and promotion to a driver.
        patch.setattr(ws.host, "_pump", lambda: None)
        queued = dict(first, id="b" * 32, text="Follow up", models={"general": "cloud"},
                      action="queue", api_version=2, state_root_id=ws.index()["state_root_id"],
                      chat_id=first["id"], target_invocation_id=first["id"],
                      include_previous=True, expected_tail_id=first["id"])
        ack = ws.start(queued)
        assert ack["disposition"] == "queued"
        assert calls == ["near"]
        return queued, ack, ws.runs[queued["id"]]["cutoff"]
    finally:
        ws.close()


def _resume_workspace(root, patch, accepted):
    from polyinference.runtime.inference import HTTPInference
    from polyinference.ui_workspace import Workspace

    queued, ack, cutoff = accepted
    calls = []

    async def generate(client, messages, *args, **kwargs):
        calls.append(client.endpoint.model)
        assert "original answer" in str(messages) and "Follow up" in str(messages)
        return {"text": '{"final":"followed up"}', "model": client.endpoint.model}

    patch.setattr(HTTPInference, "generate", generate)
    for _ in range(2):
        ws = Workspace(_config(root))
        try:
            assert ws.index()["scheduler_available"] and not ws.host.error
            assert ws.start(queued) == ack
            assert _wait_for_answer(ws, queued["chat_id"]) == "followed up"
            first, second = ws.chat(queued["chat_id"])
            assert first["answer"] == "original answer"
            assert second["id"] == queued["id"] and second["cutoff"] == cutoff
            assert calls == ["far"]
        finally:
            ws.close()


def test_direct_workspace_queue_upgrades_once_with_original_input_and_cutoff(tmp_path, monkeypatch):
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    accepted = _direct_workspace(tmp_path, monkeypatch)
    monkeypatch.delenv("POLYINFERENCE_SCHEDULER")
    _resume_workspace(tmp_path, monkeypatch, accepted)


def test_disabled_workspace_serves_no_scheduler_code(tmp_path, monkeypatch):
    from test_ui_workspace import server_for

    from polyinference.ui_workspace import Workspace

    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    ws = Workspace(_config(tmp_path))
    try:
        with server_for(ws) as (client, _):
            for path in ("/scheduler.js", "/scheduler.css"):
                response = client.get(path)
                assert response.status_code == 200 and not response.content
    finally:
        ws.close()


def test_direct_mode_respects_managed_chat_order_and_independent_calendar_capacity(tmp_path, monkeypatch):
    from test_ui_workspace import server_for, v2

    from polyinference.primitives import now
    from polyinference.runtime.inference import HTTPInference
    from polyinference.ui_workspace import Workspace

    calls = []

    async def generate(client, *args, **kwargs):
        calls.append(client.endpoint.model)
        return {"text": '{"final":"direct answer"}', "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "on")
    config = _config(tmp_path)
    ws = Workspace(config)
    try:
        schedule = {"release_at": (now() + timedelta(days=2)).isoformat()}
        template = v2(ws, "a", scheduling=schedule)
        for index in range(64):
            ack = ws.start(dict(template, id=f"{index:032x}"))
        chat = ack["chat_id"]
    finally:
        ws.close()

    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    ws = Workspace(config)
    try:
        with server_for(ws) as (client, origin):
            follow_up = dict(v2(ws, "b", chat_id=chat), expected_admission_revision=1)
            response = client.post("/api/workspace/send", headers={"Origin": origin}, json=follow_up)
            assert response.status_code == 409 and response.json()["code"] == "managed_chat"
            assert len(ws.chat(chat)) == 1
            # A managed calendar slot must not consume a direct waiting slot.
            direct = ws.start(v2(ws, "c"))
            assert _wait_for_answer(ws, direct["chat_id"]) == "direct answer"
            assert ws.chat(chat)[0]["status"] == "queued"
            assert calls == ["near"]
    finally:
        ws.close()


def _invoke_cli(root, patch):
    from polyinference import cli

    patch.setattr(cli, "load_saved_credentials", lambda: None)
    patch.setattr(sys, "argv", ["polyinference", "run-agents", str(root / "config.json"), str(root / "batch.json")])
    with redirect_stdout(io.StringIO()) as output:
        cli.main()
    return json.loads(output.getvalue())


def _direct_batch(root, patch):
    from polyinference.runtime.inference import HTTPInference
    from polyinference.runtime.kernel import KernelRuntime

    config = _config(root).model_copy(update={"state_directory": str(root / "batch")})
    (root / "config.json").write_text(config.model_dump_json())
    (root / "batch.json").write_text(json.dumps([
        {"id": binding, "design": "simple", "binding": binding, "task": f"question for {model}"}
        for binding, model in (("local", "near"), ("cloud", "far"))
    ]))
    opened, calls = [], []
    local_in_flight, cloud_answered = asyncio.Event(), asyncio.Event()
    original = KernelRuntime.open

    async def count_open(runtime):
        opened.append(runtime.config.state_path)
        await original(runtime)

    async def generate(client, messages, *args, **kwargs):
        model = client.endpoint.model
        calls.append(model)
        assert f"question for {model}" in str(messages)
        if model == "near":
            local_in_flight.set()
            await asyncio.wait_for(cloud_answered.wait(), 5)
        else:
            await asyncio.wait_for(local_in_flight.wait(), 5)
            cloud_answered.set()
        return {"text": json.dumps({"final": model}), "model": model}

    patch.setattr(KernelRuntime, "open", count_open)
    patch.setattr(HTTPInference, "generate", generate)
    result = _invoke_cli(root, patch)
    assert opened == [config.state_path]
    assert [row["answer"] for row in result] == ["near", "far"]
    assert _invoke_cli(root, patch) == result
    assert sorted(calls) == ["far", "near"]
    return result


def test_policy_import_needs_only_python():
    import polyinference

    # No site packages, repository imports, SQLite, or running event loop.
    code = """
import sys
sys.path.insert(0, sys.argv[1])
from polyinference.scheduler.policy import FeedbackPolicy
assert FeedbackPolicy().order(()) == []
assert not {'asyncio', 'sqlite3', 'mcp', 'polyinference.runtime', 'polyinference.agent'} & sys.modules.keys()
"""
    subprocess.run([sys.executable, "-I", "-S", "-c", code, str(Path(polyinference.__file__).parents[1])],
                   check=True, timeout=10)


def _direct_child():
    import importlib.util

    import polyinference

    root = Path.cwd()
    assert Path(polyinference.__file__).parent == root / "polyinference"
    disabled = os.environ.get("POLYINFERENCE_SCHEDULER") == "off"
    assert (importlib.util.find_spec("polyinference.scheduler") is not None) == disabled
    if disabled:
        class BlockScheduler:
            def find_spec(self, fullname, path=None, target=None):
                if fullname.startswith("polyinference.scheduler"):
                    raise AssertionError(fullname)

        sys.meta_path.insert(0, BlockScheduler())
    with pytest.MonkeyPatch.context() as patch:
        result = _direct_batch(root, patch)
    with pytest.MonkeyPatch.context() as patch:
        _direct_workspace(root, patch)
    assert "polyinference.scheduler" not in sys.modules
    print(json.dumps(result))


@pytest.mark.parametrize("mode", ["absent", "off"])
def test_direct_cli_and_workspace_without_scheduler_imports(tmp_path, mode, monkeypatch):
    import polyinference
    from polyinference.runtime.inference import HTTPInference

    omit = ["__pycache__"] + (["scheduler"] if mode == "absent" else [])
    shutil.copytree(Path(polyinference.__file__).parent, tmp_path / "polyinference",
                    ignore=shutil.ignore_patterns(*omit))
    env = {"HOME": str(tmp_path), "PATH": os.environ["PATH"], "PYTHONPATH": str(tmp_path)}
    if mode == "off":
        env["POLYINFERENCE_SCHEDULER"] = "off"
    result = subprocess.run([sys.executable, __file__], cwd=tmp_path, env=env, capture_output=True,
                            text=True, timeout=35)
    assert result.returncode == 0, result.stderr

    # With scheduling restored, the CLI must recognize the saved direct batch.
    def unexpected(*args, **kwargs):
        pytest.fail("A settled batch must replay without dispatch")

    monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    monkeypatch.setattr(HTTPInference, "generate", unexpected)
    assert _invoke_cli(tmp_path, monkeypatch) == json.loads(result.stdout)


async def test_debug_switch_stops_explicit_managed_launch_before_ownership(tmp_path, monkeypatch):
    from polyinference.scheduler.batch import HostProgram, open_managed_batch

    async def run(task, documents, dependencies):
        pytest.fail("A disabled scheduler cannot authorize new starts")

    config = _config(tmp_path)
    rows = [dict(id="hello", design="host", task="world", program="echo")]
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    with pytest.raises(ValueError, match="requires scheduling"):
        async with open_managed_batch(config, rows, programs={"echo": HostProgram("1", run)}):
            pytest.fail("A disabled scheduler must reject a managed launch")
    assert not config.state_path.exists()


@pytest.mark.parametrize("original", ["direct", "managed"])
async def test_wrong_runner_cannot_modify_batch_or_event_history(tmp_path, monkeypatch, original):
    from polyinference.general_agents.os_v1 import BatchInvocation, run_v1_batch
    from polyinference.runtime.inference import HTTPInference
    from polyinference.runtime.storage import Records
    from polyinference.scheduler.batch import HostProgram, open_managed_batch

    async def run(task, documents, dependencies):
        return task

    async def generate(client, *args, **kwargs):
        return {"text": '{"final":"hello"}', "model": client.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = _config(tmp_path)
    config.state_path.mkdir(mode=0o700)
    path = config.state_path / "records.sqlite"

    async def managed():
        rows = [{"id": "a", "design": "host", "program": "echo", "task": "hello"}]
        async with open_managed_batch(config, rows, programs={"echo": HostProgram("v1", run)}) as batch:
            return await batch.wait()

    async def direct():
        return await run_v1_batch(config, [BatchInvocation(id="a", design="simple", task="hello")])

    first, other = (managed, direct) if original == "managed" else (direct, managed)
    assert (await first())[0]["answer"] == "hello"
    with closing(sqlite3.connect(path)) as db:
        before = db.execute("SELECT * FROM records ORDER BY key").fetchall()
        events = db.execute("SELECT * FROM events ORDER BY sequence").fetchall()
        if original == "managed":
            monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
            with pytest.raises(ValueError, match="managed host"):
                Records(path)
        with pytest.raises(ValueError, match="managed host" if original == "managed" else "direct journal"):
            await other()
        assert db.execute("SELECT * FROM records ORDER BY key").fetchall() == before
        assert db.execute("SELECT * FROM events ORDER BY sequence").fetchall() == events


if __name__ == "__main__":
    _direct_child()
