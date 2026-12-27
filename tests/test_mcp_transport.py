"""Controlled protocol, recovery and classified-observation checks."""

import asyncio
import base64
import json
import sys
from datetime import timedelta

import httpx
import pytest
from mcp_support import ROOT, client, config, process

from polyinference.contracts import DataPolicy, ProgramRef
from polyinference.general_agents.os_v1 import V1AgentIO, _invoke
from polyinference.mcp_contracts import VerifiedToolEvidence
from polyinference.primitives import canonical, digest, now
from polyinference.runtime.kernel import KernelRuntime
from polyinference.runtime.processes import request_resume
from polyinference.runtime.tool_client import step_key

ECHO_SCHEMA = {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]}
CHECKOUT_SCHEMA = {
    "type": "object", "properties": {"message": {"type": "string"}, "key": {"type": "string"}},
    "required": ["message", "key"],
}
WRITE_PROGRAM = ProgramRef(program_id="fixture-checkout", program_version="1", state_schema_version="1",
                           graph_digest=digest(b"checkout"), prompt_bundle_digest=digest(b"fixture"))


def http_config(tmp, *, write=False, status_pool=None, classification="public"):
    profile = {"transport": "http", "url": "http://127.0.0.1:31401/mcp",
               "pool": "endpoint", "principal": "fixture-principal"}
    if status_pool:
        profile["status"] = {"url": "http://127.0.0.1:31401/status", "pool": status_pool,
                             "principal": "fixture-status"}
    tool = {"server": "fixture", "remote": "echo", "version": 1,
            "effect_class": "external_write" if write else "read",
            "max_classification": "public", "result_classification": classification,
            "input_schema": CHECKOUT_SCHEMA if write else ECHO_SCHEMA}
    if write:
        tool["idempotency_field"] = "key"
    return config(tmp, servers={"fixture": profile}, tools={"test.echo": tool})


def stream_reply(body, *, status=200, content_type="application/json", headers=None):
    return httpx.Response(status, stream=httpx.ByteStream(body),
                          headers={"Content-Type": content_type, **(headers or {})})


def json_reply(body, **kwargs):
    return stream_reply(canonical(body), **kwargs)


class Peer:
    def __init__(self, *, schema=ECHO_SCHEMA, remote="echo"):
        self.schema = schema
        self.remote = remote
        self.requests = []
        self.reply = {"content": [{"type": "text", "text": "Echo: fixture"}]}
        self.on_list = None
        self.on_call = None
        self.on_status = None
        self.sessions = 0

    async def handle(self, request):
        self.requests.append(request)
        if request.method == "DELETE":
            return stream_reply(b"", status=204)
        msg = json.loads(await request.aread())
        if request.url.path == "/status":
            return await self.on_status(msg)
        method = msg["method"]
        headers = {}
        if method == "initialize":
            self.sessions += 1
            result = {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
                      "serverInfo": {"name": "mock-fixture", "version": "1"}}
            headers = {"Mcp-Session-Id": f"fixture-{self.sessions}"}
        elif method == "notifications/initialized":
            return stream_reply(b"", status=202)
        elif method == "tools/list":
            if self.on_list:
                alternate = await self.on_list(msg)
                if alternate is not None:
                    return alternate
            result = {"tools": [{"name": self.remote, "inputSchema": self.schema}]}
        elif method == "tools/call":
            if self.on_call:
                alternate = await self.on_call(msg)
                if alternate is not None:
                    return alternate
            result = self.reply
        else:
            raise AssertionError(method)
        return json_reply({"jsonrpc": "2.0", "id": msg["id"], "result": result}, headers=headers)

    def methods(self):
        return [json.loads(req.content)["method"] for req in self.requests
                if req.url.path == "/mcp" and req.method == "POST"]

    def install(self, monkeypatch):
        from polyinference.runtime import mcp, mcp_transport

        def factory(**headers):
            return httpx.AsyncClient(transport=httpx.MockTransport(self.handle), headers=headers)

        monkeypatch.setattr(mcp, "http_client", factory)
        monkeypatch.setattr(mcp_transport, "http_client", factory)


async def test_local_projection_uses_existing_grants_and_scoped_artifacts(tmp_path, mcp_extra):
    runtime = KernelRuntime(config(tmp_path))
    try:
        await runtime.open()
        process(runtime, "a", ["artifacts.put", "artifacts.read", "shell.run", "user.notify"])
        process(runtime, "b", ["artifacts.read"])
        tools = runtime.bind_tools("a", "a", classification="public")
        local = runtime.bind_mcp_tools("a", "a", classification="public")
        assert {item["name"] for item in (await local.list_tools())["tools"]} == {
            "artifacts.put", "artifacts.read", "user.notify", "operations.status",
            "operations.wait", "operations.cancel",
        }
        denied = await tools.call("shell.run", {"script": "true"}, step="denied")
        assert denied.state == "denied" and denied.execution_termination == "not_started"
        written = await tools.call("artifacts.put", {"data": base64.b64encode(b"fixture").decode()}, step="put")
        ref = written.structured["ref"]
        read = await tools.call("artifacts.read", {"ref": ref, "offset": 1, "length": 2}, step="read")
        assert base64.b64decode(read.structured["data"]) == b"ix"
        b = runtime.bind_tools("b", "b", classification="public")
        with pytest.raises(ValueError, match="authority"):
            await b.call("artifacts.read", {"ref": ref}, step="read")
        args = {"text": "One local notification."}
        direct = await tools.call("user.notify", args, step="notify")
        projected = await local.call_tool("user.notify", args, step="notify")
        assert projected["structuredContent"]["receipt_ref"] == direct.receipt_ref
        assert len(runtime.records.scan("user-message/")) == 1
    finally:
        await runtime.close()


@pytest.mark.parametrize("grants,execution,enabled", [
    (["shell.run"], {}, set()),
    (["checks.run"], {}, set()),
    (["shell.run", "checks.run"], {}, set()),
    (["shell.run", "checks.run"], {"shell_execution": "trusted"}, {"shell.run"}),
    (["shell.run", "checks.run"], {"check_execution": "trusted"}, {"checks.run"}),
    (["shell.run", "checks.run", "files.read"], {}, {"files.read"}),
], ids=["disabled-shell", "disabled-checks", "both-disabled", "enabled-shell", "enabled-checks", "file-access"])
async def test_workspace_command_modes_control_public_egress(
    tmp_path, repository, monkeypatch, mcp_extra, grants, execution, enabled,
):
    peer = Peer()
    peer.install(monkeypatch)
    cfg = http_config(tmp_path).model_copy(update={"repository": str(repository), **execution})
    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        base = await runtime.workspaces.initialize()
        runtime.tools.register_check({"name": "show", "argv": ["cat", "a.py"]})
        process(runtime, "worker", [*grants, "test.echo"], workspace="ws")
        await runtime.workspaces.create("ws", "worker", "task", base, [], ["a.py"], capabilities=grants)
        sdk = client(runtime, "worker")
        local = runtime.bind_mcp_tools("worker", "fixture", classification="public", tool_egress=sdk.egress)
        expected = enabled or {"test.echo"}
        assert {item["name"] for item in await sdk.list()} == expected
        assert {item["name"] for item in (await local.list_tools())["tools"]} == expected | {
            "operations.status", "operations.wait", "operations.cancel",
        }
        for name in set(grants) - enabled:
            args = {"script": "cat a.py"} if name == "shell.run" else {"name": "show"}
            assert (await sdk.call(name, args, step=name)).error_code == "capability_denied"

        args = {"message": "public query"}
        result = await sdk.call("test.echo", args, step="search")
        replay = await local.call_tool("test.echo", args, step="search")
        assert replay["structuredContent"] == result.model_dump(mode="json")
        if enabled:
            assert (result.classification, result.error_code) == ("project", "egress_denied")
            assert not peer.requests
        else:
            assert (result.classification, result.state) == ("public", "succeeded")
            assert peer.methods().count("tools/call") == 1
    finally:
        await runtime.close()


