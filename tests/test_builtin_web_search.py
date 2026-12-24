"""The November 19 anonymous Exa descriptor and abbreviated public PEP 618 reply."""

import asyncio
import copy
import json
import sys
from contextlib import contextmanager
from datetime import timedelta
from types import SimpleNamespace

import httpx
import pytest
from mcp_support import config, process
from test_mcp_transport import Peer

from polyinference import builtin_web_search as search
from polyinference.mcp_contracts import EXCERPT_BYTES
from polyinference.primitives import canonical, digest, now
from polyinference.runtime.kernel import KernelRuntime

REPLY = ("Title: PEP 618 – Add Optional Length-Checking To zip | peps.python.org\n"
         "URL: https://peps.python.org/pep-0618/\nPublished: N/A\nAuthor: N/A\nHighlights:\n"
         "# PEP 618 – Add Optional Length-Checking To zip")


def search_peer():
    definition = search.with_search_catalog(None).tools[search.ALIAS]
    peer = Peer(schema=copy.deepcopy(definition.input_schema), remote=definition.remote)
    peer.reply = {"content": [{"type": "text", "text": REPLY}]}
    return peer


def test_parser_preserves_rank_and_byte_budget():
    blocks = [REPLY.replace("0618/", "0618/#abstract"), REPLY,
              "Title: No passage\r\nURL: https://example.org/?q=one#frag"]
    for url in ["ftp://example.org", "https://user@example.org", "https://example.org:abc",
                "https://example.org/a b", "https://example.org/" + "a" * EXCERPT_BYTES]:
        blocks.append(f"Title: Invalid\nURL: {url}\nHighlights: ignored")
    for i in range(8):
        blocks.append(f"Title: {'長' * 300}\nURL: https://example.org/{i}\nHighlights: {'🌳' * 1000}")
    structured = search.normalize(blocks)
    hits = structured["results"]
    assert len(hits) == 5 and len(canonical(structured)) <= EXCERPT_BYTES
    assert [h["url"] for h in hits[:2]] == ["https://peps.python.org/pep-0618/", "https://example.org/?q=one"]
    assert hits[1]["snippet"] == "" and hits[-1]["title"] == "長" * 200
    assert all(len(h["snippet"]) <= 700 for h in hits)
    with pytest.raises(ValueError, match="search_result_invalid"):
        search.normalize(["unrecognized"])


def test_profile_resolution_preserves_operator_authority(tmp_path):
    from polyinference.general_agents.os_v1 import _automatic_search
    from polyinference.mcp_contracts import MCPConfig

    cfg = config(tmp_path, enable=False)
    assert "builtin_web_search" not in cfg.model_dump(mode="json")
    for design, label, supplied, selected in [("simple", "project", False, None), ("writer", "public", False, None),
        ("simple", "public", False, "operator.search"), ("simple", "public", True, None)]:
        assert not _automatic_search(cfg, design, label, supplied, selected, {})
    disabled = cfg.model_copy(update={"builtin_web_search": False})
    assert not _automatic_search(disabled, "simple", "public", False, None, {})
    with pytest.raises(ValueError, match="explicit"):
        _automatic_search(cfg, "simple", "public", False, None, search.public_search_egress())
    catalog = search.with_search_catalog(None)
    custom = cfg.model_copy(update={"mcp": catalog})
    assert not _automatic_search(custom, "simple", "public", False, None, {})
    with pytest.raises(ValueError, match="conflicts"):
        KernelRuntime(custom.model_copy(update={"builtin_web_search": True}))
    server = catalog.servers[search.SERVER].model_copy(update={"url": "https://example.org", "capacity": 2})
    with pytest.raises(ValueError, match="same capacity"):
        search.with_search_catalog(MCPConfig(servers={"custom": server}))


