"""Loopback workspace integration using the real OS journal and scripted inference."""

import asyncio
import json
import multiprocessing
import os
import sys
import threading
from contextlib import contextmanager
from time import monotonic, sleep

import httpx
import pytest

from polyinference.agent.system_settings import codex_subscription_endpoint
from polyinference.config import Endpoint, RuntimeConfig
from polyinference.contracts import DataPolicy
from polyinference.primitives import canonical, digest
from polyinference.runtime.codex import CodexAppServer
from polyinference.runtime.inference import HTTPInference
from polyinference.runtime.storage import Records
from polyinference.ui import make_server
from polyinference.ui_workspace import Workspace


def config_for(tmp_path):
    return RuntimeConfig(
        repository=str(tmp_path / "unused"),
        state_directory=str(tmp_path / "workspace"),
        local=Endpoint(model="on-device", inference_location="local", base_url="http://fixture.local/v1"),
        cloud=Endpoint(model="hosted", inference_location="cloud", base_url="http://fixture.cloud/v1"),
        role_bindings={"general": "cloud", "local": "local", "cloud": "cloud"},
        prepare_repository=False,
        checks=[],
        allowed_write_paths=[],
    )


@contextmanager
def server_for(workspace, port=0):
    with make_server(None, port, workspace=workspace) as server:
        driver = threading.Thread(target=server.serve_forever, daemon=True)
        driver.start()
        try:
            origin = f"http://127.0.0.1:{server.server_port}"
            with httpx.Client(base_url=origin, timeout=5, trust_env=False) as client:
                yield client, origin
        finally:
            server.shutdown()
            driver.join()


def payload(digit, agent="simple", models=None, **updates):
    return {"id": digit * 32, "agent": agent, "models": models or {"general": "local"},
            "text": "Summarize the notes", **updates}


@pytest.mark.parametrize(("protocol", "header", "method"), [
    ("chat", "authorization", "after"),
    ("responses", "authorization", "after"),
    ("anthropic", "x-api-key", "after_id"),
    ("gemini", "x-goog-api-key", "pageToken"),
])
def test_provider_model_discovery(tmp_path, monkeypatch, protocol, header, method):
    from polyinference.runtime.model_catalog import discover

    monkeypatch.setenv("PI_LIST_KEY", "fixture-secret")
    cfg = config_for(tmp_path)
    endpoint = cfg.cloud.model_copy(update={"protocol": protocol, "api_key_env": "PI_LIST_KEY"})
    calls = []

    def reply(request):
        assert request.method == "GET" and request.url.path == "/v1/models"
        assert request.headers[header] == ("Bearer " if header == "authorization" else "") + "fixture-secret"
        assert "fixture-secret" not in str(request.url)
        if protocol == "anthropic":
            assert request.headers["anthropic-version"]
        second = bool(calls)
        assert dict(request.url.params) == ({method: "first"} if second else {})
        calls.append(request)
        if protocol == "gemini":
            page = {"models": [{"name": "models/first", "supportedGenerationMethods": ["generateContent"]},
                               {"name": "models/embed", "supportedGenerationMethods": ["embedContent"]}],
                    "nextPageToken": "first"}
            if second:
                page = {"models": [{"name": "models/second", "supportedGenerationMethods": ["generateContent"]}]}
        else:
            page = {"data": [{"id": "first"}], "has_more": True, "last_id": "first"}
            if second:
                page = {"data": [{"id": "first"}, {"id": "second"}]}
                if protocol != "anthropic":
                    page["data"].append({"id": "text-embedding-3-small"})
        return httpx.Response(200, json=page)

    monkeypatch.setattr(httpx.AsyncClient, "_transport_for_url", lambda self, url: httpx.MockTransport(reply))
    result = asyncio.run(discover(endpoint, cfg.tuning))
    assert result.models == ("first", "second") and len(calls) == 2


def test_subscription_catalog_and_turn(tmp_path, monkeypatch):
    script = """
import sys, json, os
assert "OPENAI_API_KEY" not in os.environ
for line in sys.stdin:
    msg = json.loads(line)
    method = msg["method"]
    if method == "initialized":
        continue
    if method == "initialize":
        result = {}
    elif method == "account/read":
        result = {"account": {"type": "chatgpt"}}
    elif method == "model/list":
        if msg["params"].get("cursor") == "next":
            result = {"data": [{"id":"new-model"}]}
        else:
            result = {"data": [{"id":"item", "model":"other"}, {"id":"hidden", "hidden":True}], "nextCursor":"next"}
    else:
        raise ValueError(method)
    print(json.dumps({"id":msg["id"], "result":result}), flush=True)
"""
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    cloud = codex_subscription_endpoint().model_copy(update={"command": [sys.executable, "-c", script]})
    config = config_for(tmp_path).model_copy(update={"cloud": cloud})
    dispatched = []

    async def generate_job(self, messages, snapshot, schema, **options):
        assert options["require_subscription"]
        dispatched.append(self.endpoint.model)
        return {"text": json.dumps({"text": '{"final":"done"}'}), "model": self.endpoint.model,
                "session_id": "fixture-session", "usage": {"total_tokens": 5}}

    def failed(request):
        return httpx.Response(403, json={"error": "secret-failure-text"})

    monkeypatch.setattr(httpx.AsyncClient, "_transport_for_url", lambda self, url: httpx.MockTransport(failed))
    monkeypatch.setattr(CodexAppServer, "generate_job", generate_job)
    workspace = Workspace(config)
    try:
        asyncio.run(workspace.discover_models())
        assert workspace.model_catalog["cloud"].models == ("new-model", "other")
        assert "unavailable" in workspace.model_catalog["local"].notice
        assert "secret-failure-text" not in json.dumps(workspace.index())
        with pytest.raises(ValueError, match="Model unavailable"):
            workspace.start(v2(workspace, "b", models={"general": "cloud:hidden"}))
        accepted = workspace.start(v2(workspace, "a", models={"general": "cloud:new-model"}))
        join(workspace)
        assert dispatched == ["new-model"]
        assert workspace.inspect(accepted["id"])["processes"][0]["model"] == "new-model"
        assert workspace.config.cloud.model == cloud.model
    finally:
        workspace.close()