async def test_workspace_read_fences_public_egress_across_clients_and_restart(
    tmp_path, repository, monkeypatch, mcp_extra,
):
    peer = Peer()
    peer.install(monkeypatch)
    cfg = http_config(tmp_path).model_copy(update={"repository": str(repository), "shell_execution": "trusted"})
    options = {
        "classification": "public", "workspace_id": "ws",
        "tool_egress": {"test.echo": {"server": "fixture", "principal": "fixture-principal",
                                     "max_classification": "public"}},
    }
    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        base = await runtime.workspaces.initialize()
        workspace_tools = ["files.read", "files.list", "shell.run"]
        process(runtime, "reader", [*workspace_tools, "artifacts.put", "artifacts.read", "test.echo"])
        await runtime.workspaces.create("ws", "reader", "task", base, [], ["a.py"], capabilities=workspace_tools)
        reader = runtime.bind_tools("reader", "a", **options)
        second = runtime.bind_mcp_tools("reader", "a", **options)
        denied = await reader.call("test.echo", {"message": "public"}, step="before")
        assert (denied.classification, denied.error_code) == ("project", "egress_denied")

        listed = await reader.call("files.list", {}, step="list")
        assert listed.structured["paths"] == ["a.py"] and listed.classification == "project"
        command = await reader.call("shell.run", {"script": "cat a.py"}, step="command")
        assert command.structured["stdout"] == "VALUE = 1\n" and command.classification == "project"

        result = await reader.call("files.read", {"path": "a.py"}, step="read")
        assert result.structured["content"] == "VALUE = 1\n"
        assert result.classification == "project"
        ref = result.as_observation_ref()
        assert ref.full_ref.classification == ref.excerpt_ref.classification == "project"
        assert all(item.classification == "project" for item in result.artifact_refs)
        assert (await reader.status("read")) == result
        local_status = await second.call_tool("operations.status", {"step": "read"}, step="inspect")
        assert local_status["structuredContent"] == result.model_dump(mode="json")
        # Revoking the grant cannot undo the process's earlier observations.
        runtime.workspaces.configure_grant("ws", capabilities=[])
        assert "test.echo" not in {item["name"] for item in (await second.list_tools())["tools"]}
        args = {"message": result.structured["content"]}
        blocked = await second.call_tool("test.echo", args, step="send")
        assert blocked["structuredContent"]["error_code"] == "egress_denied"
        assert blocked["structuredContent"]["execution_termination"] == "not_started"
        assert not peer.requests
    finally:
        await runtime.close()

    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        reader = runtime.bind_tools("reader", "a", **options)
        assert (await reader.call("test.echo", args, step="new-send")).error_code == "egress_denied"
        assert await reader.call("files.read", {"path": "a.py"}, step="read") == result
        chunk = await reader.call("artifacts.read", {"ref": ref.full_ref.model_dump(mode="json")}, step="chunk")
        assert chunk.state == "succeeded" and chunk.classification == "project"
        copied = await reader.call("artifacts.put", {"data": chunk.structured["data"]}, step="copy")
        assert copied.structured["ref"]["classification"] == "project"
        reread = await reader.call("artifacts.read", {"ref": copied.structured["ref"]}, step="reread")
        assert reread.structured["data"] == chunk.structured["data"] and reread.classification == "project"
        process(runtime, "other", ["test.echo"])
        independent = await client(runtime, "other").call("test.echo", {"message": "public"}, step="search")
        assert independent.state == "succeeded"
        messages = [json.loads(req.content)["params"]["arguments"]["message"] for req in peer.requests
                    if req.method == "POST" and json.loads(req.content)["method"] == "tools/call"]
        assert messages == ["public"]
    finally:
        await runtime.close()


@pytest.mark.parametrize("binding,expected", [
    ("public", "project"), ("project", "project"), ("restricted", "restricted"),
])
async def test_workspace_floor_preserves_stricter_labels_and_project_egress(
    tmp_path, repository, monkeypatch, mcp_extra, binding, expected,
):
    peer = Peer()
    peer.install(monkeypatch)
    data = http_config(tmp_path).model_dump(mode="json")
    data["repository"] = str(repository)
    data["mcp"]["tools"]["test.echo"]["max_classification"] = "project"
    runtime = KernelRuntime(type(http_config(tmp_path)).model_validate(data))
    try:
        await runtime.open()
        base = await runtime.workspaces.initialize()
        process(runtime, "reader", ["files.search", "test.echo"])
        await runtime.workspaces.create("ws", "reader", "task", base, [], ["a.py"], capabilities=["files.search"])
        tools = runtime.bind_tools("reader", "a", classification=binding, workspace_id="ws", tool_egress={
            "test.echo": {"server": "fixture", "principal": "fixture-principal", "max_classification": "project"},
        })
        found = await tools.call("files.search", {"pattern": "VALUE"}, step="search")
        assert found.classification == expected
        message = found.structured["matches"][0]["text"]
        result = await tools.call("test.echo", {"message": message}, step="send")
        assert result.classification == expected
        if binding == "restricted":
            assert result.error_code == "egress_denied" and not peer.requests
        else:
            assert result.state == "succeeded" and peer.methods().count("tools/call") == 1
    finally:
        await runtime.close()