async def test_chatgpt_setup_prepares_cli_profile_off_the_event_loop(tmp_path, monkeypatch):
    from polyinference.chatgpt_search import browser, operator
    from polyinference.chatgpt_search.ledger import SearchLedger

    enrollment = tmp_path / "enrollment"
    cfg = config(tmp_path, enable=False).model_copy(update={"chatgpt_search_enrollment": str(enrollment)})
    launches = []
    probes = []

    def prepare_profile(directory):
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()
        launches.append(directory)
        directory.mkdir(mode=0o700, exist_ok=True)
        path = directory / "enrollment.json"
        if not path.exists():
            path.write_text(json.dumps({"version": 1, "mode": "browser", "identity": "browser-session",
                                        "browser_profile": "chrome"}))
            path.chmod(0o600)

    def check_session(directory):
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()
        probes.append(directory)
        if len(launches) == 1:
            raise browser.BeforeSend("no_access_token")

    monkeypatch.setattr(operator, "setup_browser", prepare_profile)
    monkeypatch.setattr(operator, "check_browser_session", check_session)
    monkeypatch.setattr(browser, "browser_directory", lambda: enrollment)
    assert await operator.operate(cfg, "status") == {"state": "login_required"}
    assert launches == probes == []
    details = {"mode": "browser", "account_occupied": False}
    failed = {"state": "login_required", "code": "no_access_token", **details}
    assert await operator.operate(cfg, "setup") == failed
    assert await operator.operate(cfg, "status") == failed
    assert launches == [enrollment]
    ready = {"state": "ready", **details}
    assert await operator.operate(cfg, "setup") == ready
    assert await operator.operate(cfg, "status") == ready
    assert launches == [enrollment] * 2 and probes == [enrollment] * 4

    ledger = SearchLedger(enrollment)
    with ledger.connection(write=True) as db:
        db.execute("INSERT INTO owner VALUES (1, 'test-owner')")
    for action in ("setup", "status"):
        assert await operator.operate(cfg, action) == {
            "state": "busy", "mode": "browser", "account_occupied": True,
        }
    ledger.disconnect()
    assert (await operator.operate(cfg, "setup"))["state"] == "disconnected"
    assert launches == [enrollment] * 2 and probes == [enrollment] * 4


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux Chrome setup")
def test_linux_setup_opens_regular_chrome_and_records_cli_profile(tmp_path, monkeypatch):
    from polyinference.chatgpt_search import SERVER, browser, install

    directory = tmp_path / "chatgpt-search"
    chrome = "/usr/bin/google-chrome-stable"
    launches = []
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setenv("XAUTHORITY", "/fixture/Xauthority")
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/fixture/bus")
    monkeypatch.setenv("UNRELATED_CREDENTIAL", "fixture")
    monkeypatch.setattr(browser, "browser_directory", lambda: directory)
    monkeypatch.setattr(browser.shutil, "which", lambda name: chrome if name == "google-chrome-stable" else None)
    monkeypatch.setattr(browser.subprocess, "run", lambda argv, **_kwargs: launches.append(argv))

    assert browser.setup_browser(directory) is True
    assert launches == [[chrome, f"--user-data-dir={directory / 'chrome'}", "--no-first-run",
                         "--no-default-browser-check", "--new-window", "https://chatgpt.com/auth/login"]]
    assert json.loads((directory / "enrollment.json").read_text()) == {
        "version": 1, "mode": "browser", "browser_profile": "chrome", "identity": "browser-session"}

    runtime = SimpleNamespace(mcp_catalog=None, register_mcp_write=lambda *args, **kwargs: None)
    install(runtime, directory)
    forwarded = runtime.mcp_catalog.servers[SERVER].env_from
    assert forwarded["DBUS_SESSION_BUS_ADDRESS"] == "DBUS_SESSION_BUS_ADDRESS"
    assert forwarded["XAUTHORITY"] == "XAUTHORITY"
    assert "UNRELATED_CREDENTIAL" not in forwarded

    popups = []
    monkeypatch.setattr(browser.subprocess, "Popen", lambda argv, **kwargs: popups.append((argv, kwargs)))
    assert browser.open_login_page(directory) is True
    [(argv, options)] = popups
    assert argv == launches[0]
    assert options["cwd"] == directory and options["start_new_session"] is True
    assert options["env"]["DBUS_SESSION_BUS_ADDRESS"] == "unix:path=/fixture/bus"
    assert "HOME" not in options["env"] and "UNRELATED_CREDENTIAL" not in options["env"]

    monkeypatch.delenv("DISPLAY")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    assert browser.open_login_page(directory) is False
    assert len(popups) == 1


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux Chrome profile")
def test_browser_turn_passes_the_exact_prompt_to_the_cli_request(monkeypatch):
    from polyinference.chatgpt_search import browser

    calls = []
    handle = SimpleNamespace(evaluate=lambda script: {"ok": True} if "submit()" in script else None)
    page = SimpleNamespace(evaluate_handle=lambda script, arguments: calls.append((script, arguments)) or handle)
    turn = browser.BrowserTurn(page, "search Waterloo weather")
    assert turn.prepare() is None
    assert turn.submit_and_observe() == {"ok": True}
    assert calls[0][1]["message"] == "search Waterloo weather"
    assert calls[0][1] == {"message": "search Waterloo weather", "timezone": "America/Toronto",
                            "timezoneOffsetMin": 300, "requestDelayMs": 1500, "model": "gpt-6-2-instant"}
    assert "backend-api/sentinel/chat-requirements/prepare" in calls[0][0]
    assert "backend-api/sentinel/chat-requirements/finalize" in calls[0][0]
    assert "OpenAI-Sentinel-Chat-Requirements-Token" in calls[0][0]
    assert "OpenAI-Sentinel-Proof-Token" in calls[0][0]
    assert "OAI-Telemetry" in calls[0][0]
    assert "backend-api/conversation" in calls[0][0]
    assert "posted_user_found" in calls[0][0]


