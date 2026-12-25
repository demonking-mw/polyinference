"""Opt-in black-box release probes; run explicitly with pytest in WSL.

These assertions express user-visible outcomes. A failing probe is retained
as evidence without changing shipped behavior or the normal CI test list.
"""

import asyncio
import json
import multiprocessing
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
from test_ui_workspace import config_for, server_for, wait_for

from polyinference.config import RuntimeConfig
from polyinference.primitives import canonical, digest
from polyinference.runtime.inference import HTTPInference, UnknownExecution
from polyinference.ui import make_server
from polyinference.ui_workspace import Workspace

pytest_plugins = ("test_ui_workspace_browser",)


def body(root, text="Return the ticket", **fields):
    return {"api_version": 2, "id": uuid.uuid4().hex, "state_root_id": root, "action": "send",
            "expected_admission_revision": 0, "models": {"general": "local"}, "agent": "simple",
            "text": text, **fields}


def post(client, origin, row, route="send"):
    return client.post("/api/workspace/" + route, json=row, headers={"Origin": origin})


def confirmed(row):
    return {"state_root_id": row["state_root_id"], "id": row["id"], "fingerprint": digest(canonical(row))}


def final_reply(self, answer):
    return {"text": json.dumps({"final": answer}), "model": self.endpoint.model}


def child_workspace(config, connection, cut, cut_reached):
    """Gate only the requested transition inside a disposable child process."""
    if cut == "claim":
        from polyinference.ui_workspace_host import WorkspaceHost

        async def wait_before_driver(self, row):
            await asyncio.Event().wait()

        WorkspaceHost._drive = wait_before_driver
    elif cut == "effect_saved":
        from polyinference.runtime.kernel import KernelRuntime

        execute = KernelRuntime.execute
        async def wait_after_effect(self, request, *args, **kwargs):
            result = await execute(self, request, *args, **kwargs)
            if result.state == "succeeded" and request.payload.kind == "model_query":
                cut_reached.set()
                await asyncio.Event().wait()
            return result

        KernelRuntime.execute = wait_after_effect
    elif cut == "answer_saved":
        from polyinference import scheduler_enabled, ui_workspace_host

        if scheduler_enabled():
            from polyinference.scheduler import workspace as target
            name = "invoke"
            # A managed worker becomes free before the enclosing graph
            # publishes its answer. Keep the independent follower on the
            # unsent side of this crash cut, even if it is already claimed.
            drive = target.ScheduledHost._drive

            async def wait_before_follower(self, row):
                if row["text"] == "Second customer":
                    await asyncio.Event().wait()
                return await drive(self, row)

            target.ScheduledHost._drive = wait_before_follower
        else:
            target, name = ui_workspace_host, "_invoke"
        invoke = getattr(target, name)
        async def wait_after_answer(io):
            result = await invoke(io)
            cut_reached.set()
            await asyncio.Event().wait()
            return result

        setattr(target, name, wait_after_answer)
    app = Workspace(RuntimeConfig.model_validate_json(config, context={"resolve_environment_capacity": False}))
    with make_server(None, 0, workspace=app) as server:
        connection.send((server.server_port, app.index()["state_root_id"]))
        connection.close()
        server.serve_forever()


def child_simulated_pair(config_json, connection):
    """Stop at the parent's cut while two simulated users own local capacity."""
    from test_inference_simulation import request_for

    from polyinference.agent.inference_simulation import PREFIX, SimulationAgentConfig, install_simulation
    from polyinference.agent.services import AgentServices
    from polyinference.runtime.kernel import KernelRuntime

    async def run():
        config = SimulationAgentConfig.model_validate_json(config_json, context={"resolve_environment_capacity": False})
        rt = await KernelRuntime(config).open()
        try:
            await install_simulation(rt, config.inference_simulation)
            app = AgentServices(rt, config)
            requests = [request_for(app, name) for name in ("desk-saved", "desk-pending")]
            tasks = [asyncio.create_task(rt.execute(request)) for request in requests]
            while not rt.records.get(PREFIX + "provider/" + requests[0].operation_id):
                for task in tasks:
                    if task.done():
                        raise AssertionError(f"Operation finished before the crash cut: {task.result()}")
                await asyncio.sleep(0.02)
            connection.send([request.operation_id for request in requests])
            await asyncio.gather(*tasks)
        finally:
            connection.close()
            await rt.close()

    asyncio.run(run())