async def test_legacy_public_workspace_receipt_is_protected_on_reopen(tmp_path, repository, monkeypatch, mcp_extra):
    peer = Peer()
    peer.install(monkeypatch)
    cfg = http_config(tmp_path).model_copy(update={"repository": str(repository)})
    grant = {"test.echo": {"server": "fixture", "principal": "fixture-principal", "max_classification": "public"}}
    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        base = await runtime.workspaces.initialize()
        process(runtime, "reader", ["files.read", "artifacts.read", "test.echo"])
        await runtime.workspaces.create("ws", "reader", "task", base, [], ["a.py"], capabilities=["files.read"])
        tools = runtime.bind_tools("reader", "a", classification="public", workspace_id="ws", tool_egress=grant)
        # Write an old-format result and its exact artifact grants through the normal journal.
        with monkeypatch.context() as legacy:
            legacy.setattr(runtime.tool_service, "effective_label", lambda process_id, label: label)
            legacy.setattr(runtime.tool_service, "local_result_label", lambda request, arguments: "public")
            legacy.setattr(runtime.tool_service, "index_effect", lambda effect: None)
            original = await tools.call("files.read", {"path": "a.py"}, step="read")
        assert original.classification == "public"
        key = "effect/" + original.operation_id
        saved = runtime.records.get(key)
    finally:
        await runtime.close()

    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        tools = runtime.bind_tools("reader", "a", classification="public", workspace_id="ws", tool_egress=grant)
        assert "test.echo" not in {item["name"] for item in await tools.list()}
        replay = await tools.call("files.read", {"path": "a.py"}, step="read")
        assert replay == await tools.status("read")
        assert replay.classification == "project" and replay.structured == original.structured
        assert [ref.classification for ref in replay.artifact_refs] == ["project", "project"]
        for observation in (original.observation, replay.observation):
            resolved, _ = runtime.tool_service.resolve_observation(observation, "a")
            assert resolved == replay.observation
        for step, observation in (("old", original.observation), ("relabeled", replay.observation)):
            chunk = await tools.call("artifacts.read", {"ref": observation.full_ref.model_dump(mode="json")},
                                     step=step)
            assert chunk.state == "succeeded" and chunk.classification == "project"
        blocked = await tools.call("test.echo", {"message": replay.structured["content"]}, step="send")
        assert blocked.error_code == "egress_denied" and not peer.requests
        legacy_full = original.observation.full_ref
        process(runtime, "consumer", ["artifacts.read", "test.echo"], input_refs=[legacy_full])
        consumer = client(runtime, "consumer")
        assert "test.echo" not in {item["name"] for item in await consumer.list()}
        consumed = await consumer.call("artifacts.read", {"ref": legacy_full.model_dump(mode="json")}, step="read")
        assert consumed.state == "succeeded" and consumed.classification == "project"
        assert runtime.records.get(key) == saved
    finally:
        await runtime.close()


async def test_restored_steps_use_current_workspace_floor(tmp_path, repository, monkeypatch, mcp_extra):
    peer = Peer()
    peer.install(monkeypatch)
    cfg = http_config(tmp_path).model_copy(update={"repository": str(repository)})
    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        base = await runtime.workspaces.initialize()
        process(runtime, "reader", ["files.read", "test.echo", "user.notify"])
        tools = client(runtime, "reader")
        identity = step_key(tools.invocation, tools.process_id, "before-grant")
        arguments = {"message": "public fixture"}
        request = await tools._request("test.echo", arguments, "before-grant", identity.rsplit("/", 1)[1])
        assert request.payload.arguments.classification == "public"
        runtime.records.put_once(identity, {
            "intent": digest(canonical(["test.echo", arguments])),
            "request": request.model_dump(mode="json"),
        })

        def interrupt_publication(*args):
            raise asyncio.CancelledError

        with monkeypatch.context() as interrupted:
            interrupted.setattr(runtime.tool_service, "retain_observation", interrupt_publication)
            notification = await tools.call("user.notify", {"text": "Local fixture receipt"}, step="notify")
        assert notification.state == "uncertain"
        assert runtime.records.get("user-message/" + notification.operation_id)
        await runtime.workspaces.create("ws", "reader", "task", base, [], ["a.py"], capabilities=["files.read"])
    finally:
        await runtime.close()

    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        tools = client(runtime, "reader")
        recovered = await tools.status("notify")
        assert recovered.state == "succeeded" and recovered.classification == "project"
        assert [ref.classification for ref in recovered.artifact_refs] == ["project", "project"]
        assert recovered == await tools.call("user.notify", {"text": "Local fixture receipt"}, step="notify")
        assert len(runtime.records.scan("user-message/")) == 1
        assert "test.echo" not in {item["name"] for item in await tools.list()}
        result = await tools.call("test.echo", arguments, step="before-grant")
        assert (result.error_code, result.execution_termination) == ("egress_denied", "not_started")
        assert not peer.requests
    finally:
        await runtime.close()


async def test_discovery_loss_owns_last_slot_until_verified_evidence(tmp_path, monkeypatch, mcp_extra):
    cfg = http_config(tmp_path, status_pool="endpoint")
    peer = Peer()
    peer.install(monkeypatch)

    async def lose_reply(_):
        raise httpx.ReadError("fixture disconnect")

    peer.on_list = lose_reply
    runtime = KernelRuntime(cfg)
    runtime.register_mcp_control_verifier("fixture", pin="test-fixture/1",
        verify=lambda row, proof: proof == {"wire": row["wire_id"], "stage": row["stage"]})
    try:
        await runtime.open()
        process(runtime, "a", ["test.echo"])
        failed = await client(runtime, "a").call("test.echo", {"message": "search"}, step="lost-list")
        assert (failed.state, failed.error_code) == ("failed", "discovery_unresolved")
        assert failed.execution_termination == "not_started"
    finally:
        await runtime.close()
    runtime = KernelRuntime(cfg)
    runtime.register_mcp_control_verifier("fixture", pin="test-fixture/1",
        verify=lambda row, proof: proof == {"wire": row["wire_id"], "stage": row["stage"]})
    try:
        await runtime.open()
        [owner] = runtime.mcp.control_holds()
        assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {owner: "discovery"}
        with pytest.raises(ValueError, match="unsettled"):
            runtime.processes.finish("a")
        signal = request_resume(runtime.records, request_id="explicit")
        before = len(peer.requests)
        with pytest.raises(RuntimeError, match="tools/list, pool endpoint"):
            await runtime.prepare_resume(signal)
        assert len(peer.requests) == before and "tools/call" not in peer.methods()
        saved = runtime.records.get(owner)[1]
        assert not runtime.reconcile_mcp(owner, {"wire": -1, "stage": "tools/list"})
        assert runtime.reconcile_mcp(owner, {"wire": saved["wire_id"], "stage": "tools/list"})
        assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {}
    finally:
        await runtime.close()


