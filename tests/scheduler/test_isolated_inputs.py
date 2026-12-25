"""Managed input revisions, lookup roles and classification at the provider boundary."""

import asyncio
import json
import re
import threading
from collections import Counter
from contextlib import ExitStack, closing
from datetime import timedelta

import httpx
import pytest
from test_builtin_web_search import search_peer
from test_workspace import answer, body, wait_for
from test_workspace import settings as settings
from test_workspace_resilience import shift_clock

from polyinference.primitives import digest, now
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler.batch import open_managed_batch, preview_managed_batch
from polyinference.scheduler.routing import RoutingConfig
from polyinference.ui_workspace import Workspace
from polyinference.ui_workspace_store import WorkspaceRequestError


def _lookup_config(settings, destinations, *, cloud_only=False):
    return RoutingConfig.model_validate({
        **settings.model_dump(), "builtin_web_search": True, "web_search_provider": "exa",
        "data_policy": {"policy_ref": "grant/run", "maximum_classification": "project",
                        "allowed_inference_locations": ["cloud"] if cloud_only else ["local", "cloud"],
                        "allowed_destination_classes": destinations},
        "routes": {"studio": {"endpoint": {"model": "desk", "inference_location": "local",
                                           "base_url": "https://desk.invalid"},
                              "account": "desk", "pool": "desk"}},
        "accounts": {"desk": {}},
    })


@pytest.mark.parametrize("design,search,selection,lookup_role", [
    ("research", False, "auto", "route-studio"),
    ("research", True, "exact", "route-studio"),
    ("simple", False, "cloud", "cloud"),
    ("simple", True, "studio", "route-studio"),
    ("simple", False, "legacy", "local"),
])
async def test_batch_lookup_uses_permitted_role(settings, monkeypatch, mcp_extra, design, search, selection, lookup_role):
    destinations = ["cloud", "studio"] if design == "research" or selection == "studio" else ["cloud"]
    if selection == "legacy":
        destinations.append("local")
    config = _lookup_config(settings, destinations, cloud_only=destinations == ["cloud"])
    row = {"id": "notes", "design": design, "task": "Which PEP?"}
    if search:
        row["task_classification"] = "public"
    else:
        row["documents"] = {"notes.txt": "PEP 618"}
    if design == "research":
        if selection == "exact":
            row["role_selections"] = {"local": {"mode": "exact", "model": "desk"}}
        replies = ['{"questions":["PEP"]}', "PEP 618", "618"]
        expected = ["far", "desk", "far"]
    else:
        row["binding"] = "cloud" if selection == "legacy" else selection
        replies = ['{"lookup":"PEP"}', '{"final":"618"}']
        expected = ["desk" if selection == "studio" else "far"] * 2
    peer = search_peer()
    peer.install(monkeypatch)
    sent = []

    async def generate(client, messages, *_args, **_kwargs):
        if sent:
            assert "618" in str(messages)
        sent.append(client.endpoint.model)
        return {"text": replies[len(sent) - 1], "model": client.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    assert preview_managed_batch(config, [row])[0]["status"] == "eligible"
    assert not sent and not peer.requests
    for _ in range(2):
        async with open_managed_batch(config, [row]) as batch:
            result, = await asyncio.wait_for(batch.wait(), 5)
            assert result["status"] == "completed" and result["answer"] == "618"
            step = "evidence-0" if design == "research" else "lookup-0"
            spec = batch.records.get(f"process-spec/ga-notes.{design}-tool-{step}")[1]
            assert spec["role"] == lookup_role
            assert batch.runtime.config.role_bindings[lookup_role] in destinations
            assert len(batch.records.scan("scheduler/routing/attempt/")) == len(expected)
    assert sent == expected
    assert peer.methods().count("tools/call") == int(search)


async def test_batch_lookup_named_alias_survives_live_correction_and_reopen(settings, monkeypatch, mcp_extra):
    # The host installs the named route at startup. A live addition and
    # correction must also recognize it without a spare general role.
    settings = settings.model_copy(update={"role_bindings": {"local": "local", "cloud": "cloud"}})
    config = _lookup_config(settings, ["cloud", "studio"])
    seed = {"id": "first", "design": "simple", "binding": "cloud", "task": "First", "documents": {}}
    live = {"id": "next", "design": "simple", "binding": "studio", "task": "Draft",
            "documents": {"note.txt": "PEP 618"}, "depends_on": ["first"]}
    calls = []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            return answer(client, "first answer")
        assert "Which PEP?" in str(messages) and "Draft" not in str(messages)
        if "PEP 618" not in str(messages):
            return {"text": '{"lookup":"PEP"}', "model": client.endpoint.model}
        return answer(client, "618")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    assert preview_managed_batch(config, [seed, live])[1]["status"] == "eligible"
    for fresh in (True, False):
        async with open_managed_batch(config, [seed], allow_add=1) as batch:
            if fresh:
                batch.submit(live)
                batch.correct("next", expected_revision=1, task="Which PEP?")
            results = await asyncio.wait_for(batch.wait(), 5)
            assert [r["answer"] for r in results] == ["first answer", "618"]
            assert batch.records.get("process-spec/ga-next.simple-tool-lookup-0")[1]["role"] == "route-studio"
    assert calls == ["far", "desk", "desk"]


@pytest.mark.parametrize("blocked", ["pin", "simulation", "provider", "role"])
async def test_batch_lookup_rejects_impossible_research_before_planning(settings, monkeypatch, blocked):
    def unexpected(*args, **kwargs):
        pytest.fail("An impossible extraction must not spend a planning call")

    monkeypatch.setattr(HTTPInference, "generate", unexpected)
    simulated = blocked == "simulation"
    location = "cloud" if simulated else "local"
    roles = dict(settings.role_bindings)
    if blocked == "role":
        roles[""] = "studio"
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "role_bindings": roles,
        "local": {**settings.local.model_dump(), "inference_location": location},
        "data_policy": {"policy_ref": "grant/run", "maximum_classification": "project",
                        "allowed_inference_locations": ["local", "cloud"],
                        "allowed_destination_classes": ["cloud", "studio"]},
        "routes": {"studio": {"endpoint": {"model": "desk", "inference_location": location,
                                           "base_url": "https://desk.invalid",
                                           "protocol": "codex_proxy" if blocked == "provider" else "chat"},
                              "account": "desk", "pool": "desk"}},
        "accounts": {"desk": {}},
    })
    row = {"id": "notes", "design": "research", "task": "Which PEP?", "documents": {"notes.txt": "PEP 618"}}
    if blocked == "pin":
        row["role_selections"] = {"local": {"mode": "exact", "model": "near"}}
    assert preview_managed_batch(config, [row], simulated_local=simulated)[0]["status"] == "rejected"
    async with open_managed_batch(config, [row], simulated_local=simulated) as batch:
        result, = await asyncio.wait_for(batch.wait(), 5)
        assert result["status"] == "rejected"
        assert not batch.records.scan("process/") and not batch.records.scan("scheduler/routing/attempt/")


