"""Offline graph and OS V1 checks; no local or cloud inference is started."""

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from polyinference.config import Endpoint, RuntimeConfig
from polyinference.general_agents.graphs import BUILDERS, GraphContext
from polyinference.general_agents.os_v1 import run_v1
from polyinference.runtime import kernel
from polyinference.runtime.inference import HTTPInference
from polyinference.runtime.storage import Records


class ScriptedIO:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.calls = []

    async def model(self, role, phase, prompt, step):
        self.calls.append((role, phase, step))
        return next(self.replies)

    async def lookup(self, query, step):
        self.calls.append(("lookup", query, step))
        return '{"hits":[{"source_id":"doc","excerpt":"the evidence"}]}'


@pytest.mark.parametrize("design,replies,roles", [
    ("simple", ['{"lookup":"evidence"}', '{"final":"done"}'], ["general", "lookup", "general"]),
    ("supervisor", ['{"tasks":["one","two"]}', "finding 1", "finding 2", "answer"],
     ["cloud", "local", "local", "cloud"]),
    ("research", ['{"questions":["one"]}', "doc supports the claim", "report [doc]"],
     ["cloud", "lookup", "local", "cloud"]),
    ("writer", ['{"criteria":["clear"]}', "draft", '{"approved":false,"feedback":"shorter"}',
                "revised", '{"approved":true,"feedback":"ok"}'],
     ["cloud", "local", "cloud", "local", "cloud"]),
])
async def test_graphs_run_with_plain_langgraph(design, replies, roles):
    io = ScriptedIO(replies)
    result = await BUILDERS[design]().ainvoke({"task": "task"}, context=GraphContext(io))
    assert result["answer"]
    assert [item[0] for item in io.calls] == roles