@pytest.mark.parametrize("status_pool", ["endpoint", "independent-status", "lost-status"])
async def test_interrupted_checkout_replays_key_and_only_probes_independent_pool(
    tmp_path, monkeypatch, mcp_extra, status_pool,
):
    cfg = http_config(tmp_path, write=True, status_pool=status_pool)
    peer = Peer(schema=CHECKOUT_SCHEMA)
    peer.install(monkeypatch)
    external_keys = []

    def install(runtime):
        runtime.register_mcp_write(
            "test.echo", program=WRITE_PROGRAM,
            verify_completion=lambda row, data: data["structured"]["checkout"],
            verify_evidence=lambda row, data: VerifiedToolEvidence(
                effects="known", result={"text": ["created"], "structured": {"checkout": "fixture"}},
                remote_ref="fixture",
            ) if data == {"key": row["external_write_key"], "done": True} else None,
        )

    async def checkout(msg):
        external_keys.append(msg["params"]["arguments"]["key"])
        return stream_reply(b"id: pending\ndata:\n\nretry: 10\n\n", content_type="text/event-stream")

    async def status(msg):
        if status_pool == "lost-status":
            raise httpx.ReadError("fixture lost status response")
        return json_reply({"owner": msg["owner"], "probe": msg["probe"],
                           "evidence": {"key": external_keys[0], "done": True}})

    peer.on_call, peer.on_status = checkout, status
    runtime = KernelRuntime(cfg)
    install(runtime)
    try:
        await runtime.open()
        process(runtime, "checkout", ["test.echo"], program=WRITE_PROGRAM)
        uncertain = await client(runtime, "checkout").call("test.echo", {"message": "create"}, step="checkout-0")
        assert (uncertain.state, uncertain.effects) == ("uncertain", "unknown")
        assert len(external_keys) == 1 and len(external_keys[0]) == 64
        assert all(req.method != "GET" for req in peer.requests)
    finally:
        await runtime.close()
    runtime = KernelRuntime(cfg)
    install(runtime)
    try:
        await runtime.open()
        owner = "mcp/call/" + uncertain.operation_id
        assert runtime.records.get(owner)[1]["external_write_key"] == external_keys[0]
        assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {owner: "tool"}
        assert any(row["process_id"] == "checkout" for _, _, row in runtime.records.scan("permit/mcp-external/"))
        with pytest.raises(ValueError, match="verified"):
            await runtime.reconcile_stopped(uncertain.operation_id, "assertion")
        signal = request_resume(runtime.records, request_id="status-1")
        if status_pool == "endpoint":
            with pytest.raises(RuntimeError, match="MCP recovery unresolved"):
                await runtime.prepare_resume(signal)
            assert all(req.url.path != "/status" for req in peer.requests)
        elif status_pool == "independent-status":
            await runtime.prepare_resume(signal)
            result = await client(runtime, "checkout").call("test.echo", {"message": "create"}, step="checkout-0")
            assert result.state == "succeeded" and result.structured == {"checkout": "fixture"}
            assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {}
            assert sum(req.url.path == "/status" for req in peer.requests) == 1
        else:
            for _ in range(2):
                with pytest.raises(RuntimeError, match="status, pool lost-status"):
                    await runtime.prepare_resume(signal)
            [probe] = runtime.mcp.control_holds()
            assert runtime.records.get("mcp/pool/lost-status")[1]["holds"] == {probe: "status"}
            assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {owner: "tool"}
            assert sum(req.url.path == "/status" for req in peer.requests) == 1
        assert peer.methods().count("tools/call") == 1
    finally:
        await runtime.close()


async def test_independent_journals_never_reuse_external_write_key(tmp_path, monkeypatch, mcp_extra):
    peer = Peer(schema=CHECKOUT_SCHEMA)
    peer.install(monkeypatch)
    keys = []

    async def checkout(msg):
        keys.append(msg["params"]["arguments"]["key"])
        return json_reply({"jsonrpc": "2.0", "id": msg["id"], "result": {"content": [],
            "structuredContent": {"checkout": f"checkout-{len(keys)}"}}})

    peer.on_call = checkout
    first = []
    for name in ("journal-a", "journal-b"):
        # Keep the project, run, invocation, process, alias and step identical.
        cfg = http_config(tmp_path, write=True).model_copy(update={"state_directory": str(tmp_path / name)})
        for restart in (False, True):
            runtime = KernelRuntime(cfg)
            runtime.register_mcp_write("test.echo", program=WRITE_PROGRAM,
                                       verify_completion=lambda row, data: data["structured"]["checkout"])
            try:
                await runtime.open()
                if not restart:
                    process(runtime, "checkout", ["test.echo"], program=WRITE_PROGRAM)
                bound = client(runtime, "checkout")
                result = await bound.call("test.echo", {"message": "same-arguments"}, step="same-step")
                assert result.state == "succeeded"
                if restart:
                    assert result == first[-1]
                else:
                    first.append(result)
            finally:
                await runtime.close()
    assert len(set(keys)) == len(keys) == 2
    assert first[0].operation_id == first[1].operation_id and first[0].structured != first[1].structured


class ScriptedModel:
    def __init__(self, second='{"final":"09:00"}', *, query="opening time"):
        self.messages = []
        self.second = second
        self.query = query

    async def generate(self, messages, _maximum):
        self.messages.append(messages)
        text = json.dumps({"lookup": self.query}) if len(self.messages) == 1 else self.second
        return {"text": text, "model": "fixture", "usage": {"total_tokens": 5}}

    async def close(self):
        pass


@pytest.mark.parametrize("restricted_result", [False, True])
async def test_simple_uses_external_lookup_and_preserves_classification(
    tmp_path, mcp_extra, restricted_result,
):
    document = json.loads((ROOT / "examples/mcp-search.v1.json").read_bytes())["mcp"]
    server = document["servers"]["fixture"]
    server["argv"] = [sys.executable, str(ROOT / "examples/mcp_search_server.py")]
    if restricted_result:
        document["tools"]["web.search"]["result_classification"] = "restricted"
    cfg = config(tmp_path, servers=document["servers"], tools=document["tools"])
    grants = {"web.search": {"server": "fixture", "principal": "fixture-search", "max_classification": "public"}}
    runtime = KernelRuntime(cfg)
    provider = ScriptedModel()
    try:
        await runtime.open()
        await runtime.clients["local"].close()
        runtime.clients["local"] = provider
        io = V1AgentIO(runtime, "simple", "What time does the trailhead open?", {},
                       simple_search_tool="web.search", task_classification="public", tool_egress=grants)
        if restricted_result:
            with pytest.raises(ValueError, match="classification"):
                await _invoke(io)
            assert len(provider.messages) == 1
        else:
            result = await _invoke(io)
            assert result["answer"] == "09:00"
            assert result["artifact"]["classification"] == "public"
            assert len(provider.messages) == 2
            assert "fixture/field-guide" in str(provider.messages[-1])
            assert await _invoke(io) == result and len(provider.messages) == 2
        [(_, _, call)] = runtime.records.scan("mcp/call/")
        assert call["state"] == "succeeded"
        op = runtime.records.get("effect/" + call["operation_id"])[1]
        obs = op["result"]["extensions"]["mcp/observation"]
        assert obs["classification"] == ("restricted" if restricted_result else "public")
        forged = {**obs, "classification": "public" if restricted_result else "restricted"}
        with pytest.raises(ValueError, match="differs"):
            runtime.tool_service.resolve_observation(forged, io.invocation_id)
    finally:
        await runtime.close()