def test_workspace_launcher_discovers_once_per_start(tmp_path, monkeypatch):
    from polyinference import ui
    from polyinference.runtime.model_catalog import Catalog

    calls = []
    snapshots = []

    async def discover(endpoint, tuning):
        calls.append(endpoint.model)
        return Catalog((endpoint.model + str(len(calls)),))

    @contextmanager
    def server(_, port, *, workspace):
        from types import SimpleNamespace

        snapshots.append(workspace.index()["model_catalog"])
        assert snapshots[-1] == workspace.index()["model_catalog"]
        yield SimpleNamespace(server_port=0, serve_forever=lambda: None)

    monkeypatch.setattr(ui, "load_runtime_config", lambda path: config_for(tmp_path))
    monkeypatch.setattr(ui, "make_server", server)
    monkeypatch.setattr("polyinference.ui_workspace.discover", discover)
    ui.serve_workspace("test")
    ui.serve_workspace("test")
    assert sorted(calls) == ["hosted", "hosted", "on-device", "on-device"]
    assert snapshots[0]["cloud"] != snapshots[1]["cloud"]


def test_catalog_refreshed_at_startup_preserves_accepted_models(tmp_path, monkeypatch):
    from polyinference.runtime.model_catalog import Catalog

    calls = []
    version = "v1"
    entered = threading.Event()
    release = threading.Event()

    async def models(endpoint, tuning):
        calls.append(endpoint.model)
        return Catalog((endpoint.model + ":" + version,))

    async def generate(self, *_args, **_kwargs):
        if self.endpoint.model == "hosted:v1":
            entered.set()
            assert await asyncio.to_thread(release.wait, 8)
        return {"text": json.dumps({"final": self.endpoint.model}), "model": self.endpoint.model}

    monkeypatch.setattr("polyinference.ui_workspace.discover", models)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = config_for(tmp_path)
    cfg = cfg.model_copy(update={"max_workers": 2, "cloud": cfg.cloud.model_copy(update={"max_inflight": 2})})
    workspace = Workspace(cfg)
    try:
        asyncio.run(workspace.discover_models())
        msg = v2(workspace, "a", models={"general": "cloud:hosted:v1"})
        ack = workspace.start(msg)
        assert entered.wait(5)
        workspace.start(v2(workspace, "b", models={"general": "cloud"}))
        wait_for(lambda: workspace.chat("b" * 32)[0]["answer"] == "hosted")
        release.set()
        join(workspace)
        assert workspace.chat(ack["chat_id"])[0]["answer"] == "hosted:v1"
        assert workspace.chat("b" * 32)[0]["answer"] == "hosted"
        assert len(calls) == 2
    finally:
        release.set()
        workspace.close()
    version = "v2"
    workspace = Workspace(cfg)
    try:
        asyncio.run(workspace.discover_models())
        assert len(calls) == 4
        assert workspace.start(msg) == ack
        with pytest.raises(ValueError, match="Model unavailable"):
            workspace.start(v2(workspace, "c", models={"general": "cloud:hosted:v1"}))
        assert workspace.chat(ack["chat_id"])[0]["models"]["general"]["model"] == "hosted:v1"
        assert workspace.model_catalog["cloud"].models == ("hosted:v2",)
    finally:
        workspace.close()


def test_discovered_model_fallback_window_isolated(tmp_path, monkeypatch):
    from polyinference.config import RetryModel
    from polyinference.runtime.model_catalog import Catalog

    calls = []

    def handler(request):
        model = json.loads(request.content)["model"]
        calls.append(model)
        if model == "busy":
            return httpx.Response(503, json={"error": {"code": "model_unavailable", "message": "model unavailable"}})
        message = {"role": "assistant", "content": '{"final":"done"}'}
        return httpx.Response(200, json={"model": model, "choices": [{"message": message, "finish_reason": "stop"}]})

    monkeypatch.setattr(httpx.AsyncClient, "_transport_for_url", lambda self, url: httpx.MockTransport(handler))
    cfg = config_for(tmp_path)
    cloud = cfg.cloud.model_copy(update={"retry_model": RetryModel(model="alternate")})
    workspace = Workspace(cfg.model_copy(update={"cloud": cloud, "model_call_retries": 0}))
    try:
        workspace.model_catalog = {"cloud": Catalog(("busy", "alternate"))}
        for digit, choice in zip("abcd", ["cloud:busy", "cloud", "cloud:busy", "cloud:alternate"]):
            workspace.start(v2(workspace, digit, models={"general": choice}))
            join(workspace)
            assert workspace.chat(digit * 32)[0]["answer"] == "done"
        assert calls == ["busy", "alternate", "hosted", "alternate", "alternate"]
    finally:
        workspace.close()


def join(workspace):
    if workspace.host:
        deadline = monotonic() + 8
        while monotonic() < deadline:
            if all(row["status"] not in {"queued", "claimed", "running"} for row in workspace.index()["runs"]):
                return
            sleep(0.02)
        pytest.fail(f"Workspace did not finish: {workspace.index()['runs']}")
    workspace.worker.join(timeout=8)
    assert not workspace.worker.is_alive()


