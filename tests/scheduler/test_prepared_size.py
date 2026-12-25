"""Route each step with the same prepared input that the kernel will measure."""

import json
import sys

import pytest
from test_builtin_web_search import search_peer
from test_routing import config, endpoint

from polyinference.primitives import canonical
from polyinference.runtime.codex import CodexAppServer
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler.batch import open_managed_batch


@pytest.mark.parametrize("native,expected", [(False, "monthly"), (True, "tiny")])
async def test_auto_avoids_a_short_context_before_registering_a_process(tmp_path, monkeypatch, native, expected):
    sent = []

    async def generate(client, messages, *args, **kwargs):
        sent.append(client.endpoint.model)
        text = json.dumps({"final": client.endpoint.model})
        if isinstance(client, CodexAppServer):
            text = json.dumps({"text": text})
        return {"text": text, "model": client.endpoint.model, "usage": {"total_tokens": 9}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr(CodexAppServer, "generate_job", generate)
    # Prefer the short-context endpoint on speed. The raw request includes
    # instructions and a reply reservation. Native also carries a schema.
    cloud = endpoint("monthly")
    if native:
        cloud.update(protocol="codex_app_server", command=[sys.executable], reasoning_effort="none")
    cfg = config(tmp_path, cloud=cloud, model_call_retries=0, routes={
        "local": dict(context_tokens=4000 if native else 1024, output_tokens=100,
                      estimated_seconds=4 if native else 1),
        "cloud": dict(context_tokens=1400 if native else 4000, billing="subscription",
                      estimated_seconds=1 if native else 4),
    })
    row = dict(id="one", design="simple", task="x" * 600, documents={}, budget={"max_calls": 1})
    async with open_managed_batch(cfg, [row]) as batch:
        result, = await batch.wait()
        assert result.get("answer") == expected, result
        assert len(batch.records.scan("process/")) == 1
    assert sent == [expected]


@pytest.mark.parametrize("protocol", ["chat", "responses", "anthropic", "gemini"])
async def test_pinned_raw_reply_uses_a_supported_size_that_fits(tmp_path, monkeypatch, protocol):
    sent = []

    async def generate(client, messages, max_output, **kwargs):
        sent.append((client.endpoint.model, max_output))
        return {"text": '{"final":"done"}', "model": client.endpoint.model, "usage": {"total_tokens": 9}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = config(tmp_path, local=endpoint("tiny", "local", protocol=protocol), model_call_retries=0,
                 routes={"local": dict(output_sizes=[64, 256, 512], context_tokens=1280)})
    row = dict(id="one", design="simple", task="x" * 600, documents={}, binding="local",
               preferences={"priority": "high"})
    async with open_managed_batch(cfg, [row]) as batch:
        result, = await batch.wait()
        assert result.get("answer") == "done", result
    assert sent == [("tiny", 64)]


async def test_reply_limit_digit_changes_fit_and_auto_selection(tmp_path, monkeypatch):
    sent = []

    async def generate(client, messages, max_output, *, prepared, **kwargs):
        sent.append((client.endpoint.model, max_output, len(canonical(prepared))))
        return {"text": '{"final":"75"}', "model": client.endpoint.model, "usage": {"total_tokens": 12}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    row = dict(id="stock", design="simple", task='Sum the units in "Montréal": 45 cartons\n30 cartons.',
               documents={}, preferences={"priority": "high"}, budget={"max_calls": 1, "allow_metered": False})

    async def run(name, context):
        cfg = config(tmp_path / name, model_call_retries=0, routes={
            "local": dict(output_sizes=[99, 100], context_tokens=context),
            "cloud": dict(output_tokens=128, billing="subscription", estimated_seconds=4),
        })
        async with open_managed_batch(cfg, [row]) as batch:
            result, = await batch.wait()
            assert result.get("answer") == "75", result

    # Derive the boundary from the actual wire so prompt changes do not
    # invalidate the test. At 99, both the limit and its encoding shrink.
    await run("ample", 4096)
    model, output, size = sent[0]
    assert (model, output) == ("tiny", 100)
    await run("exact", size - 1 + 99)
    await run("short", size - 2 + 99)
    assert sent[1] == ("tiny", 99, size - 1)
    assert sent[2][:2] == ("monthly", 128)
    assert len(sent) == 3


async def test_auto_sizes_tool_call_and_excerpt_before_the_next_turn(tmp_path, monkeypatch, mcp_extra):
    peer = search_peer()
    peer.reply["content"][0]["text"] += "x" * 600
    peer.install(monkeypatch)
    sent = []

    async def generate(client, messages, *args, **kwargs):
        sent.append(client.endpoint.model)
        text = '{"final":"618"}' if "PEP 618" in str(messages) else '{"lookup":"PEP"}'
        return {"text": text, "model": client.endpoint.model, "usage": {"total_tokens": 9}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = config(tmp_path, web_search_provider="exa", model_call_retries=0, routes={
        "local": dict(context_tokens=1024, output_tokens=100),
        "cloud": dict(context_tokens=4000, billing="subscription", estimated_seconds=4),
    })
    row = dict(id="one", design="simple", task="Which PEP?", task_classification="public",
               budget={"max_calls": 2})
    async with open_managed_batch(cfg, [row]) as batch:
        result, = await batch.wait()
        assert result.get("answer") == "618", result
    assert sent == ["tiny", "monthly"]
    assert peer.methods().count("tools/call") == 1