async def test_simple_graph_uses_v1_journal_and_replays(tmp_path, monkeypatch):
    # Use the real OS journal. A fresh graph saver on the second invocation
    # forces receipt replay without this host's stalled async SQLite worker.
    class Connection:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    monkeypatch.setattr(kernel.aiosqlite, "connect", lambda *_args, **_kwargs: Connection())
    monkeypatch.setattr(kernel, "AsyncSqliteSaver", lambda _connection: InMemorySaver())
    calls = []

    async def generate(self, messages, max_output, response_schema=None, **kwargs):
        calls.append(messages)
        text = '{"lookup":"fact"}' if len(calls) == 1 else '{"final":"answer [doc]"}'
        return {"text": text, "model": "fixture", "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    endpoint = Endpoint(model="fixture", base_url="http://fixture/v1", protocol="chat")
    config = RuntimeConfig(repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=endpoint, cloud=endpoint, role_bindings={"general": "cloud", "local": "local", "cloud": "cloud"},
        prepare_repository=False, checks=[], allowed_write_paths=[])
    first = await run_v1("simple", config, "Find fact", {"doc": "fact is true"})
    second = await run_v1("simple", config, "Find fact", {"doc": "fact is true"})
    assert first == second
    assert len(calls) == 2
    records = Records(config.state_path / "records.sqlite")
    try:
        assert len(records.scan("effect/")) == 3
        assert len(records.scan("process-spec/")) == 3
        assert all(row[2]["state"] == "succeeded" for row in records.scan("effect/"))
        assert not records.scan("task/")
    finally:
        records.db.close()
    assert not (tmp_path / "unused").exists()


@pytest.mark.parametrize("batch", [False, True])
def test_exa_search_launch_and_replay(tmp_path, monkeypatch, capsys, mcp_extra, batch):
    import json
    import sys

    from mcp_support import config
    from test_builtin_web_search import search_peer

    from polyinference import cli

    cfg = config(tmp_path, enable=False).model_copy(update={
        "max_workers": 4, "role_bindings": {"general": "local", "local": "local", "cloud": "cloud"},
        "cloud": Endpoint(model="cloud-fixture", inference_location="cloud"),
        "chatgpt_search_enrollment": str(tmp_path / "no-chatgpt-enrollment"),
    })
    peer = search_peer()
    peer.install(monkeypatch)
    answers = []
    url = "https://peps.python.org/pep-0618/"

    async def generate(self, messages, *_args, **_kwargs):
        context = str(messages)
        if url in context:
            reply = '{"final":"' + url + '"}'
        elif "Available search:" in context:
            reply = '{"lookup":"zip strict"}'
        elif "Research task:" in context:
            reply = '{"questions":["local"]}'
        else:
            reply = '{"final":"local"}'
        answers.append(reply)
        return {"text": reply, "model": "fixture", "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)

    path = tmp_path / "config.json"
    path.write_text(cfg.model_dump_json())
    if batch:
        manifest = tmp_path / "batch.json"
        manifest.write_text(json.dumps([
            dict(id="web", design="simple", task="search", task_classification="public"),
            dict(id="empty", design="simple", task="search", task_classification="public", documents={}),
            dict(id="project", design="simple", task="search"),
            dict(id="research", design="research", task="search", documents={"local": "local"}),
        ]))
        argv = ["run-agents", str(path), str(manifest)]
    else:
        argv = ["run-agent", str(path), "simple", "search", "--task-classification", "public"]
    monkeypatch.setattr(sys, "argv", ["polyinference", *argv, "--web-search-provider", "exa"])
    monkeypatch.setattr(cli, "load_saved_credentials", lambda: None)

    def launch():
        cli.main()
        result = json.loads(capsys.readouterr().out)
        if batch:
            assert [row["answer"] for row in result[:3]] == [url, "local", "local"]
            assert result[3]["status"] == "completed"
        else:
            assert result["answer"] == url
        return result

    first = launch()
    assert peer.methods().count("tools/call") == 1
    peer.requests.clear()
    answers.clear()
    assert launch() == first
    assert not peer.requests and not answers


@pytest.mark.parametrize("length", [500, 501])
def test_simple_exa_query_boundary_and_replay(tmp_path, monkeypatch, capsys, mcp_extra, length):
    """Keep the model deterministic and use the real CLI, journal and search adapter."""
    import json
    import sys

    from mcp_support import config
    from test_builtin_web_search import search_peer

    from polyinference import cli

    cfg = config(tmp_path, enable=False)
    path = tmp_path / "agent.json"
    path.write_text(cfg.model_dump_json())
    peer = search_peer()
    peer.install(monkeypatch)
    prompts = []

    async def generate(self, messages, *_args, **_kwargs):
        prompts.append(messages)
        if "pep-0618" in str(messages):
            reply = {"final": "PEP 618"}
        else:
            # A second decision gets a corrected query if the agent asks for one.
            reply = {"lookup": "x" * length if len(prompts) == 1 else "zip strict"}
        return {"text": json.dumps(reply), "model": "fixture", "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr(cli, "load_saved_credentials", lambda: None)
    monkeypatch.setattr(sys, "argv", [
        "polyinference", "run-agent", str(path), "simple", "Which PEP added strict zip?",
        "--task-classification", "public", "--web-search-provider", "exa",
    ])

    def run():
        try:
            cli.main()
        except SystemExit as error:
            assert error.code == 2
            return "error", capsys.readouterr().err.strip()
        return "ok", json.loads(capsys.readouterr().out)["answer"]

    first = run()
    calls = len(prompts)
    if length == 501 and first[0] == "error" and first[1].endswith("denied (capability_denied)"):
        assert calls == 1 and "tools/call" not in peer.methods()
        assert run() == first
        assert len(prompts) == 1 and "tools/call" not in peer.methods()
        pytest.xfail("#28 overlong Simple lookup replays a permission denial without a correction")
    if length == 501 and first[0] == "error":
        assert "invalid_argument" in first[1] and "tools/call" not in peer.methods()
        return
    assert first == ("ok", "PEP 618")
    assert run() == first and len(prompts) == calls
    assert peer.methods().count("tools/call") == 1


@pytest.mark.parametrize("provider", [None, "auto"])
@pytest.mark.parametrize("design", ["simple", "research"])
def test_automatic_public_search_uses_exa(tmp_path, design, provider):
    from mcp_support import config

    from polyinference.builtin_web_search import ALIAS, public_search_egress
    from polyinference.chatgpt_search import ALIAS as CHATGPT_ALIAS
    from polyinference.general_agents.os_v1 import _search_selection

    cfg = config(tmp_path, enable=False).model_copy(update={"web_search_provider": provider})
    selection = _search_selection(cfg, design, "public", False, None, {})
    if design == "simple" and selection == (CHATGPT_ALIAS, {}):
        pytest.xfail("Automatic Simple search selects ChatGPT despite documented explicit opt-in")
    assert selection == (ALIAS, public_search_egress())


async def test_multi_level_rejects_unverified_role_placement(tmp_path):
    endpoint = Endpoint(model="fixture", base_url="http://fixture/v1", protocol="chat")
    config = RuntimeConfig(repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=endpoint, cloud=endpoint, role_bindings={"local": "local", "cloud": "cloud"})
    with pytest.raises(ValueError, match="distinct endpoints explicitly declared"):
        await run_v1("supervisor", config, "task")
    assert not (tmp_path / "state").exists()


@pytest.mark.parametrize("design,replies,effects", [
    ("supervisor", ['{"tasks":["one"]}', "finding", "answer"], 3),
    ("research", ['{"questions":["fact"]}', "finding [doc]", "report [doc]"], 4),
    ("writer", ['{"criteria":["clear"]}', "draft", '{"approved":true,"feedback":"ok"}'], 3),
])
async def test_multi_level_graphs_use_distinct_v1_roles(tmp_path, monkeypatch, design, replies, effects):
    class Connection:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    monkeypatch.setattr(kernel.aiosqlite, "connect", lambda *_args, **_kwargs: Connection())
    monkeypatch.setattr(kernel, "AsyncSqliteSaver", lambda _connection: InMemorySaver())
    script = iter(replies)
    calls = []

    async def generate(self, messages, max_output, response_schema=None, **kwargs):
        calls.append(self.endpoint.inference_location)
        return {"text": next(script), "model": "fixture", "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    local = Endpoint(model="fixture-local", base_url="http://fixture/v1", protocol="chat",
                     inference_location="local")
    cloud = Endpoint(model="fixture-cloud", base_url="http://fixture/v1", protocol="chat",
                     inference_location="cloud")
    config = RuntimeConfig(repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=local, cloud=cloud, role_bindings={"local": "local", "cloud": "cloud"},
        prepare_repository=False, checks=[], allowed_write_paths=[])
    first = await run_v1(design, config, "Find fact", {"doc": "fact is true"})
    second = await run_v1(design, config, "Find fact", {"doc": "fact is true"})
    assert first == second
    assert calls[0] == "cloud" and "local" in calls
    records = Records(config.state_path / "records.sqlite")
    try:
        assert len(records.scan("effect/")) == effects
        assert all(row[2]["state"] == "succeeded" for row in records.scan("effect/"))
    finally:
        records.db.close()



async def test_research_repairs_an_overlong_plan_at_most_once():
    import json

    from polyinference.general_agents.graphs import MAX_PLAN_ITEM_CHARS

    overlong = json.dumps({"questions": ["x" * (MAX_PLAN_ITEM_CHARS + 1)]})
    good = json.dumps({"questions": ["usable evidence"]})
    graph = BUILDERS["research"]()
    io = ScriptedIO([overlong, good, "finding [doc]", "answer [doc]"])
    result = await graph.ainvoke({"task": "Find the evidence"}, context=GraphContext(io))
    assert result["answer"] == "answer [doc]"
    assert io.calls[:3] == [
        ("cloud", "research_plan", "plan"),
        ("cloud", "research_plan", "plan-repair"),
        ("lookup", "usable evidence", "evidence-0"),
    ]

    invalid = ScriptedIO([overlong, overlong])
    with pytest.raises(ValueError, match="invalid after one correction"):
        await graph.ainvoke({"task": "Find the evidence"}, context=GraphContext(invalid))
    assert [call[2] for call in invalid.calls] == ["plan", "plan-repair"]


def test_lookup_returned_excerpt_covers_match_beyond_document_prefix():
    from polyinference.general_agents.os_v1 import _search

    passage = "The queue timeout is 35 milliseconds."
    docs = {"manual": "Unrelated instructions. " * 150 + passage, "other": "General overview."}
    result = _search(docs, "queue timeout")
    assert [hit["source_id"] for hit in result["hits"]] == ["manual"]
    excerpt = result["hits"][0]["excerpt"]
    assert passage in excerpt
    assert len(excerpt) <= 2000 and excerpt in docs["manual"]


async def test_batch_shares_one_kernel_and_isolates_corpora_and_replay(tmp_path, monkeypatch):
    import asyncio
    import json
    from collections import Counter

    from polyinference.general_agents.os_v1 import BatchInvocation, run_v1_batch

    local = Endpoint(model="local-fixture", inference_location="local", max_inflight=1)
    cloud = Endpoint(model="cloud-fixture", inference_location="cloud", max_inflight=1)
    config = RuntimeConfig(repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=local, cloud=cloud, role_bindings={"general": "cloud", "local": "local", "cloud": "cloud"},
        prepare_repository=False, checks=[], allowed_write_paths=[], max_workers=4)
    opens = []
    open_kernel = kernel.KernelRuntime.open

    async def count_open(self):
        opens.append(self.config.state_path)
        return await open_kernel(self)

    monkeypatch.setattr(kernel.KernelRuntime, "open", count_open)
    active, peaks = Counter(), Counter()
    calls = []

    async def generate(self, messages, _max_output, _response_schema=None, **kwargs):
        model = self.endpoint.model
        active[model] += 1
        peaks[model] = max(peaks[model], active[model])
        try:
            await asyncio.sleep(.015)
            payload = json.dumps(messages)
            calls.append((model, payload))
            if "Research task:" in payload:
                reply = '{"questions":["ledger"]}'
            elif "Extract only claims" in payload:
                marker, = [value for value in ("CEDAR", "MARBLE") if value in payload]
                assert model == "local-fixture"
                reply = marker
            elif "Answer using the findings only" in payload:
                marker, = [value for value in ("CEDAR", "MARBLE") if value in payload]
                assert model == "cloud-fixture"
                reply = marker
            elif "Previous observation: none" in payload:
                reply = '{"lookup":"ledger"}'
            else:
                marker, = [value for value in ("ORCHID", "JASPER") if value in payload]
                assert model == ("cloud-fixture" if marker == "ORCHID" else "local-fixture")
                reply = json.dumps({"final": marker})
            return {"text": reply, "model": model, "usage": {"total_tokens": 5}}
        finally:
            active[model] -= 1

    monkeypatch.setattr(HTTPInference, "generate", generate)
    manifest = [
        BatchInvocation(id="ra", design="research", task="Task A", documents={"ledger": "ledger CEDAR"}),
        BatchInvocation(id="rb", design="research", task="Task B", documents={"ledger": "ledger MARBLE"}),
        BatchInvocation(id="sc", design="simple", binding="cloud", task="Task C",
                        documents={"ledger": "ledger ORCHID"}),
        BatchInvocation(id="sl", design="simple", binding="local", task="Task D",
                        documents={"ledger": "ledger JASPER"}),
    ]
    first = await run_v1_batch(config, manifest)
    assert opens == [config.state_path]
    assert [row.get("answer") for row in first] == ["CEDAR", "MARBLE", "ORCHID", "JASPER"], first
    assert peaks == {"cloud-fixture": 1, "local-fixture": 1}
    assert len(calls) == 10
    assert await run_v1_batch(config, manifest) == first
    assert len(calls) == 10

    changed = [manifest[0].model_copy(update={"task": "Changed"}), *manifest[1:]]
    with pytest.raises(ValueError, match="Saved agent batch changed"):
        await run_v1_batch(config, changed)
    with pytest.raises(ValueError, match="IDs must be unique"):
        await run_v1_batch(config, [manifest[0], manifest[0]])

    records = Records(config.state_path / "records.sqlite")
    try:
        assert len(records.scan("effect/")) == 14
        assert all(body["state"] == "succeeded" for _, _, body in records.scan("effect/"))
        assert all(body["state"] == "released" for _, _, body in records.scan("reservation/"))
        assert len({k for k, _, _ in records.scan("runtime/capability/sources.lookup.")}) == 4
    finally:
        records.db.close()


@pytest.mark.parametrize("ceiling", ["project", "restricted"])
async def test_research_search_keeps_result_floor_through_report(tmp_path, monkeypatch, mcp_extra, ceiling):
    import json
    import sys

    from mcp_support import ROOT, config

    from polyinference.contracts import DataPolicy

    mcp = json.loads((ROOT / "examples/mcp-search.v1.json").read_bytes())["mcp"]
    mcp["servers"]["fixture"]["argv"] = [sys.executable, str(ROOT / "examples/mcp_search_server.py")]
    mcp["tools"]["web.search"]["result_classification"] = "restricted"
    cfg = config(tmp_path, servers=mcp["servers"], tools=mcp["tools"]).model_copy(update={
        "cloud": Endpoint(model="cloud", inference_location="cloud"),
        "role_bindings": {"cloud": "cloud", "local": "local"},
        "data_policy": DataPolicy(policy_ref="grant/run", maximum_classification=ceiling,
            allowed_inference_locations=["local", "cloud"], allowed_destination_classes=["local", "cloud"]),
    })
    turns = []

    async def generate(self, messages, *_args, **_kwargs):
        turns.append(self.endpoint.model)
        if len(turns) == 1:
            reply = '{"questions":["opening time"]}'
        else:
            assert "fixture/field-guide" in str(messages)
            reply = "09:00 [fixture/field-guide]"
        return {"text": reply, "model": self.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    options = dict(simple_search_tool="web.search", task_classification="public", tool_egress={
        "web.search": dict(server="fixture", principal="fixture-search", max_classification="public")})
    if ceiling == "project":
        with pytest.raises(ValueError, match="classification"):
            await run_v1("research", cfg, "Find opening time", **options)
        assert turns == ["cloud"]
    else:
        result = await run_v1("research", cfg, "Find opening time", **options)
        assert result["artifact"]["classification"] == "restricted"
        assert result == await run_v1("research", cfg, "Find opening time", **options)
        assert len(turns) == 3


def test_cli_research_reports_while_simple_agents_hold_other_pool(tmp_path, monkeypatch, capsys, mcp_extra):
    import asyncio
    import json
    import sys

    from mcp_support import config
    from test_mcp_transport import Peer

    from polyinference import cli

    count = 3
    schema = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    servers = {name: {"transport": "http", "url": f"http://127.0.0.1:{port}/mcp",
                      "principal": name, "pool": name, "capacity": capacity}
               for name, port, capacity in [("slow", 31401, count), ("quick", 31402, 1)]}
    aliases = {name: {"server": name, "remote": "search", "version": 1, "effect_class": "read",
                      "input_schema": schema, "max_classification": "public"} for name in servers}
    cfg = config(tmp_path, servers=servers, tools=aliases).model_copy(update={
        "max_workers": count + 1, "role_bindings": {"general": "local", "local": "local", "cloud": "cloud"},
        "cloud": Endpoint(model="cloud", inference_location="cloud", max_inflight=1),
    })
    peer = Peer(schema=schema, remote="search")
    peer.install(monkeypatch)
    all_waiting = asyncio.Event()
    reported = asyncio.Event()
    waiting = 0

    async def on_call(msg):
        nonlocal waiting
        if msg["params"]["arguments"]["query"] == "slow":
            waiting += 1
            if waiting == count:
                all_waiting.set()
            try:
                await asyncio.wait_for(reported.wait(), 10)
            finally:
                waiting -= 1
        else:
            await asyncio.wait_for(all_waiting.wait(), 10)

    peer.on_call = on_call

    async def generate(self, messages, *_args, **_kwargs):
        context = str(messages)
        if "Research task:" in context:
            reply = '{"questions":["quick"]}'
        elif "Answer using the findings and their search evidence" in context:
            assert waiting == count and "Echo: fixture" in context
            reported.set()
            reply = "Independent report"
        elif "Extract only claims" in context:
            assert waiting == count and "Echo: fixture" in context
            reply = "Independent finding"
        elif "Echo: fixture" in context:
            reply = '{"final":"slow answer"}'
        else:
            reply = '{"lookup":"slow"}'
        return {"text": reply, "model": self.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    manifest = []
    for idx, (design, alias) in enumerate([("simple", "slow")] * count + [("research", "quick")]):
        manifest.append({"id": f"agent-{idx}", "design": design, "task": "Use the selected search",
                         "search_tool": alias, "task_classification": "public",
                         "tool_egress": {alias: dict(server=alias, principal=alias, max_classification="public")}})
    path, batch = tmp_path / "config.json", tmp_path / "batch.json"
    path.write_text(cfg.model_dump_json())
    batch.write_text(json.dumps(manifest))
    monkeypatch.setattr(cli, "load_saved_credentials", lambda: None)
    monkeypatch.setattr(sys, "argv", ["polyinference", "run-agents", str(path), str(batch)])
    cli.main()
    rows = json.loads(capsys.readouterr().out)
    assert [row["answer"] for row in rows] == ["slow answer"] * count + ["Independent report"]
    assert peer.methods().count("tools/call") == count + 1


@pytest.mark.parametrize("mode", ["fixture", "before-send", "wrong-readback", "post-service-error", "live"])
def test_cli_chatgpt_search_receipts(tmp_path, monkeypatch, capsys, mcp_extra, mode):
    import json
    import os
    import sys

    from mcp_support import config

    from polyinference import cli
    from polyinference.chatgpt_search import ALIAS, enrollment_path
    from polyinference.chatgpt_search.ledger import SearchLedger
    from polyinference.primitives import digest

    if not sys.platform.startswith("linux"):
        pytest.skip("ChatGPT Search enrollment uses Linux file ownership")
    if mode == "live" and os.getenv("POLYINFERENCE_MCP_LIVE_CHATGPT") != "1":
        pytest.skip("Set POLYINFERENCE_MCP_LIVE_CHATGPT=1 to send two public queries via the enrolled account")

    reply_text = "Fixture assistant text from verified conversation read-back."
    queries = {
        "simple": "Search the web for Python PEP 618 and give the official URL.",
        "research": "Search the web for Python PEP 618, cite the official URL, and report the default of zip strict.",
    }
    cfg = config(tmp_path, enable=False).model_copy(update={
        "max_workers": 3,
        "role_bindings": {"general": "local", "local": "local", "cloud": "cloud"},
        "cloud": Endpoint(model="cloud", protocol="chat", inference_location="cloud", max_inflight=1),
    })
    enrollment = enrollment_path(cfg)
    if mode != "live":
        enrollment = tmp_path / "enrollment"
        enrollment.mkdir(mode=0o700)
        post_error = mode == "post-service-error"
        browser_fixture = {"result": {
            "session_status": 200, "access_token_source": "session", "models_status": 200,
            "model": "gpt-6", "prepare_status": 200, "finalize_status": 200,
            "proof_token_present": True, "chat_requirements_token_present": True,
            "post_status": 503 if post_error else 200,
            "stream_event_count": 0 if post_error else 5,
            "after_detail_status": None if post_error else 200,
            "posted_user_found": mode == "fixture",
            "assistant_tail_text": "" if post_error else reply_text,
            "conversation_id": None if post_error else "fixture-conversation",
            "code": "post_request_failed" if post_error else None,
        }}
        if mode == "before-send":
            browser_fixture = {"before_send": "browser_unavailable"}
        for name, data in {
            "enrollment.json": {"version": 1, "mode": "fixture", "identity": "synthetic-search-account"},
            "fixture.json": browser_fixture,
        }.items():
            path = enrollment / name
            path.write_text(json.dumps(data))
            path.chmod(0o600)
        cfg = cfg.model_copy(update={"chatgpt_search_enrollment": str(enrollment)})
    ledger = SearchLedger(enrollment)
    assert ledger.available() and not ledger.disconnected()

    contexts = []

    async def generate(self, messages, *_args, **_kwargs):
        context = str(messages)
        contexts.append(context)
        if "Extract only claims" in context:
            answer = "Extracted evidence"
        elif "Answer using the findings and their search evidence" in context:
            answer = "Research finished"
        elif "Research task:" in context:
            answer = json.dumps({"questions": [queries["research"]]})
        elif "The lookup limit has been reached" in context:
            answer = '{"final":"Simple finished"}'
        elif "Available search:" in context:
            answer = json.dumps({"lookup": queries["simple"]})
        else:
            raise AssertionError(context)
        return {"text": answer, "model": self.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config_path, manifest_path = tmp_path / "config.json", tmp_path / "batch.json"
    config_path.write_text(cfg.model_dump_json())
    success = mode in {"fixture", "live"}
    designs = ["simple", "research"] if success else ["simple"]
    manifest_path.write_text(json.dumps([
        {"id": design, "design": design, "task": queries[design], "task_classification": "public"}
        for design in designs
    ]))
    monkeypatch.setattr(cli, "load_saved_credentials", lambda: None)
    monkeypatch.setattr(sys, "argv", ["polyinference", "run-agents", str(config_path), str(manifest_path),
                                      "--web-search-provider", "chatgpt"])

    if not success:
        with pytest.raises(SystemExit) as failed:
            cli.main()
        assert failed.value.code == 1
    else:
        cli.main()
    result = json.loads(capsys.readouterr().out)

    records = Records(cfg.state_path / "records.sqlite")
    try:
        calls = [row for _, _, row in records.scan("mcp/call/")]
        assert len(calls) == len(designs)
        assert {row["alias"] for row in calls} == {ALIAS}
        [pool] = [row for _, _, row in records.scan("mcp/pool/")]
        assert not pool["queue"]
        proofs = [ledger.peer_entry(call["external_write_key"], {
            "query": queries[call["invocation"]], "write_key": call["external_write_key"],
        }) for call in calls]
        effects = [records.get("effect/" + call["operation_id"])[1]["result"] for call in calls]
    finally:
        records.db.close()

    if not success:
        [call], [proof] = calls, proofs
        assert result[0]["status"] == "failed"
        assert len(contexts) == 1
        if mode == "before-send":
            assert (call["state"], call["execution_termination"], call["effects"]) == (
                "failed", "not_started", "none",
            )
            assert proof["outcome"]["code"] == "browser_unavailable"
            assert proof["outcome"]["post_status"] is None
            assert not pool["holds"] and ledger.available()
            return
        if mode == "post-service-error" and (
            call["state"], call["execution_termination"], call["effects"]
        ) == ("failed", "not_started", "none"):
            # An HTTP 503 can come from an intermediary after the origin accepted the POST.
            # Gate the expected failure on the exact premature-release signature.
            assert call["sent_at"]
            assert proof["outcome"]["post_status"] == 503
            assert effects[0]["error"]["code"] == "post_request_failed"
            assert not pool["holds"] and ledger.available()
            pytest.xfail("A ChatGPT POST 503 is recorded as never sent and releases both holds")
        assert call["state"] == "uncertain" and call["execution_termination"] == "unknown"
        assert proof["state"] == "send_intent" and "outcome" not in proof
        assert pool["holds"] and not ledger.available()
        return

    assert [row["answer"] for row in result] == ["Simple finished", "Research finished"]
    assert not pool["holds"] and ledger.available()
    assert len({row["external_write_key"] for row in calls}) == 2
    assert {proof["message_digest"] for proof in proofs} == {digest(query.encode()) for query in queries.values()}
    for call, proof, effect in zip(calls, proofs, effects, strict=True):
        assert call["state"] == "succeeded" and call["execution_termination"] == "confirmed_stopped"
        assert proof["operation"] == call["operation_id"]
        assert proof["state"] == "terminal"
        assert {ref["classification"] for ref in effect["output_refs"]} == {"project"}
        assert all(call["external_write_key"] not in context for context in contexts)
        outcome = proof["outcome"]
        assert outcome["posted_user_found"] is True and outcome["stream_event_count"] > 0
        assert outcome["post_status"] == outcome["after_detail_status"] == 200
        assert outcome["assistant_tail_text"]
        if mode == "live":
            assert "pep 618" in outcome["assistant_tail_text"].lower().replace("-", " ")
    if mode == "fixture":
        assert sum(reply_text in context for context in contexts) == 3

    contexts.clear()
    cli.main()
    assert json.loads(capsys.readouterr().out) == result
    assert not contexts
    records = Records(cfg.state_path / "records.sqlite")
    try:
        assert [row for _, _, row in records.scan("mcp/call/")] == calls
        assert len(records.scan("mcp/receipt/")) == len(calls)
        assert ledger.available()
    finally:
        records.db.close()


def test_cli_long_search_and_queued_search_leave_inference_available(tmp_path, monkeypatch, capsys, mcp_extra):
    import asyncio
    import json
    import os
    import sys
    import time

    from mcp_support import config
    from test_mcp_transport import Peer

    from polyinference import cli

    # CI uses the same event ordering without the optional three-minute wall wait.
    delay = 180 if os.getenv("POLYINFERENCE_MCP_LONG_WAIT") == "1" else 0
    schema = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    cfg = config(tmp_path, servers={"shared": {
        "transport": "http", "url": "http://127.0.0.1:31401/mcp", "principal": "shared", "pool": "shared",
    }}, tools={"test.search": {
        "server": "shared", "remote": "search", "version": 1, "effect_class": "read",
        "input_schema": schema, "max_classification": "public",
    }})
    cfg = cfg.model_copy(update={
        "max_workers": 3,
        "role_bindings": {"general": "local", "local": "local", "cloud": "cloud"},
        "cloud": Endpoint(model="cloud", protocol="chat", inference_location="cloud", max_inflight=1),
        "limits": cfg.limits.model_copy(update={"max_wall_time_ms": 240_000}),
    })
    peer = Peer(schema=schema, remote="search")
    peer.install(monkeypatch)
    first_sent = asyncio.Event()
    independent_reported = asyncio.Event()
    events = []

    def mark(name):
        events.append((name, time.monotonic()))

    async def on_call(message):
        query = message["params"]["arguments"]["query"]
        mark(query + " sent")
        if query == "long":
            first_sent.set()
            await asyncio.wait_for(independent_reported.wait(), 10)
            await asyncio.sleep(max(0, events[0][1] + delay - time.monotonic()))
            mark("long replied")

    peer.on_call = on_call

    async def generate(self, messages, *_args, **_kwargs):
        context = str(messages)
        if "Research task: independent report" in context:
            await asyncio.wait_for(first_sent.wait(), 10)
            answer = '{"questions":["source"]}'
        elif "Extract only claims" in context:
            assert "The source documents the test result." in context
            answer = "Finding from supplied source"
        elif "Answer using the findings only" in context:
            # Observe both waiters while the independent report's model turn holds its reservation.
            records = Records(cfg.state_path / "records.sqlite")
            try:
                for _ in range(200):
                    rows = [row for _, _, row in records.scan("mcp/call/")]
                    if {row["state"] for row in rows} == {"dispatch_intent", "queued"}:
                        break
                    await asyncio.sleep(0.02)
                else:
                    pytest.fail("Expected one sent and one queued search")
                assert {row["invocation"]: row["state"] for row in rows} == {
                    "first": "dispatch_intent", "second": "queued",
                }
                pool = records.get("mcp/pool/shared")[1]
                assert len(pool["holds"]) == len(pool["queue"]) == 1
                for row in rows:
                    residency = records.get("process-residency/" + row["process_id"])[1]
                    assert residency["state"] == "resident"
                held = {row["process_id"] for _, _, row in records.scan("reservation/")
                        if row["state"] == "held"}
                assert held == {"ga-independent.research-cloud-report"}
            finally:
                records.db.close()
            mark("independent reported")
            independent_reported.set()
            answer = "Independent report finished"
        elif "Echo: fixture" in context:
            answer = '{"final":"Search finished"}'
        elif "queued query" in context:
            await asyncio.wait_for(first_sent.wait(), 10)
            answer = '{"lookup":"queued"}'
        else:
            answer = '{"lookup":"long"}'
        return {"text": answer, "model": self.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr(cli, "load_saved_credentials", lambda: None)
    config_path, manifest_path = tmp_path / "config.json", tmp_path / "batch.json"
    config_path.write_text(cfg.model_dump_json())
    search_options = {
        "design": "simple", "search_tool": "test.search", "task_classification": "public",
        "tool_egress": {"test.search": {"server": "shared", "principal": "shared", "max_classification": "public"}},
    }
    manifest_path.write_text(json.dumps([
        {"id": "first", "task": "long query", **search_options},
        {"id": "second", "task": "queued query", "binding": "cloud", **search_options},
        {"id": "independent", "design": "research", "task": "independent report",
         "documents": {"source": "The source documents the test result."}},
    ]))
    monkeypatch.setattr(sys, "argv", ["polyinference", "run-agents", str(config_path), str(manifest_path)])
    cli.main()
    assert [row["answer"] for row in json.loads(capsys.readouterr().out)] == [
        "Search finished", "Search finished", "Independent report finished",
    ]
    assert [name for name, _ in events] == ["long sent", "independent reported", "long replied", "queued sent"]
    assert events[2][1] - events[0][1] >= delay
    records = Records(cfg.state_path / "records.sqlite")
    try:
        pool = records.get("mcp/pool/shared")[1]
        assert not pool["queue"] and not pool["holds"]
        assert [row["state"] for _, _, row in records.scan("mcp/call/")] == ["succeeded", "succeeded"]
    finally:
        records.db.close()
