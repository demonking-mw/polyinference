"""The independent Everything peer exercises the production adapter."""

import asyncio
import json
import os
import shutil
import socket

import pytest
from mcp_support import ROOT, client, config, process

from polyinference.primitives import digest
from polyinference.runtime.kernel import KernelRuntime

FIXTURE = ROOT / "tests/fixtures/mcp-everything"


async def readiness(child, host, port):
    while child.returncode is None:
        try:
            _, writer = await asyncio.open_connection(host, port)
        except OSError:
            await asyncio.sleep(0.025)
        else:
            writer.close()
            await writer.wait_closed()
            return
    raise RuntimeError("Everything HTTP fixture exited before readiness")


@pytest.mark.parametrize("transport", ["stdio", "http"])
async def test_everything_echo_is_replayed_without_a_second_send(tmp_path, monkeypatch, mcp_extra, transport):
    from polyinference.runtime import mcp_transport

    node = shutil.which("node")
    entry = FIXTURE / "node_modules/@modelcontextprotocol/server-everything/dist/index.js"
    if not node or not entry.is_file():
        if os.getenv("POLYINFERENCE_MCP_FIXTURE_REQUIRED") == "1":
            pytest.fail("Install the locked Everything package and provide Node")
        pytest.skip("Install Everything with npm ci --prefix tests/fixtures/mcp-everything --ignore-scripts")
    profile = {"transport": transport, "pool": "echo", "principal": "fixture-principal"}
    child = None
    if transport == "stdio":
        profile["argv"] = [node, str(entry), "stdio"]
    else:
        with socket.socket() as allocate:
            allocate.bind(("127.0.0.1", 0))
            port = allocate.getsockname()[1]
        profile["url"] = f"http://127.0.0.1:{port}/mcp"
        child = await asyncio.create_subprocess_exec(
            node, str(entry), "streamableHttp", cwd=tmp_path,
            env={"HOST": "127.0.0.1", "PORT": str(port), "HOME": str(tmp_path), "TMPDIR": str(tmp_path)},
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
        )
    runtime = KernelRuntime(config(tmp_path, servers={"fixture": profile}, tools={"test.echo": {
        "server": "fixture", "remote": "echo", "version": 1, "effect_class": "read",
        "max_classification": "public", "input_schema": json.loads((FIXTURE / "echo-input.json").read_bytes()),
    }}))
    exchanges = []
    write = mcp_transport.Session._write
    http_client = mcp_transport.http_client

    def record(body):
        frame = json.loads(body)
        if frame.get("method") == "tools/call":
            [(_, _, intent)] = runtime.records.scan("mcp/call/")
            assert intent["state"] == "dispatch_intent"
            assert intent["wire_id"] == frame["id"] and intent["outbound_fingerprint"] == digest(body)
            exchanges.append(frame)

    async def trace_write(session, body):
        record(body)
        await write(session, body)

    async def trace_post(request):
        if request.method == "POST":
            record(await request.aread())

    def traced_http(**headers):
        adapter = http_client(**headers)
        adapter.event_hooks["request"].append(trace_post)
        return adapter

    monkeypatch.setattr(mcp_transport.Session, "_write", trace_write)
    monkeypatch.setattr(mcp_transport, "http_client", traced_http)
    try:
        if child:
            await asyncio.wait_for(readiness(child, "127.0.0.1", port), 5)
        await runtime.open()
        process(runtime, "echo", ["test.echo"])
        tools = client(runtime, "echo")
        assert [item["name"] for item in await tools.list()] == ["test.echo"]
        first = await tools.call("test.echo", {"message": "probe"}, step="echo-0")
        again = await tools.call("test.echo", {"message": "probe"}, step="echo-0")
        assert first == again
        assert first.state == "succeeded" and first.text == ["Echo: probe"]
        assert first.receipt_ref and len(exchanges) == 1
        assert runtime.records.get("mcp/pool/echo")[1]["holds"] == {}
        with pytest.raises(ValueError, match="changed intent"):
            await tools.call("test.echo", {"message": "changed"}, step="echo-0")
    finally:
        await runtime.close()
        if child and child.returncode is None:
            child.kill()
            await child.wait()