@pytest.mark.parametrize("binding,search,destinations,cloud_only,expected", [
    ("auto", False, ["local", "cloud"], True, "cloud"),
    ("studio", True, ["cloud", "studio"], False, "studio"),
    ("cloud", False, ["local", "cloud"], False, "local"),
])
def test_workspace_simple_lookup_role(settings, monkeypatch, mcp_extra, binding, search, destinations,
                                      cloud_only, expected):
    config = _lookup_config(settings, destinations, cloud_only=cloud_only)
    peer = search_peer()
    peer.install(monkeypatch)
    calls = []

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            return {"text": '{"lookup":"PEP"}', "model": client.endpoint.model}
        assert "PEP 618" in str(messages)
        return answer(client, "618")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(config)) as ws:
        request = body(ws, "Which PEP?", binding=binding)
        if search:
            request["public_search"] = True
        else:
            request["documents"] = {"notes.txt": "PEP 618"}
        preview = ws.host.call(ws.host.check, request)
        assert [r["id"] for r in preview["routes"] if r["eligible"]] == [
            "cloud" if binding == "auto" else binding]
        assert not calls and not peer.requests
        key = ws.start(request)["id"]
        wait_for(lambda: ws.chat(key)[0]["status"] in {"completed", "failed"})
        assert ws.chat(key)[0]["answer"] == "618"
        lookup, = (p for p in ws.inspect(key)["processes"] if p["step"] == "lookup-0")
        assert lookup["binding"] == expected and lookup["model"] is None
    with closing(Workspace(config)) as restored:
        assert restored.chat(key)[0]["answer"] == "618"
    assert calls == ["desk" if binding == "studio" else "far"] * 2
    assert peer.methods().count("tools/call") == int(search)