@pytest.mark.skipif(sys.platform == "win32", reason="private browser enrollment permissions")
@pytest.mark.parametrize(("setup_elapsed", "missing_session"), [(0, False), (3660, False), (7240, False), (0, True)])
def test_chatgpt_peer_sends_the_exact_prompt_without_a_second_approval(
    tmp_path, monkeypatch, setup_elapsed, missing_session
):
    from polyinference.chatgpt_search import __main__ as peer
    from polyinference.chatgpt_search import browser
    from polyinference.chatgpt_search.ledger import SearchLedger
    from polyinference.chatgpt_search.protocol import prompt
    from polyinference.runtime import mcp_deadline

    directory = tmp_path / "private"
    directory.mkdir(mode=0o700)
    enrollment = directory / "enrollment.json"
    enrollment.write_text(json.dumps({"version": 1, "mode": "browser", "identity": "browser-session",
                                     "browser_profile": "chrome"}))
    enrollment.chmod(0o600)
    monkeypatch.setattr(browser, "browser_directory", lambda: directory)
    elapsed = 0
    monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: elapsed * 1_000_000_000)
    ledger = SearchLedger(directory)
    arguments = {"query": "Waterloo weather", "write_key": "a" * 64}
    broker = SimpleNamespace(namespace="test-journal", generation="test-coordinator")
    row = {"external_write_key": arguments["write_key"], "operation_id": "test-operation",
           "intent_fingerprint": "test-intent", "owner_generation": 1,
           "cutoff": (now() + timedelta(hours=2)).isoformat(), "principal": ledger.principal}
    assert ledger.claim(broker, row, arguments)
    calls = []

    @contextmanager
    def local_turn(_ledger, message, deadline):
        nonlocal elapsed
        calls.append(("open", message))
        assert deadline.fields() == mcp_deadline.MCPDeadline.load(
            ledger.peer_entry(arguments["write_key"], arguments)).fields()
        elapsed = setup_elapsed

        def prepare():
            assert ledger.peer_entry(arguments["write_key"], arguments)["state"] == "prepared"
            if missing_session:
                return {**ledger._empty_result("no_access_token"), "session_status": 200}

        def submit():
            assert setup_elapsed < 7200 and not missing_session
            assert ledger.peer_entry(arguments["write_key"], arguments)["state"] == "send_intent"
            return {"session_status": 200, "access_token_source": "session", "models_status": 200,
                    "model": "gpt-6", "prepare_status": 200, "finalize_status": 200,
                    "proof_token_present": True, "chat_requirements_token_present": True,
                    "post_status": 200, "stream_event_count": 79,
                    "after_detail_status": 200, "posted_user_found": True,
                    "assistant_tail_text": "Synthetic forecast", "conversation_id": "fixture-conversation",
                    "code": None}

        try:
            yield SimpleNamespace(prepare=prepare, submit_and_observe=submit)
        finally:
            calls.append(("close", message))

    monkeypatch.setattr(browser, "open_turn", local_turn)
    monkeypatch.setattr(browser, "open_login_page", lambda path: calls.append(("login", path)))
    outcome = peer.search(directory, arguments)
    assert peer.search(directory, arguments) == outcome
    expected_prompt = prompt(arguments["query"])
    assert calls == [("open", expected_prompt), ("close", expected_prompt)] + (
        [("login", directory)] if missing_session else [])
    if setup_elapsed >= 7200:
        assert outcome["ok"] is False and outcome["code"] == "deadline"
        assert ledger.verify_reply(row, {"text": [], "structured": outcome})["effects"] == "none"
    elif missing_session:
        assert outcome["ok"] is False and outcome["code"] == "no_access_token" and outcome["post_status"] is None
        assert ledger.verify_reply(row, {"text": [], "structured": outcome})["effects"] == "none"
    else:
        assert outcome["ok"] is True
        assert outcome["assistant_tail_text"] == "Synthetic forecast"
    ledger.settled(row)
    assert ledger.available()