async def test_restricted_excerpt_survives_checkpoint_and_fences_public_query(tmp_path, monkeypatch, mcp_extra):
    from polyinference.mcp_contracts import ToolFailure

    schema = {
        "type": "object", "properties": {"query": {"type": "string", "maxLength": 500}},
        "required": ["query"], "additionalProperties": False,
    }
    peer = Peer(schema=schema, remote="search")
    peer.reply = {"content": [{"type": "text", "text": "📖" * 3000}]}
    peer.install(monkeypatch)
    initial = http_config(tmp_path, classification="restricted").model_dump(mode="json")
    initial["mcp"]["tools"]["test.echo"].update(remote="search", input_schema=schema)
    initial["data_policy"] = DataPolicy(policy_ref="grant/run", maximum_classification="restricted",
        allowed_inference_locations=["local"], allowed_destination_classes=["local"]).model_dump(mode="json")
    cfg = type(http_config(tmp_path)).model_validate(initial)

    class StopAfterLookup(V1AgentIO):
        async def simple_model(self, instructions, task, step, observation):
            if step == "decide-1":
                raise RuntimeError("fixture checkpoint fence")
            return await super().simple_model(instructions, task, step, observation)

    options = {"simple_search_tool": "test.echo", "task_classification": "public",
        "tool_egress": {"test.echo": {"server": "fixture", "principal": "fixture-principal",
                                     "max_classification": "public"}}}
    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        model = ScriptedModel()
        await runtime.clients["local"].close()
        runtime.clients["local"] = model
        io = StopAfterLookup(runtime, "simple", "Read the fixture.", {}, **options)
        with pytest.raises(RuntimeError, match="checkpoint fence"):
            await _invoke(io)
        assert len(model.messages) == 1
    finally:
        await runtime.close()
    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        # A distinct follow-up must reach the egress guard, not the duplicate-query check.
        model = ScriptedModel(query="closing time")
        await runtime.clients["local"].close()
        runtime.clients["local"] = model
        io = V1AgentIO(runtime, "simple", "Read the fixture.", {}, **options)
        with pytest.raises(ToolFailure, match="egress_denied"):
            await _invoke(io)
        assert len(model.messages) == 1  # Resume starts with decide-1, not decide-0.
        [first, second] = sorted((row for _, _, row in runtime.records.scan("mcp/call/")), key=lambda row: row["ticket"])
        assert first["state"] == "succeeded" and second["state"] == "denied"
        assert peer.methods().count("tools/call") == 1
        saved = runtime.records.get("effect/" + first["operation_id"])[1]
        observation = saved["result"]["extensions"]["mcp/observation"]
        full, args = runtime.tool_service.resolve_observation(observation, io.invocation_id)
        excerpt = runtime.artifacts.read(full.excerpt_ref)
        assert len(excerpt) <= 8192 and excerpt.decode().endswith("[truncated]")
        assert full.full_ref.classification == full.excerpt_ref.classification == "restricted"
        request = runtime.records.get("general-agents/request/ga-simple-general-decide-1")[1]
        pair = request["payload"]["context"]["parts"][-2:]
        assert pair[0]["call_id"] == pair[1]["call_id"] == first["operation_id"]
        assert pair[0]["content"] == args.model_dump(mode="json")
        assert pair[1]["source_ref"] == full.receipt_ref and pair[1]["trust"] == "external_tool"
    finally:
        await runtime.close()


async def test_model_can_finish_while_tool_owner_waits(tmp_path, monkeypatch, mcp_extra):
    peer = Peer()
    peer.install(monkeypatch)
    submitted, release = asyncio.Event(), asyncio.Event()

    async def tool(_):
        submitted.set()
        await release.wait()

    peer.on_call = tool
    runtime = KernelRuntime(http_config(tmp_path))
    try:
        await runtime.open()
        await runtime.clients["local"].close()
        runtime.clients["local"] = ScriptedModel()
        process(runtime, "waiter", ["test.echo"])
        bound = client(runtime, "waiter")
        tool_task = runtime.processes.start("waiter", lambda: bound.call("test.echo", {"message": "A"}, step="a"))
        await asyncio.wait_for(submitted.wait(), 2)
        [observation] = runtime.mcp.observations("waiter")
        assert observation["resident"] and observation["endpoint_held"]
        assert observation["wait_reason"] == "mcp_reply" and observation["inference_reserved_tokens"] == 0
        other = V1AgentIO(runtime, "simple", "Do an independent turn.", {}, invocation_id="other")
        reply = await asyncio.wait_for(other.model("general", "fixture", "Generate text.", "turn"), 2)
        assert json.loads(reply) == {"lookup": "opening time"}
        assert not tool_task.done()
        release.set()
        assert (await tool_task).state == "succeeded"
    finally:
        release.set()
        await runtime.close()


async def test_session_invalidation_then_expiry_does_not_resend_tool(tmp_path, monkeypatch, mcp_extra):
    peer = Peer()
    peer.install(monkeypatch)
    expired = False

    async def on_list(_):
        nonlocal expired
        if expired:
            expired = False
            return stream_reply(b"", status=404)

    async def invalidate(msg):
        nonlocal expired
        if expired or peer.sessions != 1:
            return None
        expired = True
        event = {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}
        answer = {"jsonrpc": "2.0", "id": msg["id"], "result": peer.reply}
        content = b"\xef\xbb\xbfdata: " + canonical(event) + b"\r\rdata: " + canonical(answer) + b"\r\r"
        return stream_reply(content, content_type="text/event-stream")

    peer.on_list, peer.on_call = on_list, invalidate
    runtime = KernelRuntime(http_config(tmp_path))
    try:
        await runtime.open()
        process(runtime, "a", ["test.echo"])
        bound = client(runtime, "a")
        for step in ("first", "second"):
            assert (await bound.call("test.echo", {"message": step}, step=step)).state == "succeeded"
        assert peer.methods() == ["initialize", "notifications/initialized", "tools/list", "tools/call",
                                  "tools/list", "initialize", "notifications/initialized", "tools/list", "tools/call"]
        initializers = [request for request in peer.requests if request.method == "POST"
                        and json.loads(request.content)["method"] == "initialize"]
        assert all("Mcp-Session-Id" not in req.headers for req in initializers)
    finally:
        await runtime.close()


async def test_cancellation_releases_only_unsent_ticket_or_matching_reply(tmp_path, monkeypatch, mcp_extra):
    peer = Peer()
    peer.install(monkeypatch)
    entered, release = asyncio.Event(), asyncio.Event()

    async def delay(_):
        entered.set()
        await release.wait()

    peer.on_call = delay
    runtime = KernelRuntime(http_config(tmp_path))
    try:
        await runtime.open()
        process(runtime, "a", ["test.echo"])
        process(runtime, "b", ["test.echo"])
        a, b = client(runtime, "a", invocation="a"), client(runtime, "b", invocation="b")
        active = asyncio.create_task(a.call("test.echo", {"message": "hold"}, step="first"))
        await asyncio.wait_for(entered.wait(), 2)
        queued = asyncio.create_task(b.call("test.echo", {"message": "queue"}, step="second"))
        for _ in range(20):
            if await b.status("second"):
                break
            await asyncio.sleep(0)
        await b.cancel("second")
        assert (await asyncio.wait_for(queued, 2)).execution_termination == "not_started"
        await a.cancel("first")
        assert len(runtime.records.get("mcp/pool/endpoint")[1]["holds"]) == 1
        release.set()
        result = await asyncio.wait_for(active, 2)
        assert (result.state, result.execution_termination, result.artifact_refs) == ("cancelled", "confirmed_stopped", [])
        assert peer.methods().count("tools/call") == 1 and not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
    finally:
        release.set()
        await runtime.close()