@pytest.mark.parametrize("separate_roots", [False, True])
def test_reusing_a_document_mapping_preserves_each_accepted_input(settings, monkeypatch, tmp_path, separate_roots):
    both_ready = threading.Barrier(2, timeout=8)

    async def generate(client, messages, *_args, **_kwargs):
        if "stock.txt" not in str(messages):
            await asyncio.to_thread(both_ready.wait)
            return {"text": '{"lookup":"stock"}', "model": client.endpoint.model}
        stock, = re.findall("stock (amber|birch)", str(messages))
        return answer(client, stock)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    settings = settings.model_copy(update={
        "max_workers": 2, "local": settings.local.model_copy(update={"max_inflight": 2}),
    })
    with ExitStack() as stack:
        left = stack.enter_context(closing(Workspace(settings)))
        right = left
        if separate_roots:
            other = settings.model_copy(update={"state_directory": str(tmp_path / "second-state")})
            right = stack.enter_context(closing(Workspace(other)))
            assert left.host.store.root_id != right.host.store.root_id
        release = (now() + timedelta(minutes=1)).isoformat()
        documents = {"stock.txt": "stock amber"}
        first = left.start(dict(body(left, "Which stock?", release_at=release), documents=documents))["id"]
        documents["stock.txt"] = "stock birch"
        request = dict(body(right, "Which stock?", release_at=release), documents=documents)
        if separate_roots:
            request["id"] = first  # Independent roots may also reuse the same invocation ID.
        second = right.start(request)["id"]
        shift_clock(monkeypatch, minutes=2)
        for ws in {left, right}:
            ws.host.call(ws.host._pump)
        wait_for(lambda: left.chat(first)[0]["answer"] and right.chat(second)[0]["answer"])
        assert [left.chat(first)[0]["answer"], right.chat(second)[0]["answer"]] == ["amber", "birch"]


def test_workspace_selector_keeps_the_revision_accepted_before_catalog_refresh(settings, monkeypatch):
    async def generate(client, *_args, **_kwargs):
        return answer(client, "done")

    seen = {}

    async def adapter(io):
        seen[io.invocation_id] = io.workspace_input["source"]["revision"]
        return await io.shared_host.invoke(io)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    pin = {"label": "Inventory", "source": {"revision": "stock-a"}}
    inputs = {"simple": ("required", {"inventory": pin})}
    with closing(Workspace(settings, adapters={"simple": adapter}, workspace_inputs=inputs)) as ws:
        release = (now() + timedelta(minutes=1)).isoformat()
        first = ws.start(dict(body(ws, "Summarize", release_at=release), workspace_ref="inventory"))["id"]
        pin["source"]["revision"] = "stock-b"
        second = ws.start(dict(body(ws, "Summarize", release_at=release), workspace_ref="inventory"))["id"]
        shift_clock(monkeypatch, minutes=2)
        ws.host.call(ws.host._pump)
        wait_for(lambda: all(ws.chat(chat)[0]["answer"] == "done" for chat in (first, second)))
        assert seen == {first: "stock-a", second: "stock-b"}


@pytest.mark.parametrize("kind", ["public-search", "restricted", "unknown-label"])
def test_workspace_inputs_have_the_same_route_limits_at_preview_and_dispatch(settings, monkeypatch, kind, mcp_extra):
    sent = []
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "builtin_web_search": True, "web_search_provider": "exa",
        "data_policy": {"policy_ref": "grant/run", "maximum_classification": "restricted",
                        "allowed_inference_locations": ["local", "cloud"],
                        "allowed_destination_classes": ["local", "cloud"]},
        "routes": {"cloud": {"maximum_classification": "restricted"}},
    })
    search_peer().install(monkeypatch)

    async def adapter(io):
        return await io.shared_host.invoke(io)

    async def generate(client, *_args, **_kwargs):
        sent.append(client.endpoint.model)
        return answer(client, "ready")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    pin = {"label": "Research notes", "revision": "2026-12-10"}
    if kind != "public-search":
        pin["classification"] = kind
    inputs = {"simple": ("optional", {"notes": pin})}
    with closing(Workspace(config, adapters={"simple": adapter}, workspace_inputs=inputs)) as ws:
        request = dict(body(ws, "Summarize", binding="auto"), workspace_ref="notes",
                       public_search=kind == "public-search")
        if kind != "restricted":
            with pytest.raises(ValueError, match="workspace"):
                ws.host.call(ws.host.check, request)
            with pytest.raises(ValueError, match="workspace"):
                ws.start(request)
            assert not ws.runs and not sent
            return
        preview = ws.host.call(ws.host.check, request)
        assert [r["id"] for r in preview["routes"] if r["eligible"]] == ["cloud"]
        chat = ws.start(request)["id"]
        wait_for(lambda: ws.chat(chat)[0]["answer"])
        assert sent == ["far"] and ws.chat(chat)[0]["artifact"]["classification"] == "restricted"