@pytest.mark.parametrize("winner", ["recovery", "submission", "disconnect", "expired", "commit-error"])
def test_search_preparation_fences_late_workers(tmp_path, monkeypatch, winner):
    from polyinference.chatgpt_search import __main__ as peer
    from polyinference.chatgpt_search import browser
    from polyinference.chatgpt_search.ledger import SearchLedger
    from polyinference.runtime import mcp_deadline

    directory = tmp_path / "private"
    directory.mkdir(mode=0o700)
    enrollment = directory / "enrollment.json"
    enrollment.write_text(json.dumps({"version": 1, "mode": "fixture", "identity": "test"}))
    enrollment.chmod(0o600)
    ledger = SearchLedger(directory)
    key = "b" * 64
    args = {"query": "weather", "write_key": key}
    row = {"external_write_key": key, "operation_id": "op", "intent_fingerprint": "intent",
           "owner_generation": 1, "cutoff": (now() + timedelta(hours=1)).isoformat(),
           "principal": ledger.principal, "state": "uncertain"}
    assert ledger.claim(SimpleNamespace(namespace="one", generation=1), row, args)
    prepared = ledger.peer_entry(key, args)
    evidence = {"lookup": "local_terminal_receipt"}
    assert ledger.verify_evidence({**row, "owner_generation": 2}, evidence) is None
    assert ledger.peer_entry(key, args) == prepared
    submitted = []

    @contextmanager
    def delayed(*_):
        def prepare():
            if winner == "recovery":
                assert ledger.verify_evidence(row, evidence)["effects"] == "none"
                ledger.settled(row)
                other = "c" * 64
                assert ledger.claim(SimpleNamespace(namespace="two", generation=1),
                                    {**row, "external_write_key": other}, {**args, "write_key": other})
            elif winner == "disconnect":
                ledger.disconnect()
            elif winner == "expired":
                monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: prepared["monotonic_cutoff_ns"])
            elif winner == "commit-error":
                put = SearchLedger._put

                def fail_commit(db, key, entry):
                    put(db, key, entry)
                    if entry["state"] == "send_intent":
                        raise OSError("private setup error")

                monkeypatch.setattr(SearchLedger, "_put", staticmethod(fail_commit))

        def submit():
            submitted.append(key)
            assert ledger.verify_evidence(row, evidence) is None
            raise OSError("private reply error")

        yield SimpleNamespace(prepare=prepare, submit_and_observe=submit)

    monkeypatch.setattr(browser, "open_turn", delayed)
    outcome = peer.search(directory, args)
    assert submitted == ([key] if winner == "submission" else [])
    assert "private" not in json.dumps(outcome)
    assert peer.search(directory, args) == outcome
    assert submitted == ([key] if winner == "submission" else [])
    if winner == "submission":
        assert outcome["code"] == "send_unresolved"
        assert ledger.peer_entry(key, args)["state"] == "send_intent"
        assert not ledger.available()
    else:
        assert outcome["code"] == {"disconnect": "login_required", "expired": "deadline"}.get(
            winner, "browser_unavailable")
        assert ledger.verify_reply(row, {"text": [], "structured": outcome})["effects"] == "none"
        ledger.settled(row)
        assert ledger.available() is (winner != "recovery")