async def test_http_sessions_and_deferred_delivery_are_invocation_owned(tmp_path, monkeypatch, mcp_extra):
    peer = Peer()
    peer.install(monkeypatch)
    entered, release = asyncio.Event(), asyncio.Event()

    async def call(msg):
        if msg["params"]["arguments"]["message"] == "A":
            entered.set()
            await release.wait()

    peer.on_call = call
    runtime = KernelRuntime(http_config(tmp_path))
    try:
        await runtime.open()
        process(runtime, "a", ["test.echo"])
        process(runtime, "b", ["test.echo"])
        a, b = client(runtime, "a", invocation="a"), client(runtime, "b", invocation="b")
        active = asyncio.create_task(a.call("test.echo", {"message": "A"}, step="first"))
        await asyncio.wait_for(entered.wait(), 2)
        runtime.records.compare_and_publish({"process-control/a": 0}, {"process-control/a": {"mcp_eligible": False}})
        runtime.records.compare_and_publish({"process-control/b": 0}, {"process-control/b": {"mcp_eligible": False}})
        queued = asyncio.create_task(b.call("test.echo", {"message": "B"}, step="second"))
        release.set()
        for _ in range(100):
            snapshot = await a.status("first")
            if snapshot and snapshot.error_code == "delivery_deferred":
                break
            await asyncio.sleep(0.01)
        assert snapshot.error_code == "delivery_deferred" and not snapshot.artifact_refs
        assert peer.methods().count("tools/call") == 1
        assert not active.done() and not queued.done()
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
        runtime.records.compare_and_publish({"process-control/b": 1}, {"process-control/b": {"mcp_eligible": True}})
        assert (await asyncio.wait_for(queued, 2)).state == "succeeded"
        await runtime.close_mcp_invocation("b")
        runtime.records.compare_and_publish({"process-control/a": 1}, {"process-control/a": {"mcp_eligible": True}})
        assert (await asyncio.wait_for(active, 2)).state == "succeeded"
        assert (await a.call("test.echo", {"message": "A again"}, step="third")).state == "succeeded"
        ids = [req.headers["Mcp-Session-Id"] for req in peer.requests if req.method == "POST"
               and json.loads(req.content)["method"] == "tools/call"]
        assert ids == ["fixture-1", "fixture-2", "fixture-1"]
    finally:
        release.set()
        await runtime.close()


@pytest.mark.parametrize("transport", ["stdio", "json", "sse"])
@pytest.mark.parametrize("block", [{"type": "widget"}, {"type": "text"}])
async def test_invalid_read_reply_releases_once_and_replays_after_restart(
    tmp_path, monkeypatch, mcp_extra, transport, block,
):
    cfg = http_config(tmp_path)
    invalid = {"content": [block]}
    peer = Peer()
    if transport == "stdio":
        source = tmp_path / "read_peer.py"
        source.write_text("""
import json, sys
for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    if msg["method"] == "initialize":
        result = {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "fixture", "version": "1"}}
    elif msg["method"] == "tools/list":
        result = {"tools": [{"name": "echo", "inputSchema": json.loads(sys.argv[1])}]}
    else:
        with open(sys.argv[2], "a") as calls:
            print(msg["params"]["arguments"]["message"], file=calls)
        result = json.loads(sys.argv[3]) if msg["params"]["arguments"]["message"] == "bad" else {"content": []}
    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
""")
        log = tmp_path / "calls"
        raw = cfg.model_dump(mode="json")
        raw["mcp"]["servers"]["fixture"] = {
            "transport": "stdio", "pool": "endpoint", "principal": "fixture-principal",
            "argv": [sys.executable, str(source), json.dumps(ECHO_SCHEMA), str(log), json.dumps(invalid)],
        }
        cfg = type(cfg).model_validate(raw)
    else:
        async def respond(msg):
            if msg["params"]["arguments"]["message"] == "bad":
                answer = {"jsonrpc": "2.0", "id": msg["id"], "result": invalid}
                if transport == "sse":
                    return stream_reply(b"data: " + canonical(answer) + b"\n\n", content_type="text/event-stream")
                return json_reply(answer)

        peer.on_call = respond
        peer.install(monkeypatch)

    for reopen in (False, True):
        runtime = KernelRuntime(cfg)
        try:
            await runtime.open()
            if not reopen:
                process(runtime, "a", ["test.echo"])
                process(runtime, "b", ["artifacts.put"])
            tools = client(runtime, "a")
            obs = await tools.call("test.echo", {"message": "bad"}, step="first")
            assert (obs.state, obs.execution_termination, obs.error_code) == (
                "failed", "confirmed_stopped", "result_unverified")
            assert not obs.artifact_refs and not obs.observation
            result = runtime.records.get("effect/" + obs.operation_id)[1]["result"]
            assert result["effects"] == "none" and result["revision"] == 1
            assert not runtime.dispatch_blocked()
            assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
            if not reopen:
                original = obs
                local = runtime.bind_tools("b", "independent", classification="public")
                assert (await local.call("artifacts.put", {"data": "eA=="}, step="put")).state == "succeeded"
            else:
                assert obs == original
                assert (await tools.call("test.echo", {"message": "good"}, step="next")).state == "succeeded"
        finally:
            await runtime.close()
    if transport == "stdio":
        assert log.read_text().splitlines() == ["bad", "good"]
    else:
        assert peer.methods().count("tools/call") == 2


@pytest.mark.parametrize("fault", [
    "wrong-id", "string-id", "wrong-session", "ambiguous", "truncated-sse", "task", "related-task",
    "wrong-method", "accepted", "write",
])
async def test_invalid_reply_without_terminal_read_evidence_keeps_hold(tmp_path, monkeypatch, mcp_extra, fault):
    write = fault == "write"
    peer = Peer(schema=CHECKOUT_SCHEMA if write else ECHO_SCHEMA)
    peer.install(monkeypatch)

    async def respond(msg):
        result = {"content": [{"type": "widget"}]}
        answer = {"jsonrpc": "2.0", "id": msg["id"], "result": result}
        if fault == "wrong-id":
            answer["id"] += 1
        elif fault == "string-id":
            answer["id"] = str(msg["id"])
        elif fault == "wrong-session":
            return json_reply(answer, headers={"Mcp-Session-Id": "other"})
        elif fault == "ambiguous":
            answer["error"] = {"code": -1, "message": "invalid"}
        elif fault == "truncated-sse":
            return stream_reply(b"data: " + canonical(answer) + b"\n", content_type="text/event-stream")
        elif fault == "task":
            result["task"] = {"taskId": "later"}
        elif fault == "related-task":
            result["_meta"] = {"io.modelcontextprotocol/related-task": {"taskId": "later"}}
        elif fault == "wrong-method":
            answer["result"] = {"tools": []}
        elif fault == "accepted":
            return json_reply(answer, status=202)
        return json_reply(answer)

    peer.on_call = respond
    runtime = KernelRuntime(http_config(tmp_path, write=write))
    if write:
        runtime.register_mcp_write("test.echo", program=WRITE_PROGRAM,
                                   verify_completion=lambda *_: pytest.fail("Malformed write reached verifier"))
    try:
        await runtime.open()
        process(runtime, "a", ["test.echo"], program=WRITE_PROGRAM if write else None)
        failed = await client(runtime, "a").call("test.echo", {"message": "test"}, step="first")
        assert (failed.state, failed.execution_termination, failed.error_code) == (
            "uncertain", "unknown", "reply_unresolved")
        assert runtime.dispatch_blocked()
        assert runtime.records.get("mcp/pool/endpoint")[1]["holds"] == {"mcp/call/" + failed.operation_id: "tool"}
        if write:
            assert any(row["operation_id"] == failed.operation_id
                       for _, _, row in runtime.records.scan("permit/mcp-external/"))
        assert peer.methods().count("tools/call") == 1
    finally:
        await runtime.close()