def wait_for(predicate, timeout=8):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if result := predicate():
            return result
        sleep(0.02)
    pytest.fail("Workspace condition did not become true")


def v2(workspace, digit, **updates):
    return payload(digit, api_version=2, state_root_id=workspace.index()["state_root_id"],
                   action="send", expected_admission_revision=0, **updates)


def test_workspace_close_drains_running_but_defers_queued_turn(tmp_path, monkeypatch):
    entered = threading.Event()
    calls = []

    async def generate(self, *_args, **_kwargs):
        calls.append(self.endpoint.model)
        entered.set()
        await asyncio.sleep(0.3)
        return {"text": '{"final":"done"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = config_for(tmp_path)
    config = config.model_copy(update={"max_workers": 1, "tuning": config.tuning.model_copy(
        update={"native_shutdown_seconds": 0.05})})
    workspace = Workspace(config)
    try:
        workspace.start(v2(workspace, "a"))
        assert entered.wait(5)
        workspace.start(v2(workspace, "b", models={"general": "cloud"}))
    finally:
        workspace.close()
    assert calls == ["on-device"]
    assert workspace.runs["a" * 32]["status"] == "completed"
    assert workspace.runs["b" * 32]["status"] == "queued"
    reopened = Workspace(config)
    try:
        join(reopened)
        assert calls == ["on-device", "hosted"]
        assert reopened.chat("b" * 32)[0]["answer"] == "done"
        assert not reopened.inspect_os()["unresolved"]
    finally:
        reopened.close()


def test_workspace_forced_stop_requires_offline_evidence_and_never_replays(tmp_path, monkeypatch, capsys):
    from polyinference import cli

    entered = threading.Event()
    calls = []

    async def generate(self, *_args, **_kwargs):
        calls.append(self.endpoint.model)
        if len(calls) == 1:
            entered.set()
            await asyncio.sleep(30)
        return {"text": '{"final":"done"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = config_for(tmp_path)
    workspace = Workspace(config)
    try:
        workspace.start(v2(workspace, "a"))
        assert entered.wait(5)
    finally:
        closer = threading.Thread(target=workspace.close)
        closer.start()
        wait_for(lambda: workspace.host.stopping)
        workspace.host.force_stop()
        closer.join(8)
        assert not closer.is_alive()

    def rejected(reason):
        with pytest.raises(SystemExit) as exc:
            cli.main()
        assert exc.value.code == 2 and reason in capsys.readouterr().err

    evidence = tmp_path / "stop.txt"
    evidence.write_text("Fixture generation cancelled and host joined")
    reopened = Workspace(config)
    try:
        wait_for(lambda: reopened.index()["dispatch_blocked"])
        reopened.start(v2(reopened, "b", models={"general": "cloud"}))
        assert reopened.chat("b" * 32)[0]["status"] == "queued"
        effect, = reopened.inspect_os()["unresolved"]
        assert effect["recovery_kind"] == "inference"
        command = ["polyinference", "reconcile", effect["recovery_config"], effect["id"],
                   "--confirm-stopped", "--evidence", str(evidence)]
        monkeypatch.setattr(sys, "argv", command)
        rejected("already open")
    finally:
        reopened.close()
    saved = workspace.host.config_path
    original = saved.read_text()
    saved.write_text(json.dumps({**json.loads(original), "max_workers": config.max_workers + 1}))
    rejected("Configuration changed")
    saved.write_text(original)
    evidence.unlink()
    rejected("Could not read")
    evidence.write_text(" ")
    rejected("bounded evidence")
    evidence.write_text("Fixture generation cancelled and host joined")
    cli.main()
    rejected("not uncertain")
    recovered = Workspace(config)
    try:
        join(recovered)
        assert not recovered.index()["dispatch_blocked"]
        assert not recovered.inspect_os()["unresolved"]
        assert recovered.chat("a" * 32)[0]["status"] == "failed"
        assert recovered.chat("b" * 32)[0]["answer"] == "done"
        assert calls == ["on-device", "hosted"]
    finally:
        recovered.close()


def test_shared_workspace_runs_independent_chats_and_queues_followups(tmp_path, monkeypatch):
    entered = threading.Event()
    release = threading.Event()
    requests = []

    async def generate(self, messages, *_args, **_kwargs):
        prompt = str(messages)
        requests.append(prompt)
        if "queued-marker" in prompt:
            response = "follower-result"
        elif "first-marker" in prompt:
            entered.set()
            assert await asyncio.to_thread(release.wait, 8)
            response = "first-result"
        else:
            response = "second-result"
        return {"text": json.dumps({"final": response}), "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = config_for(tmp_path).model_copy(update={"max_workers": 2})
    workspace = Workspace(config)
    try:
        with server_for(workspace) as (client, origin):
            def send(body):
                return client.post("/api/workspace/send", json=body, headers={"Origin": origin})

            first = v2(workspace, "a", text="first-marker")
            assert send(first).status_code == 202 and entered.wait(5)
            second = {**v2(workspace, "b", text="second-marker"), "models": {"general": "cloud"}}
            assert send(second).status_code == 202
            queued = v2(workspace, "c", text="queued-marker", chat_id=first["id"],
                        target_invocation_id=first["id"], include_previous=True, expected_tail_id=first["id"])
            queued["action"] = "steer"
            assert send(queued).json()["reason"] == "steer_unsupported"
            wait_for(lambda: workspace.chat(second["id"])[0]["answer"] == "second-result")
            assert workspace.chat(first["id"])[0]["status"] == "running"
            assert workspace.inspect_os()["journals"] == 1
            assert all(not row["id"].startswith(f"ga-{second['id']}") for row in workspace.inspect(first["id"])["processes"])
            assert send(queued).json()["invocation_id"] == queued["id"]
            release.set()
            join(workspace)
            assert [row["answer"] for row in workspace.chat(first["id"])] == ["first-result", "follower-result"]
            assert "first-result" in requests[-1]
            wait_for(lambda: workspace.index()["chats"][0]["completed_requests"] == 1)
    finally:
        release.set()
        workspace.close()


def test_workspace_confirmation_pins_root_and_fences_late_post(tmp_path, monkeypatch):
    async def generate(self, *_args, **_kwargs):
        return {"text": '{"final":"done"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = config_for(tmp_path / "a")
    root_a = Workspace(config)
    accepted = v2(root_a, "a", documents={"文.txt": "private attachment"})
    envelope = {key: accepted[key] for key in ("state_root_id", "id")}
    envelope["fingerprint"] = digest(canonical(accepted))
    try:
        ack = root_a.start(accepted)
        join(root_a)
    finally:
        root_a.close()


    root_b = Workspace(config_for(tmp_path / "b"))
    try:
        with server_for(root_b) as (client, origin):
            assert client.post("/api/workspace/confirm", json=envelope, headers={"Origin": origin}).status_code == 409
            assert client.post("/api/workspace/send", json=accepted, headers={"Origin": origin}).status_code == 409
            assert not root_b.index()["runs"]
    finally:
        root_b.close()
    root_a = Workspace(config)
    try:
        assert root_a.confirm(envelope) == ack
        absent = v2(root_a, "b")
        confirm = {key: absent[key] for key in ("state_root_id", "id")}
        assert root_a.confirm({**confirm, "fingerprint": digest(canonical(absent))})["disposition"] == "not_accepted"
        with pytest.raises(ValueError, match="Confirm closed"):
            root_a.start(absent)
        assert len(root_a.index()["runs"]) == 1
    finally:
        root_a.close()


@pytest.mark.parametrize("cut_point", ["accepted", "agent_result"])
def test_workspace_abrupt_restart_preserves_turn_and_result(tmp_path, monkeypatch, cut_point):
    if "fork" not in multiprocessing.get_all_start_methods():
        pytest.skip("Requires the Linux workspace host")
    from polyinference.general_agents.os_v1 import _invoke
    from polyinference.ui_workspace_host import WorkspaceHost

    calls = []

    async def generate(self, *_args, **_kwargs):
        calls.append("model")
        return {"text": '{"final":"Recovered exactly once"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = config_for(tmp_path)

    def crash():
        async def adapter(io):
            await _invoke(io)
            os._exit(17)

        if cut_point == "accepted":
            WorkspaceHost._pump = lambda self: None
        workspace = Workspace(config, adapters={"simple": adapter} if cut_point == "agent_result" else {})
        workspace.start(v2(workspace, "a"))
        if cut_point == "accepted":
            os._exit(17)
        threading.Event().wait(10)
        os._exit(18)

    worker = multiprocessing.get_context("fork").Process(target=crash)
    worker.start()
    worker.join(timeout=12)
    if worker.is_alive():
        worker.kill()
        worker.join()
    assert worker.exitcode == 17

    workspace = Workspace(config)
    try:
        join(workspace)
        turn = workspace.chat("a" * 32)[0]
        assert turn["answer"] == "Recovered exactly once"
        assert calls == (["model"] if cut_point == "accepted" else [])
        assert workspace.inspect_os()["effect_counts"] == {"succeeded": 1}
    finally:
        workspace.close()


def test_identical_observed_chat_revision_accepts_only_one_send(tmp_path, monkeypatch):
    release = threading.Event()
    entered = threading.Event()

    async def generate(self, messages, *_args, **_kwargs):
        if "blocker" in str(messages):
            entered.set()
            assert await asyncio.to_thread(release.wait, 8)
        return {"text": '{"final":"done"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path).model_copy(update={"max_workers": 1}))
    try:
        initial = workspace.start(v2(workspace, "a"))
        join(workspace)
        workspace.start(v2(workspace, "b", text="blocker"))
        assert entered.wait(5)
        latest = {"chat_id": initial["chat_id"]}
        first = {**v2(workspace, "c", **latest), "expected_admission_revision": 1}
        stale = {**first, "id": "d" * 32}
        assert workspace.start(first)["disposition"] == "queued"
        with pytest.raises(ValueError, match="chat changed"):
            workspace.start(stale)
        assert workspace.start({**stale, "expected_admission_revision": 2})["disposition"] == "queued"
        assert workspace.start(first)["id"] == first["id"]
        release.set()
        join(workspace)
        assert [row["id"] for row in workspace.chat(initial["chat_id"])] == [initial["id"], first["id"], stale["id"]]
    finally:
        release.set()
        workspace.close()


def test_settled_tool_error_releases_only_worker(tmp_path, monkeypatch, mcp_extra):
    from test_builtin_web_search import search_peer
    from test_mcp_transport import json_reply

    entered = threading.Event()
    release = threading.Event()
    peer = search_peer()
    peer.install(monkeypatch)

    async def tool_error(message):
        entered.set()
        assert await asyncio.to_thread(release.wait, 8)
        return json_reply({"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32603, "message": "fixture"}})

    async def generate(self, messages, *_args, **_kwargs):
        text = '{"questions":["fixture lookup"]}' if "Research task:" in str(messages) else '{"final":"B finishes"}'
        return {"text": text, "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    peer.on_call = tool_error
    workspace = Workspace(config_for(tmp_path).model_copy(update={"max_workers": 1}))
    try:
        a = {**v2(workspace, "a", public_search=True), "agent": "research", "models": {"local": "local", "cloud": "cloud"}}
        workspace.start(a)
        assert entered.wait(5)
        b = v2(workspace, "b")
        assert workspace.start(b)["disposition"] == "queued"
        release.set()
        join(workspace)
        assert workspace.chat(a["id"])[0]["status"] == "failed"
        assert workspace.chat(b["id"])[0]["answer"] == "B finishes"
        pid = f"ga-{a['id']}.research-tool-evidence-0"

        def residency():
            return workspace.host.runtime.records.get("process-residency/" + pid)[1]["state"]

        assert workspace.host.call(residency) == "hibernated"
        assert len(workspace.inspect_os()["holds"]) == 0
        wait_for(lambda: next(chat for chat in workspace.index()["chats"] if chat["id"] == a["id"])
                 ["completed_requests"] == 4)
    finally:
        release.set()
        workspace.close()


def test_native_steer_reservation_converts_at_capacity(tmp_path, monkeypatch):
    entered = threading.Event()
    release = threading.Event()

    async def generate(self, *_args, **_kwargs):
        return {"text": '{"final":"done"}', "model": self.endpoint.model}

    async def adapter(io):
        from polyinference.general_agents.os_v1 import _invoke

        result = await _invoke(io)
        if io.task == "steer target":
            entered.set()
            assert await asyncio.to_thread(release.wait, 12)
        return result

    adapter.supports_steer = True
    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = config_for(tmp_path).model_copy(update={"max_workers": 1})
    workspace = Workspace(config, adapters={"simple": adapter})
    try:
        target = workspace.start(v2(workspace, "a", text="steer target"))["id"]
        assert entered.wait(5)
        for index in range(1, 64):
            workspace.start({**v2(workspace, "b"), "id": f"{index:032x}"})
        steer = {**v2(workspace, "b", chat_id=target, target_invocation_id=target), "action": "steer"}
        ack = workspace.start(steer)
        assert ack["disposition"] == "steered" and ack["invocation_id"] == target
        with pytest.raises(ValueError, match="queue is full"):
            workspace.start(v2(workspace, "c"))
        release.set()
        wait_for(lambda: len(workspace.chat(target)) == 2)
        assert workspace.start(steer) == ack
        rows = workspace.chat(target)
        assert rows[1]["id"] == steer["id"]
        assert rows[0]["steers"][0]["delivery"] == "queued"
    finally:
        release.set()
        workspace.close()


def test_steer_consumption_and_agent_workspace_input(tmp_path, monkeypatch):
    entered = threading.Event()
    release = threading.Event()
    seen = []

    async def generate(self, *_args, **_kwargs):
        return {"text": '{"final":"done"}', "model": self.endpoint.model}

    async def adapter(io):
        from polyinference.general_agents.os_v1 import _invoke

        seen.append(io.workspace_input)
        result = await _invoke(io)
        entered.set()
        assert await asyncio.to_thread(release.wait, 8)
        for steer in io.shared_host.pending_steers(io.invocation_id):
            receipt = io.shared_host.steer_receipt(io.invocation_id, steer["id"])
            io.runtime.records.compare_and_publish({}, {}, {
                **receipt, f"fixture/checkpoint/{io.invocation_id}/{steer['sequence']}": {"applied": steer["text"]},
            })
        return result

    adapter.supports_steer = True
    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path), adapters={"simple": adapter}, workspace_inputs={
        "simple": ("optional", {"fixture": {"label": "Project", "revision": "pinned-revision"}}),
    })
    try:
        with pytest.raises(ValueError, match="authorized workspace"):
            workspace.start(v2(workspace, "c", workspace_ref="missing"))
        a = workspace.start(v2(workspace, "a", workspace_ref="fixture"))["id"]
        assert entered.wait(5)
        steer = {**v2(workspace, "b", chat_id=a, target_invocation_id=a), "action": "steer"}
        ack = workspace.start(steer)
        assert ack["disposition"] == "steered"
        release.set()
        join(workspace)
        wait_for(lambda: workspace.chat(a)[0]["steers"][0]["delivery"] == "delivered")
        assert len(workspace.chat(a)) == 1
        assert seen == [{"label": "Project", "revision": "pinned-revision"}]
        assert not workspace.host.call(workspace.host.store.pending_steers)
        assert workspace.start(steer) == ack
    finally:
        release.set()
        workspace.close()


def test_offline_search_reconciliation_releases_shared_follower(tmp_path, monkeypatch, capsys, mcp_extra):
    from polyinference import cli
    from polyinference.chatgpt_search.ledger import SearchLedger

    enrollment = tmp_path / "enrollment"
    enrollment.mkdir(mode=0o700)
    truth = {"post_status": 200, "after_detail_status": 200, "posted_user_found": True,
             "assistant_tail_text": "Fixture answer", "conversation_id": "fixture-shared",
             "stream_event_count": 3}
    for name, data in {
        "enrollment.json": {"version": 1, "mode": "fixture", "identity": "shared-search-fixture"},
        "fixture.json": {"result": {**truth, "posted_user_found": False}},
    }.items():
        path = enrollment / name
        path.write_text(json.dumps(data), encoding="utf-8")
        path.chmod(0o600)

    async def generate(self, messages, *_args, **_kwargs):
        reply = '{"lookup":"fixture search"}' if "Available search:" in str(messages) else '{"final":"Follower done"}'
        return {"text": reply, "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = config_for(tmp_path).model_copy(update={"web_search_provider": "chatgpt",
                                                  "chatgpt_search_enrollment": str(enrollment), "max_workers": 1})
    workspace = Workspace(cfg)
    try:
        a = v2(workspace, "a", public_search=True)
        workspace.start(a)
        join(workspace)
        assert workspace.chat(a["id"])[0]["status"] == "reconciliation"
        b = v2(workspace, "b")
        workspace.start(b)
        assert workspace.chat(b["id"])[0]["status"] == "queued"

        def saved_call():
            [(_, _, row)] = workspace.host.runtime.records.scan("mcp/call/")
            return row

        call = workspace.host.call(saved_call)
        cfg_path = workspace.host.config_path
        assert workspace.inspect_os()["unresolved"][0]["recovery_config"] == str(cfg_path)
        monkeypatch.setattr(cli, "load_saved_credentials", lambda: None)
        monkeypatch.setattr(sys, "argv", ["polyinference", "search", "reconcile", str(cfg_path), call["operation_id"]])
        with pytest.raises(SystemExit):
            cli.main()
    finally:
        workspace.close()
    capsys.readouterr()
    cli.main()
    assert json.loads(capsys.readouterr().out)["state"] == "unresolved"
    ledger = SearchLedger(enrollment)
    ledger.terminal(call["external_write_key"], proof=truth)
    cli.main()
    assert json.loads(capsys.readouterr().out)["state"] == "settled"
    restored = Workspace(cfg)
    try:
        join(restored)
        assert ledger.available()
        assert restored.chat(b["id"])[0]["answer"] == "Follower done"
        assert not restored.inspect_os()["holds"]
        assert len(restored.host.call(restored.host.runtime.records.scan, "mcp/call/")) == 1
    finally:
        restored.close()


def test_workspace_http_launch_model_selection_monitors_and_restart(tmp_path, monkeypatch):
    requested = []
    entered = threading.Event()
    release = threading.Event()
    replies = iter(['{"final":"local answer"}', '{"final":"cloud answer"}',
                    '{"tasks":["extract"]}', "local finding", "combined answer"])

    async def generate(self, messages, max_output, response_schema=None, **kwargs):
        requested.append((self.endpoint.model, messages))
        if len(requested) == 1:
            entered.set()
            assert await asyncio.to_thread(release.wait, 5)
        return {"text": next(replies), "model": self.endpoint.model + "-revision", "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = config_for(tmp_path)
    workspace = Workspace(config)
    try:
        with server_for(workspace) as (client, origin):
            headers = {"Origin": origin}
            assert "Agent Monitoring" in client.get("/").text
            assert client.get("/ui-workspace.css").is_success
            assert client.get("/ui-workspace.js").is_success
            index = client.get("/api/workspace").json()
            assert [agent["id"] for agent in index["agents"]] == ["simple", "supervisor", "research", "writer"]
            assert index["scheduler_available"] is False
            system = client.get("/api/workspace/os").json()
            assert system["active"] is None and system["invocations"] == 0
            limits = {"local": config.local.max_inflight, "cloud": config.cloud.max_inflight}
            assert {lane["name"]: lane["limit"] for lane in system["lanes"]} == limits
            send = "/api/workspace/send"
            assert client.post(send, json=payload("a")).status_code == 403
            first = client.post(send, json=payload("a"), headers=headers)
            assert first.status_code == 202
            assert entered.wait(5)
            assert client.post(send, json=payload("a"), headers=headers).json() == first.json()
            assert client.post(send, json=payload("a", text="different"), headers=headers).status_code == 400
            busy = payload("b", chat_id=first.json()["chat_id"])
            assert client.post(send, json=busy, headers=headers).status_code == 409
            view = client.get("/api/workspace/invocation", params=first.json()).json()
            assert view["live"] and view["observed"]
            assert any(row["status"] == "Running" for row in view["processes"])
            assert any(row["held"] == 1 for row in view["lanes"])
            system = client.get("/api/workspace/os").json()
            assert system["active"] == first.json()["id"]
            assert system["process_counts"]["Running"] == 1
            assert next(lane for lane in system["lanes"] if lane["name"] == "local")["held"] == 1
            release.set()
            join(workspace)

            chat_id = first.json()["chat_id"]
            second = payload("b", models={"general": "cloud"}, chat_id=chat_id, include_previous=True)
            assert client.post(send, json=second, headers=headers).status_code == 202
            join(workspace)
            invalid = payload("c", agent="supervisor", models={"local": "cloud", "cloud": "cloud"})
            assert client.post(send, json=invalid, headers=headers).status_code == 400
            mixed = payload("c", agent="supervisor", models={"local": "local", "cloud": "cloud"})
            assert client.post(send, json=mixed, headers=headers).status_code == 202
            join(workspace)
            observed = client.get("/api/workspace/invocation", params={"id": mixed["id"]}).json()
            assert len(observed["processes"]) == 3
            assert all(row["status"] == "Finished" and row["reason"] == "Succeeded" for row in observed["processes"])
            assert {row["model"] for row in observed["processes"]} == {"on-device", "hosted"}
            assert {row["attempts"][0]["model"] for row in observed["processes"]} == {
                "on-device-revision", "hosted-revision",
            }
            assert [model for model, _ in requested] == ["on-device", "hosted", "hosted", "on-device", "hosted"]
            system = client.get("/api/workspace/os").json()
            assert system["active"] is None and system["invocations"] == 3 and system["journals"] == 1
            assert system["process_counts"] == {"Finished": 5}
            assert system["effect_counts"] == {"succeeded": 5}
            assert {lane["name"]: lane["reported_tokens"] for lane in system["lanes"]} == {"local": 10, "cloud": 15}
            assert all(lane["held"] == lane["retained_held"] == 0 and lane["limit"] == limits[lane["name"]]
                       for lane in system["lanes"])
            assert "local answer" in json.dumps(requested[1][1])
            assert not (tmp_path / "unused").exists()
    finally:
        release.set()
        workspace.close()
    restored = Workspace(config)
    try:
        assert [row["answer"] for row in restored.chat(chat_id)] == ["local answer", "cloud answer"]
        assert restored.start(second)["chat_id"] == chat_id
        assert len(requested) == 5
    finally:
        restored.close()


def test_workspace_authority_and_unconfirmed_restart(tmp_path):
    config = config_for(tmp_path).model_copy(update={"data_policy": DataPolicy(
        policy_ref="grant/test", allowed_inference_locations=["local"],
        allowed_destination_classes=["local"], maximum_classification="project",
    )})
    observed = threading.Event()

    async def uncertain(_agent, effective, _task, _documents):
        effective.state_path.mkdir(parents=True)
        records = Records(effective.state_path / "records.sqlite")
        try:
            records.put_once("effect/lost", {"state": "active", "request": {
                "operation_id": "lost", "scope": {"process_id": "p"},
            }})
            records.put_once("reservation/local/lost", {"state": "held", "process_id": "p", "tokens": 48})
            observed.set()
        finally:
            records.db.close()
        raise RuntimeError("Lost delivery")

    workspace = Workspace(config, runner=uncertain)
    try:
        assert workspace.catalog()[0]["fields"][0]["default"] == "local"
        with pytest.raises(ValueError, match="data policy"):
            workspace.start(payload("a", models={"general": "cloud"}))
        accepted = workspace.start(payload("a"))
        assert observed.wait(5)
        join(workspace)
        assert workspace.index()["blocked"] == accepted["id"]
        system = workspace.inspect_os()
        local = next(lane for lane in system["lanes"] if lane["name"] == "local")
        assert local["held"] == local["reserved_tokens"] == 0
        assert local["retained_held"] == 1
        assert system["holds"] == [{"id": "reservation/local/lost", "process_id": "p", "tokens": 48,
                                      "binding": "local", "run_id": accepted["id"], "live": False}]
        assert system["effect_counts"] == {"Unconfirmed": 1}
    finally:
        workspace.close()
    restored = Workspace(config, runner=uncertain)
    try:
        with pytest.raises(ValueError, match="unresolved effect"):
            restored.start(payload("b"))
        assert restored.start(payload("a")) == accepted
        assert not (config.state_path / "invocations" / ("b" * 32)).exists()
    finally:
        restored.close()


def test_workspace_haiku_simulation_preserves_cloud_placement(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fixture-key")
    cloud_replies = iter(['{"questions":["What do the notes say?"]}', "combined answer"])
    submitted = []

    async def handle_request(_transport, request):
        body = json.loads(request.content)
        submitted.append(body["model"])
        if request.url.host == "fixture.cloud":
            assert body["temperature"] == 0
            if len(submitted) == 3:
                assert "local evidence" in body["messages"][-1]["content"]
            return httpx.Response(200, json={"model": "hosted", "choices": [
                {"message": {"content": next(cloud_replies)}, "finish_reason": "stop"},
            ]})

        assert request.method == "POST"
        assert str(request.url) == "https://api.anthropic.com/v1/messages"
        assert request.headers["x-api-key"] == "fixture-key"
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert request.headers["content-type"] == "application/json"
        assert set(body) == {"model", "system", "messages", "max_tokens", "stream"}
        assert body["model"] == "claude-haiku-5-5"
        assert body["system"].startswith("Follow the application prompt.")
        assert [message["role"] for message in body["messages"]] == ["user"]
        assert "What do the notes say?" in body["messages"][-1]["content"]
        assert body["max_tokens"] == 32000
        assert body["stream"] is True
        events = [
            {"type": "message_start", "message": {"id": "msg-fixture", "model": body["model"],
                                                 "content": [], "usage": {"input_tokens": 3}}},
            {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": ""}},
            {"type": "content_block_delta", "index": 0, "delta": {"type": "signature_delta", "signature": "fixture"}},
            {"type": "content_block_stop", "index": 0},
            {"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "local evidence"}},
            {"type": "content_block_stop", "index": 1},
            {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 2}},
            {"type": "message_stop"},
        ]
        stream = "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events)
        return httpx.Response(200, content=stream, headers={"content-type": "text/event-stream"})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", handle_request)
    config = config_for(tmp_path)
    workspace = Workspace(config, sim_haiku=True)
    try:
        local = next(lane for lane in workspace.inspect_os()["lanes"] if lane["name"] == "local")
        assert local["limit"] == 2
        assert local["token_limit"] == 256000
        mixed = payload("a", agent="research", models={"local": "local", "cloud": "cloud"})
        accepted = workspace.start(mixed)
        join(workspace)
        record = workspace.chat(accepted["chat_id"])[0]
        assert record["answer"] == "combined answer"
        assert record["models"]["local"]["simulated_local"]
        assert record["models"]["local"]["location"] == "cloud"
        inspection = workspace.inspect(accepted["id"])
        worker = next(row for row in inspection["processes"] if row["role"] == "local" and row["attempts"])
        assert worker["binding"] == "local"
        assert worker["attempts"][0]["location"] == "cloud"
        assert submitted == ["hosted", "claude-haiku-5-5", "hosted"]
    finally:
        workspace.close()

    restricted = config.model_copy(update={
        "state_directory": str(tmp_path / "restricted"),
        "data_policy": DataPolicy(policy_ref="grant/test", allowed_inference_locations=["local"],
                                  allowed_destination_classes=["local"], maximum_classification="project"),
    })
    workspace = Workspace(restricted, sim_haiku=True)
    try:
        with pytest.raises(ValueError, match="data policy"):
            workspace.start(payload("b"))
        assert not workspace.runs
    finally:
        workspace.close()


@pytest.mark.parametrize(("variant", "native_texts", "raw_texts"), [
    ("simple", ['{"final":"final answer"}'], []),
    ("supervisor", ['{"tasks":["step"]}', "final answer"], ["local result"]),
    ("research", ['{"questions":["fact"]}', "final answer"], ["local result"]),
    ("writer", ['{"criteria":["clear"]}', '{"approved":true,"feedback":""}'], ["final answer"]),
])
def test_workspace_all_agents_use_native_codex_for_cloud(tmp_path, monkeypatch, variant, native_texts, raw_texts):
    cloud = codex_subscription_endpoint().model_copy(update={"command": [sys.executable]})
    config = config_for(tmp_path).model_copy(update={"cloud": cloud})
    native_replies, raw_replies = iter(native_texts), iter(raw_texts)
    dispatched = []

    async def generate_job(self, messages, snapshot, schema, **options):
        assert self.endpoint.model == "gpt-6.1-sol"
        assert schema["properties"]["text"]["type"] == "string"
        assert options["require_subscription"] is True
        assert options["tools"] == [] and options["session_ref"] is None
        assert not list(snapshot.iterdir())
        dispatched.append("agent_job")
        return {"text": json.dumps({"text": next(native_replies)}), "model": self.endpoint.model,
                "session_id": "fixture-session", "usage": {"total_tokens": 5}}

    async def generate(self, *_args, **_kwargs):
        assert self.endpoint.inference_location == "local"
        dispatched.append("model_query")
        return {"text": next(raw_replies), "model": self.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(CodexAppServer, "generate_job", generate_job)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config)
    try:
        bindings = {"general": "cloud"} if variant == "simple" else {"local": "local", "cloud": "cloud"}
        accepted = workspace.start(payload("a", agent=variant, models=bindings, documents={"doc": "fact exists"}))
        join(workspace)
        record = workspace.chat(accepted["chat_id"])[0]
        assert record["status"] == "completed"
        assert record["answer"] == "final answer"
        cloud_model = record["models"]["general" if variant == "simple" else "cloud"]
        assert cloud_model["subscription"] and cloud_model["model"] == "gpt-6.1-sol"
        inspection = workspace.inspect(accepted["id"])
        cloud_steps = [row for row in inspection["processes"] if row["binding"] == "cloud"]
        assert len(cloud_steps) == len(native_texts) == dispatched.count("agent_job")
        assert dispatched.count("model_query") == len(raw_texts)
        assert all(row["attempts"][0]["kind"] == "agent_job" for row in cloud_steps)
        system = workspace.inspect_os()
        assert next(lane for lane in system["lanes"] if lane["name"] == "cloud")["reported_tokens"] == 5
        assert not (tmp_path / "unused").exists()
    finally:
        workspace.close()

@pytest.mark.parametrize("lost_discovery", [False, True])
def test_workspace_public_research_search(tmp_path, monkeypatch, mcp_extra, lost_discovery):
    from test_builtin_web_search import search_peer

    peer = search_peer()
    peer.install(monkeypatch)
    if lost_discovery:
        async def lose(_):
            raise httpx.ReadError("fixture lost discovery")
        peer.on_list = lose

    url = "https://peps.python.org/pep-0618/"
    turns = []

    async def generate(self, messages, *_args, **kwargs):
        turns.append((self.endpoint.model, str(messages)))
        if len(turns) == 1:
            reply = '{"questions":[]}'
        elif len(turns) == 2:
            reply = '{"questions":["zip strict","unequal lengths"]}'
        else:
            assert url in str(messages)
            reply = "Evidence " + url
        return {"text": reply, "model": self.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    message = payload("d", agent="research", models={"local": "local", "cloud": "cloud"}, public_search=True)
    try:
        with server_for(workspace) as (client, origin):
            def send(data):
                return client.post("/api/workspace/send", json=data, headers={"Origin": origin})
            for extra in ({"documents": {}}, {"include_previous": True}, {"agent": "writer"}):
                assert send({**message, **extra}).status_code == 400
            assert send(message).status_code == 202
            join(workspace)
            assert send({**message, "public_search": False}).status_code == 400
            row, = workspace.chat(message["id"])
            if lost_discovery:
                assert row["status"] == "reconciliation"
                assert "tools/call" not in peer.methods()
                assert workspace.index()["blocked"] == message["id"]
                holds = client.get("/api/workspace/os").json()["holds"]
                assert [(hold.get("pool"), hold["process_id"]) for hold in holds] == [
                    ("exa-public", f"ga-{message['id']}.research-tool-evidence-0")
                ]
                assert send({**message, "id": "e" * 32}).json()["disposition"] == "queued"
            else:
                assert row["answer"] == "Evidence " + url
                assert peer.methods().count("tools/call") == 2
                assert [model for model, _ in turns] == ["hosted", "hosted", "on-device", "on-device", "hosted"]
                records = Records(workspace.host.state_path / "records.sqlite")
                try:
                    report = records.get(
                        f"general-agents/invocations/{message['id']}/request/ga-{message['id']}.research-cloud-report"
                    )[1]
                    pairs = [p for p in report["payload"]["context"]["parts"] if p["part_kind"] == "tool_result"]
                    assert len({p["call_id"] for p in pairs}) == 2
                    assert all(p["trust"] == "external_tool" for p in pairs)
                finally:
                    records.db.close()
    finally:
        workspace.close()