async def test_simulator_restart_during_saved_reply_and_pending_reply(config, record_property):
    from polyinference.agent.inference_simulation import PREFIX, SimulationAgentConfig, install_simulation
    from polyinference.contracts import ArtifactRef
    from polyinference.runtime.kernel import KernelRuntime

    arrived = threading.Event()
    release = threading.Event()
    calls = []

    class Peer(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            ticket = "desk-pending" if "desk-pending" in str(request["messages"]) else "desk-saved"
            calls.append(ticket)
            if ticket == "desk-pending":
                arrived.set()
                if not release.wait(30):
                    return
            data = json.dumps({"model": "local-fixture", "choices": [{"finish_reason": "stop",
                "message": {"role": "assistant", "content": ticket}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 90, "total_tokens": 95}}).encode()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        thread = threading.Thread(target=peer.serve_forever)
        local = {**config.local.model_dump(), "base_url": f"http://127.0.0.1:{peer.server_port}/v1"}
        effective = SimulationAgentConfig.model_validate({**config.model_dump(), "local": local,
            "inference_simulation": {"mode": "slow-buggy", "bug_rate": 0, "batch": 2, "seed": 15,
                "tps": 1, "prefill_seconds": 0, "stall_rate": 0}},
            context={"resolve_environment_capacity": False})
        ctx = multiprocessing.get_context("spawn")
        inbox, sender = ctx.Pipe(duplex=False)
        child = ctx.Process(target=child_simulated_pair, args=(effective.model_dump_json(), sender))
        thread.start()
        try:
            child.start()
            sender.close()
            assert arrived.wait(15), "pending desk did not reach the peer"
            assert inbox.poll(15), "simulator did not retain the first desk's provider reply"
            saved, pending = inbox.recv()
            child.kill()
            child.join(5)
            assert child.exitcode is not None
            restored = await KernelRuntime(effective).open()
            try:
                await install_simulation(restored, effective.inference_simulation)
                receipt = restored.records.get(PREFIX + "provider/" + saved)[1]
                assert receipt["confirmed_stopped"]
                response = json.loads(restored.artifacts.read(ArtifactRef.model_validate(receipt["response_ref"])))
                assert response["text"] == "desk-saved" and response["usage"]["total_tokens"] == 95
                assert restored.records.get(PREFIX + "provider/" + pending) is None
                recovered = {op: restored.records.get("effect/" + op)[1]["state"] for op in (saved, pending)}
                record_property("saved_reply_effect", recovered[saved])
                record_property("pending_reply_effect", recovered[pending])
                record_property("retained_local_slots", restored.admission["local"].active)
                assert pending in restored.uncertain(include_isolated=True)
                assert recovered[pending] == "uncertain"
                assert recovered[saved] in {"succeeded", "failed", "uncertain"}
                assert restored.admission["local"].active == sum(state == "uncertain" for state in recovered.values())
                assert sorted(calls) == ["desk-pending", "desk-saved"]
            finally:
                await restored.close()
        finally:
            if child.is_alive():
                child.kill()
                child.join(5)
            inbox.close()
            release.set()
            peer.shutdown()
            thread.join()


@pytest.mark.parametrize("cut", ["claim", "peer_received", "effect_saved", "answer_saved"])
def test_restart_at_claim_or_after_wire_send(tmp_path, cut):
    arrived = threading.Event()
    allow_reply = threading.Event()
    sent = []

    class Peer(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            sent.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            arrived.set()
            if not allow_reply.wait(20):
                return
            ticket = "desk B" if "Second customer" in str(sent[-1]["messages"]) else "desk A"
            data = json.dumps({"model": "local", "choices": [{"finish_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps({"final": ticket})}}],
                "usage": {"total_tokens": 20}}).encode()
            try:
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(data)
            except (ConnectionResetError, BrokenPipeError):
                pass  # The peer completed after the old coordinator exited.

    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        cfg = config_for(tmp_path)
        cfg = cfg.model_copy(update={"max_workers": 1, "builtin_web_search": False,
            "local": cfg.local.model_copy(update={"base_url": f"http://127.0.0.1:{peer.server_port}/v1"})})
        ctx = multiprocessing.get_context("spawn")
        inbox, sender = ctx.Pipe(duplex=False)
        cut_reached = ctx.Event()
        child = ctx.Process(target=child_workspace, args=(cfg.model_dump_json(), sender, cut, cut_reached))
        try:
            child.start()
            sender.close()
            assert inbox.poll(12), "workspace did not start"
            port, root = inbox.recv()
            origin = f"http://127.0.0.1:{port}"
            head = body(root)
            follower = body(root, text="Second customer")
            with httpx.Client(base_url=origin, trust_env=False, timeout=5) as c:
                ack = post(c, origin, head).json()
                assert ack["id"] == head["id"]
                if cut == "claim":
                    wait_for(lambda: c.get("/api/workspace/chat", params={"id": head["id"]}).json()[0]["status"] == "claimed")
                    assert not arrived.is_set()
                else:
                    assert arrived.wait(8)
                assert post(c, origin, follower).status_code == 202
                cutoff = c.get("/api/workspace/chat", params={"id": head["id"]}).json()[0]["cutoff"]
                if cut in {"effect_saved", "answer_saved"}:
                    allow_reply.set()
                    assert cut_reached.wait(8)
                    assert len(sent) == 1
            child.kill()
            child.join(8)
            assert not child.is_alive()
            allow_reply.set()
            wrong = Workspace(cfg.model_copy(update={"max_workers": 2}))
            try:
                with server_for(wrong) as (c, url):
                    assert post(c, url, confirmed(head), "confirm").json() == ack
                    assert post(c, url, body(root)).status_code == 503
            finally:
                wrong.close()
            restored = Workspace(cfg)
            try:
                with server_for(restored) as (c, url):
                    assert post(c, url, confirmed(head), "confirm").json() == ack
                    assert restored.chat(head["id"])[0]["cutoff"] == cutoff
                    if cut != "peer_received":
                        wait_for(lambda: restored.chat(follower["id"])[0]["status"] == "completed")
                        assert restored.chat(head["id"])[0]["answer"] == "desk A"
                        assert restored.chat(follower["id"])[0]["answer"] == "desk B"
                        assert len(sent) == 2 and not restored.inspect_os()["holds"]
                        assert sum("Second customer" in str(request["messages"]) for request in sent) == 1
                    else:
                        wait_for(lambda: restored.chat(head["id"])[0]["status"] == "reconciliation")
                        view = restored.inspect_os()
                        assert len(sent) == 1 and view["unresolved"] and view["holds"]
                        assert restored.chat(follower["id"])[0]["status"] == "queued"
                        assert not restored.inspect(follower["id"])["processes"]
            finally:
                restored.close()
        finally:
            allow_reply.set()
            if child.is_alive():
                child.kill()
                child.join(8)
            inbox.close()
            sender.close()
            peer.shutdown()
            thread.join()


@pytest.mark.parametrize("direct", [True, False])
def test_shared_token_budget_on_concurrent_chats_and_restart(tmp_path, monkeypatch, direct):
    if direct:
        monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    entered, release = threading.Event(), threading.Event()
    calls = []

    async def generate(self, *_args, **_kwargs):
        calls.append(self.endpoint.model)
        entered.set()
        assert await asyncio.to_thread(release.wait, 8)
        return {**final_reply(self, "ok"), "usage": {"total_tokens": 1100}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = config_for(tmp_path)
    cfg = cfg.model_copy(update={"max_workers": 2, "run_token_budget": 5200,
        "control_token_reserve": 0, "local": cfg.local.model_copy(update={"max_inflight": 2})})
    ws = Workspace(cfg)
    try:
        with server_for(ws) as (c, url):
            root = ws.index()["state_root_id"]
            first, second = body(root), body(root)
            assert post(c, url, first).status_code == 202 and entered.wait(5)
            assert post(c, url, second).status_code == 202
            if ws.host.managed:
                # An unsettled reservation may shrink when the provider reports
                # usage. The second request must wait outside the OS until then.
                wait_for(lambda: ws.chat(second["id"])[0]["scheduling"]["reason"]
                         == "run token limit pending usage")
                assert not ws.inspect(second["id"])["processes"] and len(calls) == 1
                release.set()
            wait_for(lambda: ws.chat(second["id"])[0]["status"] == "failed")
            assert len(calls) == 1
            release.set()
            wait_for(lambda: ws.chat(first["id"])[0]["status"] == "completed")
    finally:
        release.set()
        ws.close()
    ws = Workspace(cfg)
    try:
        with server_for(ws) as (c, url):
            third = body(root)
            assert post(c, url, third).status_code == 202
            wait_for(lambda: ws.chat(third["id"])[0]["status"] == "failed")
            def account():
                rt = ws.host.runtime
                failures = [v["result"]["error"]["message"] for _, _, v in rt.records.scan("effect/")
                            if v["state"] == "failed"]
                return rt.records.get("budget/run")[1]["reserved_or_used"], failures
            used, failures = ws.host.call(account)
            assert used == 1100 and len(calls) == 1
            if ws.host.managed:
                assert not failures
                rows = {item["id"]: item for item in ws.host.call(ws.host.monitor)["items"]}
                for rejected in (second, third):
                    evidence = rows[rejected["id"]]
                    assert evidence["selection_reason"] == "run token limit"
                    assert evidence["attempts"] == 0 and evidence["sent"] is False
            else:
                assert len(failures) == 2 and all("budget exhausted" in f.lower() for f in failures)
            assert not ws.inspect_os()["holds"]
    finally:
        ws.close()


def test_waiting_turn_expires_behind_unresolved_predecessor(tmp_path, monkeypatch):
    calls = []

    async def lose_reply(self, *_args, **_kwargs):
        calls.append(self.endpoint.model)
        raise UnknownExecution("Fixture lost terminal evidence", cause="connection", stage="reply")

    monkeypatch.setattr(HTTPInference, "generate", lose_reply)
    config = config_for(tmp_path)
    config = config.model_copy(update={"limits": config.limits.model_copy(update={"max_wall_time_ms": 1600})})
    ws = Workspace(config)
    try:
        with server_for(ws) as (c, origin):
            root = ws.index()["state_root_id"]
            first = body(root)
            assert post(c, origin, first).status_code == 202
            wait_for(lambda: ws.chat(first["id"])[0]["status"] == "reconciliation")
            follow = body(root, action="queue", chat_id=first["id"], target_invocation_id=first["id"],
                          include_previous=True, expected_tail_id=first["id"])
            other = body(root)
            assert post(c, origin, follow).status_code == post(c, origin, other).status_code == 202
            wait_for(lambda: ws.chat(other["id"])[0]["status"] == "failed", timeout=6)
            time.sleep(0.65)
            linked = ws.chat(first["id"])
            assert ws.inspect_os()["unresolved"] and len(calls) == 1
            assert ws.inspect(other["id"])["processes"] == ws.inspect(follow["id"])["processes"] == []
            assert linked[0]["status"] == "reconciliation"
            assert linked[1]["status"] == "failed", (linked[1]["status"], linked[1]["cutoff"], ws.index()["chats"])
            assert "expired" in linked[1]["error"].lower()
    finally:
        ws.close()


def test_queue_capacity_duplicate_receipt_and_readers(tmp_path, monkeypatch):
    release = threading.Event()
    entered = threading.Event()
    calls = []

    async def generate(self, messages, *_args, **_kwargs):
        calls.append(str(messages))
        if len(calls) == 1:
            entered.set()
            assert await asyncio.to_thread(release.wait, 35)
        return final_reply(self, "done")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(config_for(tmp_path).model_copy(update={"max_workers": 1}))
    try:
        with server_for(ws) as (c, origin):
            root = ws.index()["state_root_id"]
            head = body(root)
            assert post(c, origin, head).status_code == 202 and entered.wait(5)
            inputs = [body(root, text=f"Customer ticket {i}", chat_id=head["id"],
                           action="queue", target_invocation_id=head["id"]) for i in range(72)]
            with ThreadPoolExecutor(8) as pool:
                replies = list(pool.map(lambda row: post(c, origin, row), inputs))
            accepted = [row for row, reply in zip(inputs, replies) if reply.status_code == 202]
            refused = [row for row, reply in zip(inputs, replies) if reply.status_code == 429]
            assert (len(accepted), len(refused)) == (64, 8)
            assert ws.index()["chats"][0]["queued_count"] == 64 and len(calls) == 1
            chosen = accepted[-1]
            ack = post(c, origin, chosen).json()
            assert post(c, origin, confirmed(chosen), "confirm").json() == ack
            assert post(c, origin, {**chosen, "text": "edited receipt"}).status_code == 409
            closed = post(c, origin, confirmed(refused[0]), "confirm").json()
            assert closed["disposition"] == "not_accepted"
            release.set()
            wait_for(lambda: all(r["status"] == "completed" for r in ws.chat(head["id"])), timeout=35)
            assert post(c, origin, refused[0]).status_code == 409
            transcript = ws.chat(head["id"])
            assert [r["sequence"] for r in transcript] == list(range(1, 66))
            assert len(calls) == 65 and ws.inspect_os()["holds"] == []
            for prior, next_turn in zip(transcript, transcript[1:]):
                assert prior["finished_at"] <= next_turn["started_at"]
    finally:
        release.set()
        ws.close()


def test_expired_backlog_frees_input_capacity_on_restart(tmp_path, monkeypatch):
    calls = []

    async def lose_reply(self, *_args, **_kwargs):
        calls.append(self.endpoint.model)
        raise UnknownExecution("Fixture reply disconnected", stage="reply")

    monkeypatch.setattr(HTTPInference, "generate", lose_reply)
    cfg = config_for(tmp_path)
    cfg = cfg.model_copy(update={"limits": cfg.limits.model_copy(update={"max_wall_time_ms": 1800})})
    ws = Workspace(cfg)
    try:
        with server_for(ws) as (c, origin):
            root = ws.index()["state_root_id"]
            head = body(root)
            assert post(c, origin, head).status_code == 202
            wait_for(lambda: ws.chat(head["id"])[0]["status"] == "reconciliation")
            for i in range(64):
                queued = body(root, text=f"Follow-up {i}", chat_id=head["id"], action="queue",
                              target_invocation_id=head["id"])
                assert post(c, origin, queued).status_code == 202
            assert post(c, origin, body(root)).status_code == 429
    finally:
        ws.close()
    time.sleep(2)
    ws = Workspace(cfg)
    try:
        with server_for(ws) as (c, origin):
            time.sleep(0.7)
            after = ws.chat(head["id"])
            public = post(c, origin, body(root))
            assert ws.inspect_os()["unresolved"] and len(calls) == 1
            assert public.status_code == 202, (public.json(), len([r for r in after if r["status"] == "queued"]))
            assert all(r["status"] == "failed" for r in after[1:])
    finally:
        ws.close()


@pytest.mark.parametrize("include_context", [False, True])
def test_two_windows_compete_for_idle_chat(tmp_path, monkeypatch, include_context):
    async def generate(self, *_args, **_kwargs):
        return final_reply(self, "same-day")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(config_for(tmp_path))
    try:
        with server_for(ws) as (c, origin):
            root = ws.index()["state_root_id"]
            first = body(root)
            assert post(c, origin, first).status_code == 202
            wait_for(lambda: ws.chat(first["id"])[0]["status"] == "completed")
            barrier = threading.Barrier(2)
            def competing(text):
                update = body(root, text=text, chat_id=first["id"], expected_admission_revision=1,
                              include_previous=include_context, expected_tail_id=first["id"])
                barrier.wait(timeout=5)
                return post(c, origin, update)
            with ThreadPoolExecutor(2) as pool:
                responses = list(pool.map(competing, ["Window A", "Window B"]))
            assert sorted(r.status_code for r in responses) == [202, 409]
            winner = next(r.json()["id"] for r in responses if r.status_code == 202)
            wait_for(lambda: ws.chat(first["id"])[-1]["status"] == "completed")
            assert [r["id"] for r in ws.chat(first["id"])] == [first["id"], winner]
    finally:
        ws.close()


def test_failed_turn_chain_stale_tail_and_late_steer(tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    calls = []

    async def generate(self, messages, *_args, **_kwargs):
        prompt = str(messages)
        calls.append(prompt)
        if "BROKEN-TICKET" in prompt:
            entered.set()
            assert await asyncio.to_thread(release.wait, 10)
            return final_reply(self, "")  # Settled reply with no usable answer.
        return final_reply(self, "ready")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(config_for(tmp_path))
    try:
        with server_for(ws) as (client, origin):
            root = ws.index()["state_root_id"]
            head = body(root, text="BROKEN-TICKET")
            def submit(msg):
                return post(client, origin, msg)

            assert submit(head).status_code == 202 and entered.wait(5)
            queue = {"chat_id": head["id"], "target_invocation_id": head["id"], "action": "queue"}
            def linked(previous, label):
                return body(root, text=label, **queue, include_previous=True, expected_tail_id=previous["id"])
            a = linked(head, "follow A")
            b = linked(a, "follow B")
            independent = body(root, text="fresh-ticket", **queue)
            assert submit(a).status_code == 202
            stale = submit(linked(head, "stale window"))
            assert (stale.status_code, stale.json()["code"]) == (409, "chat_changed")
            assert submit(b).status_code == submit(independent).status_code == 202
            release.set()
            wait_for(lambda: ws.chat(head["id"])[-1]["status"] == "completed")
            rows = ws.chat(head["id"])
            assert [row["status"] for row in rows] == ["failed", "failed", "failed", "completed"]
            assert [row["error"] for row in rows[1:3]] == ["Previous exchange unavailable"] * 2
            assert all(not ws.inspect(row["id"])["processes"] for row in rows[1:3])
            assert "BROKEN-TICKET" not in calls[-1]
            late = body(root, text="late edit", **{**queue, "action": "steer"})
            ack = submit(late)
            assert ack.status_code == 202 and ack.json()["invocation_id"] == late["id"]
            assert ack.json()["disposition"] == "queued" and submit(late).json() == ack.json()
            wait_for(lambda: ws.chat(head["id"])[-1]["status"] == "completed")
            assert [r["id"] for r in ws.chat(head["id"])] == [r["id"] for r in [head, a, b, independent, late]]
            assert not ws.inspect_os()["holds"]
    finally:
        release.set()
        ws.close()


@pytest.mark.parametrize("slots", [1, 3])
def test_blocked_search_pool_with_independent_private_chat(tmp_path, monkeypatch, mcp_extra, slots):
    from test_builtin_web_search import search_peer

    peer = search_peer()
    peer.install(monkeypatch)
    entered, release = threading.Event(), threading.Event()
    first_url = "https://peps.python.org/pep-0618/"
    model_calls = []

    async def hold_first_call(_message):
        if not entered.is_set():
            entered.set()
            assert await asyncio.to_thread(release.wait, 15)

    async def generate(self, messages, *_args, **_kwargs):
        prompt = str(messages)
        model_calls.append(prompt)
        if "Plan 1-3 distinct evidence questions" in prompt:
            answer = '{"questions":["zip strict"]}'
        elif "independent-private-ticket" in prompt:
            return final_reply(self, "private-answer")
        else:
            assert first_url in prompt
            answer = "Evidence " + first_url
        return {"text": answer, "model": self.endpoint.model, "usage": {"total_tokens": 5}}

    peer.on_call = hold_first_call
    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = config_for(tmp_path).model_copy(update={"max_workers": slots, "web_search_provider": "exa"})
    ws = Workspace(cfg)
    try:
        with server_for(ws) as (client, origin):
            root = ws.index()["state_root_id"]
            research = {"agent": "research", "public_search": True, "models": {"local": "local", "cloud": "cloud"}}
            a, b = [body(root, text=f"PEP 618 for desk {n}", **research) for n in (1, 2)]
            private = body(root, text="independent-private-ticket", documents={"desk": "private notes"})
            assert post(client, origin, a).status_code == 202 and entered.wait(8)
            for row in (b, private):
                assert post(client, origin, row).status_code == 202
            if slots == 3 or ws.host.managed:
                wait_for(lambda: ws.chat(private["id"])[0]["status"] == "completed")
                wait_for(lambda: sum("Plan 1-3 distinct evidence questions" in p for p in model_calls) == 2)
            else:
                assert ws.chat(private["id"])[0]["status"] == "queued"
                assert ws.chat(b["id"])[0]["status"] == "queued"
            monitor = ws.inspect_os()
            assert [(h.get("pool"), h["process_id"]) for h in monitor["holds"]] == [
                ("exa-public", f"ga-{a['id']}.research-tool-evidence-0")]
            assert peer.methods().count("tools/call") == 1
            release.set()
            for row in (a, b, private):
                wait_for(lambda: ws.chat(row["id"])[0]["status"] == "completed")
                assert post(client, origin, row).status_code == 202
            assert [ws.chat(r["id"])[0]["answer"] for r in (a, b, private)] == [
                "Evidence " + first_url, "Evidence " + first_url, "private-answer"]
            assert peer.methods().count("tools/call") == 2 and not ws.inspect_os()["holds"]
    finally:
        release.set()
        ws.close()


def test_physical_retries_project_to_the_right_chat_after_restart(tmp_path, monkeypatch):
    from test_model_retries import body as provider_body

    submitted = []
    entered, release = threading.Event(), threading.Event()

    async def reply(_transport, request):
        payload = json.loads(request.content)
        retries = "desk-retries" in str(payload["messages"])
        desk = "retry" if retries else "ordinary"
        submitted.append(desk)
        if retries and submitted.count(desk) == 1:
            entered.set()
            assert await asyncio.to_thread(release.wait, 10)
            answer = ""
        else:
            answer = json.dumps({"final": desk})
        return httpx.Response(200, json=provider_body("chat", answer), request=request)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", reply)
    cfg = config_for(tmp_path).model_copy(update={"max_workers": 2, "model_call_retries": 1,
                                                  "model_retry_delay_ms": 10})
    ws = Workspace(cfg)
    try:
        with server_for(ws) as (c, origin):
            root = ws.index()["state_root_id"]
            retry = body(root, text="desk-retries")
            other = body(root, text="desk-ordinary", models={"general": "cloud"})
            assert post(c, origin, retry).status_code == 202 and entered.wait(5)
            assert post(c, origin, other).status_code == 202
            wait_for(lambda: ws.chat(other["id"])[0]["answer"] == "ordinary")
            release.set()
            wait_for(lambda: ws.chat(retry["id"])[0]["answer"] == "retry")
            assert submitted == ["retry", "ordinary", "retry"]
            assert all(post(c, origin, row).status_code == 202 for row in (retry, other))
    finally:
        release.set()
        ws.close()

    restored = Workspace(cfg)
    try:
        with server_for(restored) as (c, origin):
            index = c.get("/api/workspace").raise_for_status().json()
            by_chat = {r["id"]: r["completed_requests"] for r in index["chats"]}
            monitor = c.get("/api/workspace/os").raise_for_status().json()
            usage = {lane["name"]: lane["reported_tokens"] for lane in monitor["lanes"]}
            assert by_chat == {retry["id"]: 2, other["id"]: 1}
            assert usage == {"local": 22, "cloud": 11}, (usage, monitor["effect_counts"])
            assert not monitor["holds"] and not monitor["unresolved"]
            assert submitted == ["retry", "ordinary", "retry"]
    finally:
        restored.close()


def test_large_previous_answer_fails_only_the_dependent_followup(tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    large_answer = "桜" * 11950
    calls = []

    async def generate(self, messages, *_args, **_kwargs):
        prompt = str(messages)
        calls.append(prompt)
        if "garden-inventory" in prompt:
            entered.set()
            assert await asyncio.to_thread(release.wait, 10)
            return final_reply(self, large_answer)
        return final_reply(self, "shelf-7")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(config_for(tmp_path))
    try:
        with server_for(ws) as (c, origin):
            root = ws.index()["state_root_id"]
            head = body(root, text="garden-inventory")
            assert post(c, origin, head).status_code == 202 and entered.wait(5)
            queue = {"chat_id": head["id"], "action": "queue", "target_invocation_id": head["id"]}
            dependent = body(root, text="Summarize the previous exchange", **queue,
                             include_previous=True, expected_tail_id=head["id"])
            independent = body(root, text="Tell me my shelf", **queue)
            for row in (dependent, independent):
                assert post(c, origin, row).status_code == 202
            release.set()
            wait_for(lambda: ws.chat(head["id"])[-1]["answer"] == "shelf-7")
            first, too_large, last = ws.chat(head["id"])
            assert first["answer"] == large_answer
            assert too_large["status"] == "failed" and "12000" in too_large["error"]
            assert not ws.inspect(dependent["id"])["processes"]
            assert last["id"] == independent["id"] and len(calls) == 2
            assert "garden-inventory" not in calls[-1] and large_answer not in calls[-1]
            assert not ws.inspect_os()["holds"]
    finally:
        release.set()
        ws.close()


def test_operator_can_select_every_invocation_as_history_moves(tmp_path, monkeypatch, browser):
    from types import SimpleNamespace
    from urllib.parse import urlsplit

    from test_ui_workspace_browser import capture
    from workspace_qualification_client import Trial

    async def generate(self, *_args, **_kwargs):
        return final_reply(self, "ticket received")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ws = Workspace(config_for(tmp_path).model_copy(update={"max_workers": 3}))
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    try:
        with server_for(ws) as (client, origin):
            root = ws.index()["state_root_id"]
            rows = [body(root, text=f"Reservation {i:03}") for i in range(108)]

            def send_batch(batch):
                with ThreadPoolExecutor(4) as clients:
                    responses = list(clients.map(lambda row: post(client, origin, row), batch))
                assert all(r.status_code == 202 for r in responses)
                ids = {row["id"] for row in batch}
                wait_for(lambda: ids <= {c["id"] for c in ws.index()["chats"]
                                         if c["status"] == "completed"}, timeout=60)

            for batch in (rows[:52], rows[52:104]):
                send_batch(batch)
            page.goto(origin)
            page.get_by_role("button", name="Agent Monitoring", exact=True).click()
            older = page.get_by_role("button", name="Older invocations")
            older.click()
            older.wait_for(state="hidden")
            options = page.locator("#agents-run option")

            def choices():
                return {v for v in options.evaluate_all("options => options.map(o => o.value)") if v}

            assert choices() == {row["id"] for row in rows[:104]}
            page.locator("#agents-run").select_option(rows[0]["id"])
            send_batch(rows[104:])
            page.wait_for_function("id => Array.from(document.querySelector('#agents-run').options)"
                                   ".some(o => o.value === id)", arg=rows[-1]["id"], timeout=15000)
            if older.is_visible():
                older.click()
            expected = {row["id"] for row in rows}
            missing = expected - choices()
            capture(page, "monitor-after-new-entries")
            assert page.locator("#agents-run").input_value() == rows[0]["id"]
            if missing:
                # A reload control distinguishes a stale selector from lost durable history.
                page.reload()
                page.get_by_role("button", name="Agent Monitoring", exact=True).click()
                older.click()
                older.wait_for(state="hidden")
                assert choices() == expected
            observer = Trial(SimpleNamespace(directory=tmp_path / "observe", port=urlsplit(origin).port))
            try:
                oldest = ws.ordered_runs()[0]["id"]
                entry = next(row for row in rows if row["id"] == oldest)
                observer.manifest.write_text(json.dumps({"root": root, "entries": [
                    {"name": "archived reservation", "body": entry, "terms": ["received"]}]}))
                observer.record("ack", name="archived reservation", status=202)
                assert observer.observe(5) == 0
            finally:
                observer.client.close()
            assert not missing, ("Selector omitted accepted invocations after concurrent arrivals",
                                 [r["text"] for r in rows if r["id"] in missing])
    finally:
        page.close()
        ws.close()


@pytest.mark.parametrize("workers", [2, 3])
def test_independent_cloud_chat_behind_a_local_lane_waiter(tmp_path, monkeypatch, workers, record_property):
    """Measure head-of-line blocking with direct and managed admission."""
    first_entered, release = threading.Event(), threading.Event()
    submissions = []

    async def generate(self, messages, *_args, **_kwargs):
        text = str(messages)
        ticket = next(tag for tag in ("local-long", "local-next", "cloud-short") if tag in text)
        submissions.append(ticket)
        if ticket == "local-long":
            first_entered.set()
            assert await asyncio.to_thread(release.wait, 15)
        return final_reply(self, ticket)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = config_for(tmp_path)
    cfg = cfg.model_copy(update={"max_workers": workers, "local": cfg.local.model_copy(update={"max_inflight": 1})})
    ws = Workspace(cfg)
    try:
        with server_for(ws) as (client, origin):
            root = ws.index()["state_root_id"]
            long, following = body(root, text="local-long"), body(root, text="local-next")
            short = body(root, text="cloud-short", models={"general": "cloud"})
            assert post(client, origin, long).status_code == 202 and first_entered.wait(5)
            assert post(client, origin, following).status_code == 202

            def waiting():
                if ws.host.managed:
                    row = ws.chat(following["id"])[0]["scheduling"]
                    return row["status"] == "waiting" and row["position"] == 1
                local_lane = next(lane for lane in ws.inspect_os()["lanes"] if lane["name"] == "local")
                return local_lane["ordinary_waiters"] == 1

            wait_for(waiting)
            assert post(client, origin, short).status_code == 202
            if workers == 3 or ws.host.managed:
                wait_for(lambda: ws.chat(short["id"])[0]["answer"] == "cloud-short")
            else:
                # Let at least two admission polling intervals elapse behind the held head.
                time.sleep(0.7)
            state = ws.chat(short["id"])[0]["status"]
            record_property("cloud_before_local_release", state)
            view = ws.inspect_os()
            local = next(lane for lane in view["lanes"] if lane["name"] == "local")
            assert (local["held"], local["ordinary_waiters"]) == (1, 0 if ws.host.managed else 1)
            assert state == ("queued" if workers == 2 and not ws.host.managed else "completed")
            if ws.host.managed:
                assert not ws.inspect(following["id"])["processes"]
                assert submissions == ["local-long", "cloud-short"]
            elif workers == 2:
                assert not ws.inspect(short["id"])["processes"] and submissions == ["local-long"]
                cloud_lane = next(lane for lane in view["lanes"] if lane["name"] == "cloud")
                assert cloud_lane["held"] == 0
            release.set()
            for row in (long, following, short):
                wait_for(lambda: ws.chat(row["id"])[0]["answer"] == row["text"])
            assert sorted(submissions) == ["cloud-short", "local-long", "local-next"]
            assert not ws.inspect_os()["holds"]
    finally:
        release.set()
        ws.close()