def test_editing_display_data_cannot_change_a_later_read_or_dispatch(settings, monkeypatch):
    sent = []

    async def generate(client, messages, *_args, **_kwargs):
        sent.append((client.endpoint.model, str(messages)))
        return answer(client, "inventory 296")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings)) as ws:
        release = (now() + timedelta(minutes=1)).isoformat()
        chat = ws.start(body(ws, "Inventory", binding="local", release_at=release))["id"]
        display = ws.chat(chat)[0]
        display["models"]["general"]["binding"] = "cloud"
        saved_binding = ws.chat(chat)[0]["models"]["general"]["binding"]
        shift_clock(monkeypatch, minutes=2)
        ws.host.call(ws.host._pump)
        wait_for(lambda: ws.chat(chat)[0]["answer"])
        display = ws.chat(chat)[0]
        display["artifact"]["classification"] = "restricted"
        saved_label = ws.chat(chat)[0]["artifact"]["classification"]
        ws.start(dict(body(ws, "Repeat", binding="local"), chat_id=chat, expected_admission_revision=1,
                      include_previous=True, expected_tail_id=chat, expected_tail_revision=1))
        wait_for(lambda: ws.chat(chat)[1]["status"] in {"completed", "failed"})
        assert (saved_binding, saved_label) == ("local", "project")
        assert [model for model, _ in sent] == ["near", "near"]
        assert "inventory 296" in sent[1][1] and ws.chat(chat)[1]["status"] == "completed"


@pytest.mark.parametrize(("allowed", "restart"), [(False, False), (True, False), (True, True)])
def test_queued_previous_answer_inherits_its_result_classification(settings, monkeypatch, allowed, restart):
    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "data_policy": {"policy_ref": "grant/run", "maximum_classification": "restricted",
                        "allowed_inference_locations": ["local", "cloud"],
                        "allowed_destination_classes": ["local", "cloud"]},
        "routes": {"cloud": {"maximum_classification": "restricted" if allowed else "project"}},
    })
    release = threading.Event()
    sent = []

    async def adapter(io):
        if io.task != "Inventory":
            return await io.shared_host.invoke(io)
        assert await asyncio.to_thread(release.wait, 8)
        summary = "Inventory total 7853"
        ref = io.runtime.artifacts.put(summary.encode(), io.runtime.scope, "text/plain", classification="restricted")
        return {"answer": summary, "artifact": ref.model_dump(mode="json")}

    async def generate(client, messages, *_args, **_kwargs):
        sent.append((client.endpoint.model, str(messages)))
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with ExitStack() as stack:
        ws = stack.enter_context(closing(Workspace(config, adapters={"simple": adapter})))
        schedule = {"release_at": (now() + timedelta(minutes=1)).isoformat()} if restart else {}
        try:
            chat = ws.start(body(ws, "Inventory"))["id"]
            request = dict(body(ws, "Make a headline", binding="auto", **schedule), chat_id=chat, action="queue",
                           target_invocation_id=chat, expected_admission_revision=1,
                           include_previous=True, expected_tail_id=chat, expected_tail_revision=1)
            preview = ws.host.call(ws.host.check, request)
            assert "Pending reply" in preview["message"] and not sent
            ws.start(request)
        finally:
            release.set()
        if restart:
            wait_for(lambda: ws.chat(chat)[0]["answer"])
            assert not sent and ws.chat(chat)[1]["status"] == "queued"
            stack.close()
            shift_clock(monkeypatch, minutes=2)
            ws = stack.enter_context(closing(Workspace(config, adapters={"simple": adapter})))
        wait_for(lambda: ws.chat(chat)[1]["status"] in {"completed", "failed"})
        parent, follow = ws.chat(chat)
        assert parent["artifact"]["classification"] == "restricted"
        if allowed:
            assert len(sent) == 1 and sent[0][0] == "far" and parent["answer"] in sent[0][1]
            assert follow["answer"] == "done" and follow["artifact"]["classification"] == "restricted"
            another = dict(body(ws, "Summarize", binding="auto"), chat_id=chat, expected_admission_revision=2,
                           include_previous=True, expected_tail_id=follow["id"], expected_tail_revision=1)
            preview = ws.host.call(ws.host.check, another)
            assert [r["id"] for r in preview["routes"] if r["eligible"]] == ["cloud"]
            assert len(sent) == 1
        else:
            assert sent == []
            assert follow["status"] == "failed"