async def test_sdk_search_receipt_replay_and_grants(tmp_path, monkeypatch, mcp_extra):
    cfg = config(tmp_path, enable=False).model_copy(update={"builtin_web_search": True})
    peer = search_peer()
    peer.install(monkeypatch)
    for replay in (False, True):
        runtime = KernelRuntime(cfg)
        try:
            await runtime.open()
            if not replay:
                process(runtime, "demo", [search.ALIAS])
            tools = runtime.bind_tools("demo", "sample", classification="public", tool_egress=search.public_search_egress())
            descriptor, = await tools.list()
            assert descriptor["input_schema"] == search.PUBLIC_SCHEMA
            assert not peer.requests
            arguments = {"query": "字" * 500}
            obs = await tools.call(search.ALIAS, arguments, step="lookup")
            obs.raise_for_failure()
            assert obs.structured == search.normalize([REPLY])
            receipt = runtime.records.get(obs.receipt_ref.replace("result/", "effect/"))[1]["result"]
            assert receipt["extensions"]["mcp/raw_reply"]["classification"] == "public"
            assert (await tools.call(search.ALIAS, arguments, step="lookup")).receipt_ref == obs.receipt_ref
            with pytest.raises(ValueError, match="changed intent"):
                await tools.call(search.ALIAS, {"query": "changed"}, step="lookup")
            if replay:
                assert not peer.requests
                continue
            calls = [req for req in peer.requests if req.method == "POST" and json.loads(req.content)["method"] == "tools/call"]
            call, = calls
            assert json.loads(call.content)["params"]["arguments"] == search.wire_arguments(arguments)
            row = runtime.records.get("mcp/call/" + obs.operation_id)[1]
            assert row["outbound_fingerprint"] == digest(call.content)
            for i, bad in enumerate([{"query": " \t"}, {"query": "字" * 501}, {"query": "x", "objective": "y"}]):
                failed = await tools.call(search.ALIAS, bad, step=f"bad-{i}")
                assert failed.state == "denied"
            for pid, capabilities, label, grant in [
                ("ungranted", [], "public", {}),
                ("restricted", [search.ALIAS], "restricted", search.public_search_egress()),
                ("missing", [search.ALIAS], "public", {}),
                ("wrong", [search.ALIAS], "public", {search.ALIAS: dict(server=search.SERVER, principal="other",
                                                                       max_classification="public")}),
            ]:
                process(runtime, pid, capabilities)
                bound = runtime.bind_tools(pid, pid, classification=label, tool_egress=grant)
                assert (await bound.call(search.ALIAS, arguments, step="blocked")).state == "denied"
            assert peer.methods().count("tools/call") == 1
        finally:
            await runtime.close()
        peer.requests.clear()