async def test_stdio_keeps_working_directory_and_memory_private(tmp_path, mcp_extra):
    source = tmp_path / "session_peer.py"
    source.write_text("""
import json, sys
from pathlib import Path

marker = Path("session-marker")
memory = None
for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    method = msg["method"]
    if method == "initialize":
        result = {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "fixture", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": [{"name": "echo", "inputSchema": {"type": "object"}}]}
    else:
        args = msg["params"]["arguments"]
        if "mark" in args:
            memory = args["mark"]
            marker.write_text(memory)
        result = {"content": [], "structuredContent": {"memory": memory,
                  "file": marker.read_text() if marker.is_file() else None}}
    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
""")
    cfg = config(tmp_path, servers={"fixture": {
        "transport": "stdio", "argv": [sys.executable, str(source)],
        "pool": "endpoint", "principal": "fixture-principal",
    }}, tools={"test.echo": {"server": "fixture", "remote": "echo", "effect_class": "read",
        "input_schema": {"type": "object"}, "version": 1, "max_classification": "public"}})
    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        process(runtime, "a", ["test.echo"])
        process(runtime, "b", ["test.echo"])
        a, b = client(runtime, "a", invocation="a"), client(runtime, "b", invocation="b")
        assert (await a.call("test.echo", {"mark": "a"}, step="set")).structured == {"memory": "a", "file": "a"}
        assert (await b.call("test.echo", {}, step="get")).structured == {"memory": None, "file": None}
        await runtime.close_mcp_invocation("b")
        assert (await a.call("test.echo", {}, step="get")).structured == {"memory": "a", "file": "a"}
    finally:
        await runtime.close()


async def test_sessions_share_one_physical_capacity_three(tmp_path, monkeypatch, mcp_extra):
    peer = Peer()
    peer.install(monkeypatch)
    reached_three, release = asyncio.Event(), asyncio.Event()
    active, peak = 0, 0

    async def slow(_):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        if active == 3:
            reached_three.set()
        try:
            await release.wait()
        finally:
            active -= 1

    peer.on_call = slow
    settings = http_config(tmp_path)
    data = settings.model_dump(mode="json")
    data["mcp"]["servers"]["fixture"]["capacity"] = 3
    runtime = KernelRuntime(type(settings).model_validate(data))
    try:
        await runtime.open()
        for i in range(8):
            process(runtime, f"p{i}", ["test.echo"])
        tasks = [asyncio.create_task(client(runtime, f"p{i}", invocation=f"app-{i}").call(
            "test.echo", {"message": str(i)}, step="run")) for i in range(8)]
        await asyncio.wait_for(reached_three.wait(), 2)
        assert len(runtime.records.get("mcp/pool/endpoint")[1]["holds"]) == 3
        release.set()
        results = await asyncio.wait_for(asyncio.gather(*tasks), 3)
        assert all(result.state == "succeeded" for result in results)
        assert peak == 3 and peer.methods().count("tools/call") == 8
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
    finally:
        release.set()
        await runtime.close()


@pytest.mark.parametrize(("wall_seconds", "elapsed_seconds"), [(100, 10), (-3600, 100)])
async def test_queue_and_sent_tool_expire_on_the_same_bound(
        tmp_path, monkeypatch, mcp_extra, wall_seconds, elapsed_seconds):
    from polyinference.runtime import mcp_deadline

    wall, elapsed = now(), 0
    monkeypatch.setattr(mcp_deadline, "now", lambda: wall)
    monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: elapsed * 1_000_000_000)
    peer = Peer()
    peer.install(monkeypatch)
    sent, release = asyncio.Event(), asyncio.Event()

    async def arrived(_):
        sent.set()
        await release.wait()

    peer.on_call = arrived
    settings = http_config(tmp_path)
    settings = settings.model_copy(update={"limits": settings.limits.model_copy(update={"max_wall_time_ms": 90_000})})
    runtime = KernelRuntime(settings)
    tasks = []
    try:
        await runtime.open()
        for pid in ("sent", "queued"):
            process(runtime, pid, ["test.echo"])
        tasks.append(asyncio.create_task(client(runtime, "sent").call(
            "test.echo", {"message": "sent"}, step="run")))
        await asyncio.wait_for(sent.wait(), 2)
        tasks.append(asyncio.create_task(client(runtime, "queued", invocation="queued").call(
            "test.echo", {"message": "queued"}, step="run")))

        async def observe_queue():
            while not runtime.records.get("mcp/pool/endpoint")[1]["queue"]:
                await asyncio.sleep(0)

        await asyncio.wait_for(observe_queue(), 2)
        wall += timedelta(seconds=wall_seconds)
        elapsed = elapsed_seconds
        active, waiting = await asyncio.wait_for(asyncio.gather(*tasks), 2)
        assert active.state == "uncertain"
        assert (waiting.state, waiting.execution_termination, waiting.error_code) == ("failed", "not_started", "deadline")
        assert peer.methods().count("tools/call") == 1
        assert len(runtime.records.get("mcp/pool/endpoint")[1]["holds"]) == 1
    finally:
        release.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        await runtime.close()


async def test_mcp_can_spend_more_than_an_hour_under_the_original_deadline(tmp_path, monkeypatch, mcp_extra):
    from polyinference.runtime import mcp_deadline

    wall, elapsed = now(), 0
    monkeypatch.setattr(mcp_deadline, "now", lambda: wall)
    monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: elapsed * 1_000_000_000)
    peer = Peer()
    peer.install(monkeypatch)

    async def delayed_discovery(_):
        nonlocal wall, elapsed
        wall += timedelta(seconds=80)
        elapsed += 80

    async def delayed_reply(_):
        nonlocal wall, elapsed
        wall += timedelta(hours=1)
        elapsed += 3600

    peer.on_list = delayed_discovery
    peer.on_call = delayed_reply
    settings = http_config(tmp_path)
    settings = settings.model_copy(update={"limits": settings.limits.model_copy(update={"max_wall_time_ms": 7_200_000})})
    runtime = KernelRuntime(settings)
    try:
        await runtime.open()
        process(runtime, "long", ["test.echo"])
        result = await asyncio.wait_for(client(runtime, "long").call(
            "test.echo", {"message": "one hour"}, step="run"), 2)
        assert result.state == "succeeded" and elapsed == 3680
        row = runtime.records.get("mcp/call/" + result.operation_id)[1]
        assert row["cutoff"] == row["deadline"]
        discovery = runtime.records.get(row["discovery"])[1]
        assert discovery["monotonic_cutoff_ns"] == row["monotonic_cutoff_ns"]
        assert discovery["cutoff"] == row["cutoff"]
        assert peer.methods().count("tools/call") == 1
        assert not runtime.records.get("mcp/pool/endpoint")[1]["holds"]
    finally:
        await runtime.close()