@pytest.mark.parametrize("stored", [False, True])
def test_disabling_scheduler_cannot_reclassify_a_managed_answer(settings, monkeypatch, stored):
    calls = []
    text = "private inventory report"

    async def restricted(io):
        ref = io.runtime.artifacts.put(text.encode(), io.runtime.scope, "text/plain", classification="restricted")
        return {"answer": text, "artifact": ref.model_dump(mode="json")}

    async def generate(client, messages, *_args, **_kwargs):
        calls.append(str(messages))
        return answer(client, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings, adapters={"simple": restricted})) as ws:
        chat = ws.start(body(ws, "count stock"))["id"]
        wait_for(lambda: ws.chat(chat)[0]["answer"] == text)
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    with closing(Workspace(settings)) as ws:
        req = dict(body(ws, "recount", binding="cloud"), chat_id=chat, expected_admission_revision=1,
                   include_previous=True, expected_tail_id=chat, expected_tail_revision=1)
        req.pop("scheduling")
        if stored:
            # Simulate a direct turn already queued by an older owner.
            def queued():
                original = ws.runs[chat]
                ws.runs[chat] = {**original, "scheduling": None}
                try:
                    ws._accept(req)
                finally:
                    ws.runs[chat] = original

            ws.host.call(queued)
            wait_for(lambda: ws.runs[req["id"]]["status"] in {"completed", "failed"})
            assert not calls and ws.runs[req["id"]]["status"] == "failed"
        else:
            with pytest.raises(WorkspaceRequestError) as error:
                ws.start(req)
            assert error.value.code == "managed_chat"
        assert ws.chat(chat)[0]["answer"] == text
        independent = body(ws, "independent", binding="cloud")
        independent.pop("scheduling")
        independent.update(chat_id=chat, expected_admission_revision=1 + int(stored))
        ws.start(independent)
        wait_for(lambda: ws.chat(chat)[-1]["answer"] == "done")
        assert len(calls) == 1 and "independent" in calls[0] and text not in calls[0]


@pytest.mark.parametrize("fault", ["missing", "mismatched", "foreign"])
def test_follow_up_requires_the_exact_parent_artifact_in_this_workspace(settings, monkeypatch, fault):
    sent = []
    summary = "Opening balance 5392"

    async def adapter(io):
        if io.task != "Inventory":
            return await io.shared_host.invoke(io)
        scope = io.runtime.scope
        if fault == "foreign":
            scope = scope.model_copy(update={"run_id": "another-run"})
        content = summary.encode() if fault == "foreign" else b"Opening balance 4318"
        ref = io.runtime.artifacts.put(content, scope, "text/plain")
        if fault == "missing":
            # The record names the right bytes but they were never stored in this root.
            key = digest(summary.encode())
            ref = ref.model_copy(update={"artifact_id": key, "digest": key})
        return {"answer": summary, "artifact": ref.model_dump(mode="json")}

    async def generate(client, messages, *_args, **_kwargs):
        sent.append(str(messages))
        return answer(client, "ok")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    with closing(Workspace(settings, adapters={"simple": adapter})) as ws:
        chat = ws.start(body(ws, "Inventory"))["id"]
        wait_for(lambda: ws.chat(chat)[0]["answer"] == summary)
        follow = ws.start(dict(body(ws, "Repeat inventory"), chat_id=chat, expected_admission_revision=1,
                               include_previous=True, expected_tail_id=chat, expected_tail_revision=1))["id"]
        wait_for(lambda: ws.chat(chat)[1]["status"] in {"completed", "failed"})
        assert ws.chat(chat)[1]["status"] == "failed" and not sent
        assert not ws.inspect(follow)["processes"]
        other = ws.start(body(ws, "Independent"))["id"]
        wait_for(lambda: ws.chat(other)[0]["answer"] == "ok")
        assert len(sent) == 1 and "Independent" in sent[0] and summary not in sent[0]