@pytest.mark.parametrize("mode", ["description", "required", "dialect", "output", "malformed", "widget", "quota", "lost"])
async def test_search_failure_certainty(tmp_path, monkeypatch, mcp_extra, mode):
    peer = search_peer()
    drift = mode in {"description", "required", "dialect", "output"}
    if mode == "description":
        peer.schema["description"] = "changed"
    elif mode == "required":
        peer.schema["required"] = ["query"]
    elif mode == "dialect":
        peer.schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    elif mode == "output":
        from test_mcp_transport import json_reply

        async def list_changed(msg):
            tool = {"name": peer.remote, "inputSchema": peer.schema, "outputSchema": {"type": "object"}}
            return json_reply({"jsonrpc": "2.0", "id": msg["id"], "result": {"tools": [tool]}})
        peer.on_list = list_changed
    elif mode == "malformed":
        peer.reply["content"][0]["text"] = "new format"
    elif mode == "widget":
        peer.reply["content"] = [{"type": "widget", "private": "discard me"}]
    elif mode == "quota":
        peer.reply.update(isError=True)
    else:
        async def lose(_):
            raise httpx.ReadError("lost reply")
        peer.on_call = lose
    peer.install(monkeypatch)
    runtime = KernelRuntime(config(tmp_path).model_copy(update={"builtin_web_search": True}))
    try:
        await runtime.open()
        process(runtime, "demo", [search.ALIAS])
        tools = runtime.bind_tools("demo", "demo", classification="public", tool_egress=search.public_search_egress())
        obs = await tools.call(search.ALIAS, {"query": "public"}, step="lookup")
        expected = {"drift": ("denied", "catalog_pin_mismatch"), "malformed": ("failed", "search_result_invalid"),
                    "widget": ("failed", "search_result_invalid"),
                    "quota": ("failed", "remote_tool_error"), "lost": ("uncertain", "reply_unresolved")}
        assert (obs.state, obs.error_code) == expected["drift" if drift else mode]
        assert peer.methods().count("tools/call") == int(not drift)
        assert bool(runtime.records.get("mcp/pool/exa-public")[1]["holds"]) == (mode == "lost")
        if mode == "malformed":
            assert obs.artifact_refs and obs.observation is None
        if mode == "widget":
            assert not obs.artifact_refs and obs.observation is None
            assert "discard me" not in obs.model_dump_json()
    finally:
        await runtime.close()


async def test_existing_state_rejects_new_search_authority_and_adapter_drift(tmp_path, monkeypatch, mcp_extra):
    from polyinference.ports import RecordConflict

    peer = search_peer()
    peer.install(monkeypatch)
    original = config(tmp_path, enable=False)
    runtime = KernelRuntime(original)
    try:
        await runtime.open()
    finally:
        await runtime.close()
    runtime = KernelRuntime(original.model_copy(update={"builtin_web_search": True}))
    try:
        with pytest.raises(RuntimeError, match="Configuration changed"):
            await runtime.open()
        assert runtime.records.get("runtime/mcp") is None
    finally:
        await runtime.close()
    enabled = config(tmp_path / "new").model_copy(update={"builtin_web_search": True})
    runtime = KernelRuntime(enabled)
    try:
        await runtime.open()
        pin = runtime.records.get("runtime/mcp")
    finally:
        await runtime.close()
    monkeypatch.setattr(search, "adapter_pin", lambda *_: digest(b"changed"))
    runtime = KernelRuntime(enabled)
    try:
        with pytest.raises(RecordConflict):
            await runtime.open()
        assert runtime.records.get("runtime/mcp") == pin
        assert not peer.requests
    finally:
        await runtime.close()