def test_saved_mcp_clock_keeps_its_remaining_budget_or_expires(monkeypatch):
    from polyinference.runtime import mcp_deadline

    wall, elapsed = now(), 0
    monkeypatch.setattr(mcp_deadline, "now", lambda: wall)
    monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: elapsed * 1_000_000_000)
    monkeypatch.setattr(mcp_deadline, "clock_domain", lambda: "same-boot")
    original = mcp_deadline.MCPDeadline.start(wall + timedelta(hours=2)).fields()
    elapsed = 3600
    wall -= timedelta(hours=1)
    assert mcp_deadline.MCPDeadline.load(original).remaining() == 3600
    monkeypatch.setattr(mcp_deadline, "clock_domain", lambda: "rebooted")
    assert mcp_deadline.MCPDeadline.load(original).remaining() == 0
    previous_enqueued = wall + timedelta(hours=1)
    previous_cutoff = previous_enqueued + timedelta(seconds=60)
    legacy = {"cutoff": previous_cutoff.isoformat(), "enqueued_at": previous_enqueued.isoformat()}
    assert mcp_deadline.MCPDeadline.load(legacy).remaining() == 60


@pytest.mark.parametrize("payload", [
    b'{"a": 1, "a": 2}', b'{"a":1e999}', b'{"a":NaN}', b"[" * 33 + b"0" + b"]" * 33,
])
def test_bounded_json_rejects_malformed_frames(mcp_extra, payload):
    from polyinference.runtime.mcp_transport import WireFailure, bounded_json

    with pytest.raises(WireFailure):
        bounded_json(payload)


@pytest.mark.parametrize(("cancel_status", "read", "settlement"), [
    (202, "valid", "cancel_notification_acknowledged"),
    (202, "malformed", "cancel_notification_acknowledged"),
    (400, "valid", "cancel_notification_rejected_400"),
    (400, "malformed", "cancel_notification_rejected_400"),
    (400, "first", "cancel_notification_rejected_400"),
    (400, "lost", "cancel_notification_rejected_400"),
    (httpx.ConnectError, "valid", "cancel_notification_connect_failed"),
    (None, "valid", None),  # No spare slot for a notification.
    (503, "valid", None),
    (httpx.ReadError, "valid", None),
    (httpx.WriteError, "valid", None),
    (httpx.ReadTimeout, "valid", None),
    ("wrong-session", "valid", None),
    ("nonempty-202", "valid", None),
    ("partial-400", "valid", None),
])
async def test_http_cancel_and_read_settle_independently(
        tmp_path, monkeypatch, mcp_extra, cancel_status, read, settlement):
    """Vary each exchange independently and check the exact owners through reopen."""
    notifications = []
    cancelling, finish_cancel = asyncio.Event(), asyncio.Event()

    class BrokenStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"partial"
            raise httpx.ReadError("interrupted body")

    class CancelPeer(Peer):
        async def handle(self, request):
            if request.method == "POST":
                frame = json.loads(await request.aread())
                if frame["method"] == "notifications/cancelled":
                    notifications.append(frame)
                    if read == "first":
                        cancelling.set()
                        await finish_cancel.wait()
                    if isinstance(cancel_status, type):
                        raise cancel_status("transport failure", request=request)
                    if cancel_status == "wrong-session":
                        return stream_reply(b"", status=400, headers={"Mcp-Session-Id": "other"})
                    if cancel_status == "nonempty-202":
                        return stream_reply(b"unexpected", status=202)
                    if cancel_status == "partial-400":
                        return httpx.Response(400, stream=BrokenStream())
                    return stream_reply(b"" if cancel_status == 202 else b'{"error":"unsupported"}',
                                        status=cancel_status)
            return await super().handle(request)

    peer = CancelPeer()
    peer.install(monkeypatch)
    entered, release = asyncio.Event(), asyncio.Event()

    async def wait_for_cancel(frame):
        if frame["params"]["arguments"]["message"] == "first":
            entered.set()
            await release.wait()
            if read == "lost":
                raise httpx.ReadError("lost tool reply")
            if read == "malformed":
                return json_reply({"jsonrpc": "2.0", "id": frame["id"], "result": {"content": [{"type": "widget"}]}})

    peer.on_call = wait_for_cancel
    raw = http_config(tmp_path).model_dump(mode="json")
    raw["mcp"]["servers"]["fixture"]["capacity"] = 1 if cancel_status is None else 2
    settings = type(http_config(tmp_path)).model_validate(raw)
    runtime = KernelRuntime(settings)
    unresolved = cancel_status is not None and settlement is None

    def holds():
        return runtime.records.get("mcp/pool/endpoint")[1]["holds"]

    try:
        await runtime.open()
        process(runtime, "a", ["test.echo"])
        process(runtime, "b", ["test.echo"])
        a = client(runtime, "a", invocation="a")
        b = client(runtime, "b", invocation="b")
        first = asyncio.create_task(a.call("test.echo", {"message": "first"}, step="read"))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            [(owner, _, call)] = runtime.records.scan("mcp/call/")
            if read == "first":
                pending = asyncio.create_task(a.cancel("read"))
                await asyncio.wait_for(cancelling.wait(), 5)
                release.set()
                await asyncio.wait_for(first, 5)
                assert list(holds().values()) == ["cancel"]
                finish_cancel.set()
                await asyncio.wait_for(pending, 5)
            else:
                await a.cancel("read")
                assert holds()[owner] == "tool"
                assert len(holds()) == 1 + int(unresolved)
                if settlement and read == "valid":
                    other = await asyncio.wait_for(b.call("test.echo", {"message": "early"}, step="early"), 5)
                    assert other.state == "succeeded" and holds() == {owner: "tool"}
            await a.cancel("read")
        finally:
            finish_cancel.set()
            release.set()
            result = await asyncio.wait_for(first, 10)
        controls = [(key, row) for key, _, row in runtime.records.scan("mcp/control/") if row["kind"] == "cancel"]
        assert len(notifications) == len(controls) == int(cancel_status is not None)
        if controls:
            [(control, row)] = controls
            assert row["original_owner"] == owner
            assert row["session_generation"] == call["session_generation"]
            assert row["wire_id"] == call["wire_id"] == notifications[0]["params"]["requestId"]
            assert row["state"] == ("uncertain" if unresolved else "settled")
            assert row.get("settlement") == settlement
        assert not result.artifact_refs
        if read == "lost":
            assert result.state == "uncertain"
            expected = {owner: "tool"}
        else:
            assert (result.state, result.execution_termination) == ("cancelled", "confirmed_stopped")
            expected = {control: "cancel"} if unresolved else {}
        assert holds() == expected
        other = await asyncio.wait_for(b.call("test.echo", {"message": "second"}, step="unrelated"), 10)
        if expected:
            assert (other.state, other.error_code) == ("denied", "reconciliation_required")
        else:
            assert other.state == "succeeded"
    finally:
        await runtime.close()

    reopened = KernelRuntime(settings)
    try:
        await reopened.open()
        retained = reopened.records.get("mcp/pool/endpoint")[1]["holds"]
        assert retained == expected
        if controls:
            assert reopened.records.get(control)[1] == row
        if unresolved:
            signal = request_resume(reopened.records, request_id="cancel-recovery")
            with pytest.raises(RuntimeError, match="MCP recovery unresolved.*notifications/cancelled"):
                await reopened.prepare_resume(signal)
        elif not expected:
            assert not reopened.mcp.control_holds()
            again = client(reopened, "b", invocation="b")
            assert (await again.call("test.echo", {"message": "after"}, step="after")).state == "succeeded"
        assert len(notifications) == int(cancel_status is not None)
    finally:
        await reopened.close()