def test_parallel_chats_keep_file_and_previous_answer_private_across_restart(settings, monkeypatch, mcp_extra):
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 3, "builtin_web_search": True, "web_search_provider": "exa",
        "local": {**settings.local.model_dump(), "protocol": "chat", "base_url": "https://desk.invalid",
                  "max_inflight": 2},
        "cloud": {**settings.cloud.model_dump(), "protocol": "chat", "base_url": "https://public.invalid",
                  "input_token_count_path": "/count_tokens"},
        "accounts": {"desk": {"windows": [{"seconds": 60, "limit": 4}]}},
        "routes": {"local": {"account": "desk"}, "cloud": {"maximum_classification": "public"}},
    })
    peer = search_peer()
    peer.install(monkeypatch)
    private, public = [], []
    release = threading.Event()
    both_files = asyncio.Event()

    async def respond(_transport, request):
        wire = request.content.decode()
        if request.url.host == "public.invalid":
            public.append(wire)
            reply = {"final": "PEP 618"} if "PEP 618" in wire else {"lookup": "zip strict"}
        else:
            assert request.url.host == "desk.invalid"
            private.append(wire)
            if len(private) <= 2:
                assert await asyncio.to_thread(release.wait, 8)
            if "stock.txt" not in wire:
                reply = {"lookup": "stock"}
            else:
                # Both first answers must be in flight before a follow-up can take a quota slot.
                if len(private) == 4:
                    both_files.set()
                if len(private) <= 4:
                    await asyncio.wait_for(both_files.wait(), 8)
                value, = re.findall(r"stock (S\d+)", wire)
                prior = re.findall(r"R\d+", wire)
                reply = {"final": " ".join([*prior, "R" + value[1:]])}
        return httpx.Response(200, json={
            "choices": [{"message": {"content": json.dumps(reply)}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        })

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", respond)
    cases = [("S159", "S267"), ("S743", "S834")]
    with closing(Workspace(config)) as ws:
        try:
            chats = [ws.start(dict(body(ws, "Read stock", binding="auto"),
                                   documents={"stock.txt": "stock " + initial}))["id"]
                     for initial, _ in cases]
            wait_for(lambda: len(private) == 2)
            for chat, (_, revision) in zip(chats, cases):
                data = dict(body(ws, "Revise stock", binding="auto"), chat_id=chat, action="queue",
                            target_invocation_id=chat, expected_admission_revision=1,
                            include_previous=True, expected_tail_id=chat, expected_tail_revision=1)
                with pytest.raises(ValueError, match="standalone"):
                    ws.start(dict(data, public_search=True))
                ws.start(dict(data, documents={"stock.txt": "stock " + revision}))
        finally:
            release.set()
        for chat in chats:
            wait_for(lambda: ws.chat(chat)[1]["scheduling"]["reason"] == "account window")
        assert len(private) == 4 and not public and not peer.requests

        # Positive control while the protected work waits on its only qualified account.
        question = ws.start(dict(body(ws, "What introduced zip strict?", binding="cloud"),
                                 public_search=True))["id"]
        wait_for(lambda: ws.chat(question)[0]["answer"] == "PEP 618")

    shift_clock(monkeypatch, seconds=65)
    with closing(Workspace(config)) as ws:
        for chat, (initial, revision) in zip(chats, cases):
            wait_for(lambda: ws.chat(chat)[1]["status"] in {"completed", "failed"})
            parent, follow = ws.chat(chat)
            assert parent["answer"] == "R" + initial[1:]
            assert follow["included_run"] == chat
            assert follow["answer"] == parent["answer"] + " R" + revision[1:]
            assert parent["artifact"]["classification"] == follow["artifact"]["classification"] == "project"
    assert len(private) == 8 and len(public) == 2
    assert Counter(tuple(re.findall(r"[SR]\d{3}", wire)) for wire in private) == Counter([
        (), (), ("S159",), ("S743",), ("R159",), ("R743",), ("R159", "S267"), ("R743", "S834"),
    ])
    assert peer.methods().count("tools/call") == 1
    assert "zip strict" in public[0] and "PEP 618" in public[1]
    for wire in public + [request.content.decode() for request in peer.requests]:
        assert not re.search(r"stock|[SR]\d{3}", wire)
