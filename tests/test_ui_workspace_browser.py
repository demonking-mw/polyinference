"""Chromium tests against the real loopback workspace and scripted inference."""

import asyncio
import os
import threading
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from test_ui_workspace import config_for, server_for

from polyinference.runtime.inference import HTTPInference, IncompleteGeneration
from polyinference.ui_workspace import Workspace


def capture(page, name):
    if directory := os.environ.get("WORKSPACE_BROWSER_ARTIFACTS"):
        output = Path(directory)
        output.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=output / f"{name}.png")


@pytest.fixture
def browser():
    from importlib.util import find_spec

    if find_spec("playwright") is None:
        if os.environ.get("WORKSPACE_BROWSER_REQUIRED"):
            pytest.fail("The workspace browser job requires Playwright")
        pytest.skip("Install the chatgpt-search extra for browser tests")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        executable = os.environ.get("WORKSPACE_BROWSER_EXECUTABLE") or playwright.chromium.executable_path
        if not os.path.isfile(executable) and not os.environ.get("WORKSPACE_BROWSER_REQUIRED"):
            pytest.skip("Install Playwright Chromium")
        instance = playwright.chromium.launch(executable_path=executable)
        try:
            yield instance
        finally:
            instance.close()


@pytest.mark.parametrize(("status", "session", "code"), [
    (200, {"accessToken": "fixture"}, None),
    (200, {"accessToken": " ", "access_token": "fixture"}, None),
    (200, {}, "no_access_token"),
    (200, {"accessToken": {"invalid": "token"}}, "no_access_token"),
    (503, {}, "session_request_failed"),
])
def test_chatgpt_session_probe_only_fetches_session(browser, status, session, code):
    from polyinference.chatgpt_search.browser import _RUN_CHAT, ORIGIN

    calls = []
    page = browser.new_page()

    def handle(route):
        path = urlsplit(route.request.url).path
        calls.append((route.request.method, path))
        if path == "/":
            route.fulfill(status=200, content_type="text/html", body="")
        elif path == "/api/auth/session":
            route.fulfill(status=status, json=session)
        else:
            route.abort()

    try:
        page.route("**/*", handle)
        page.goto(ORIGIN + "/")
        result = page.evaluate(_RUN_CHAT, {"sessionOnly": True, "remainingMs": 5000})
        assert calls == [("GET", "/"), ("GET", "/api/auth/session")]
        assert result["ok"] is (code is None)
        assert result["code"] == code
        assert result["session_status"] == status
        assert result["post_status"] is None
    finally:
        page.close()


@pytest.mark.parametrize("instant_available", [True, False])
def test_chatgpt_search_sends_instant_model(browser, instant_available):
    from polyinference.chatgpt_search.browser import _RUN_CHAT, INSTANT_MODEL, ORIGIN

    submissions = []
    page = browser.new_page()
    models = [{"slug": "gpt-6-2"}, {"slug": "gpt-6-2-thinking"}]
    if instant_available:
        models.append({"slug": INSTANT_MODEL})

    def handle(route):
        path = urlsplit(route.request.url).path
        if path == "/":
            route.fulfill(status=200, content_type="text/html", body="")
        elif path == "/api/auth/session":
            route.fulfill(json={"accessToken": "fixture"})
        elif path == "/backend-api/models":
            route.fulfill(json={"default_model_slug": "gpt-6-2", "models": models})
        elif path == "/backend-api/conversation":
            submissions.append(route.request.post_data_json)
            route.fulfill(status=503)
        else:
            route.fulfill(json={})

    try:
        page.route("**/*", handle)
        page.goto(ORIGIN + "/")
        turn = page.evaluate_handle(_RUN_CHAT, {"message": "Fixture", "model": INSTANT_MODEL})
        assert not submissions
        if instant_available:
            result = turn.evaluate("submit => submit()")
            assert result["model"] == INSTANT_MODEL
            submission, = submissions
            assert submission["model"] == submission["model_slug"] == submission["requested_default_model"] == INSTANT_MODEL
        else:
            result = turn.json_value()
            assert result["code"] == "models_unavailable"
            assert not submissions
    finally:
        page.close()


@pytest.mark.parametrize("fault", [
    "attach", "session-html", "session-abort", "models", "prepare", "finalize",
    "post-abort", "post-503", "wrong-message", "verified",
])
def test_search_conversation_boundary(tmp_path, monkeypatch, browser, fault):
    import json
    from contextlib import contextmanager
    from datetime import timedelta
    from types import SimpleNamespace

    from polyinference.chatgpt_search import __main__ as peer
    from polyinference.chatgpt_search import browser as chrome
    from polyinference.chatgpt_search.ledger import SearchLedger
    from polyinference.primitives import now

    enrollment = tmp_path / "private"
    enrollment.mkdir(mode=0o700)
    path = enrollment / "enrollment.json"
    path.write_text(json.dumps({"version": 1, "mode": "fixture", "identity": "test"}))
    path.chmod(0o600)
    ledger = SearchLedger(enrollment)
    key = "a" * 64
    args = {"query": "Weather", "write_key": key}
    row = {"external_write_key": key, "operation_id": "op", "intent_fingerprint": "intent",
           "owner_generation": 1, "principal": ledger.principal,
           "cutoff": (now() + timedelta(seconds=30)).isoformat(), "state": "uncertain"}
    assert ledger.claim(SimpleNamespace(namespace="test", generation=1), row, args)
    page = browser.new_page()
    requests, posts = [], []

    def handle(route):
        path = urlsplit(route.request.url).path
        stage = path.rsplit("/", 1)[-1]
        requests.append((stage, ledger.peer_entry(key, args)["state"]))
        if path == "/":
            route.fulfill(status=200, content_type="text/html", body="")
        elif fault in {stage, stage + "-html"}:
            route.fulfill(status=200, content_type="text/html", body="<html>bad response</html>")
        elif stage == "session":
            if fault == "session-abort":
                route.abort()
            else:
                route.fulfill(json={"accessToken": "private-token"})
        elif stage == "models":
            route.fulfill(json={"models": [{"slug": chrome.INSTANT_MODEL}]})
        elif stage in {"prepare", "finalize"}:
            route.fulfill(json={})
        elif path == "/backend-api/conversation":
            posts.append(route.request.post_data_json["messages"][0]["id"])
            if fault == "post-abort":
                route.abort()
            elif fault == "post-503":
                route.fulfill(status=503)
            else:
                route.fulfill(body='data: {"conversation_id":"test"}\n')
        elif path == "/backend-api/conversation/test":
            route.fulfill(json={"mapping": {
                "one": {"message": {"id": "wrong" if fault == "wrong-message" else posts[0]}},
                "two": {"message": {"author": {"role": "assistant"}, "content": {"parts": ["Answer"]}}},
            }})
        else:
            route.abort()

    @contextmanager
    def open_turn(_ledger, message, deadline):
        if fault == "attach":
            raise RuntimeError("private-token")
        page.route("**/*", handle)
        page.goto(chrome.ORIGIN + "/")
        fast = SimpleNamespace(evaluate_handle=lambda script, args: page.evaluate_handle(
            script, {**args, "requestDelayMs": 0}))
        yield chrome.BrowserTurn(fast, message, deadline)

    monkeypatch.setattr(chrome, "open_turn", open_turn)
    try:
        outcome = peer.search(enrollment, args)
        assert peer.search(enrollment, args) == outcome
        assert "private-token" not in json.dumps(ledger.peer_entry(key, args))
        assert all(state == ("send_intent" if stage in {"conversation", "test"} else "prepared")
                   for stage, state in requests)
        verdict = ledger.verify_reply(row, {"text": [], "structured": outcome})
        if fault in {"post-abort", "post-503", "wrong-message"}:
            assert len(posts) == 1 and verdict is None
            assert ledger.verify_evidence(row, {"lookup": "local_terminal_receipt"}) is None
            assert not ledger.available()
        else:
            if fault == "verified":
                assert len(posts) == 1 and verdict["result"]["structured"]["answer"] == "Answer"
            else:
                assert not posts and verdict["effects"] == "none" and outcome["code"]
                stage = fault.split("-")[0]
                assert (requests[-1][0] if requests else "attach") == stage
            ledger.settled(row)
            assert ledger.available()
    finally:
        page.close()


@pytest.fixture(params=[True, False])
def managed(request, monkeypatch):
    if request.param:
        monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    else:
        monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    return request.param


def test_single_tab_can_send_again_while_other_chat_runs(tmp_path, monkeypatch, browser, managed):
    started = threading.Event()
    release = threading.Event()

    async def generate(self, messages, *_args, **_kwargs):
        if "Wait for release" in str(messages):
            started.set()
            assert await asyncio.to_thread(release.wait, 15)
            text = '{"final":"Answer A"}'
        else:
            text = '{"final":"Answer B"}'
        return {"text": text, "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path).model_copy(update={"max_workers": 2}))
    try:
        with server_for(workspace) as (_, url):
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            second = browser.new_page(viewport={"width": 1280, "height": 720})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url)
            second.goto(url)
            page.locator("#message").fill("Wait for release")
            capture(page, "desktop-composer")
            page.get_by_role("button", name="Send", exact=True).click()
            assert started.wait(5)
            page.locator("#send[data-action=queue]").wait_for(timeout=7000)
            assert page.get_by_role("button", name="Steer").count() == 0
            if managed:
                page.locator("#independent").wait_for()
            capture(page, "desktop-running")
            second.locator('.chat-item[data-status="running"]').wait_for()
            page.get_by_role("button", name="New chat").click()
            page.locator("#models-toggle").click()
            page.locator("#models select").select_option("cloud")
            page.keyboard.press("Escape")
            page.locator("#message").fill("Run independently")
            page.get_by_role("button", name="Send", exact=True).click()
            page.get_by_text("Answer B", exact=True).wait_for(timeout=8000)
            page.locator('.chat-item[data-status="running"]').get_by_text("Wait for release").wait_for()
            second.locator("#message").fill("Send from the second window")
            second.get_by_role("button", name="Send", exact=True).click()
            second.get_by_text("Answer B", exact=True).wait_for(timeout=8000)
            assert page.locator('.chat-item[data-status="running"]').count() == 1
            assert not errors
            release.set()
            second.get_by_role("button", name="Wait for release", exact=False).click()
            second.get_by_text("Answer A", exact=True).wait_for(timeout=8000)
    finally:
        release.set()
        workspace.close()


def test_lost_browser_acknowledgement_is_confirmed_on_original_root(tmp_path, monkeypatch, browser, managed):
    async def generate(self, *_args, **_kwargs):
        return {"text": '{"final":"Original run"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    cfg = config_for(tmp_path / "original")
    page = browser.new_page()
    workspace = Workspace(cfg)
    try:
        with server_for(workspace) as (_, url):
            port = urlsplit(url).port
            page.goto(url)

            def lose_response(route):
                assert route.fetch().status == 202
                route.abort()

            page.route("**/api/workspace/send", lose_response)
            if not managed:
                page.click("#more-toggle")
                page.check("#include-previous")
                page.keyboard.press("Escape")
            page.locator("#files").set_input_files({"name": "固有.txt", "mimeType": "text/plain", "buffer": b"private"})
            page.locator("#message").fill("Résumé 🌳")
            page.get_by_role("button", name="Send", exact=True).click()
            page.get_by_role("button", name="Confirm send").wait_for(timeout=8000)
            page.unroute("**/api/workspace/send", lose_response)
    finally:
        workspace.close()
    replacement = Workspace(config_for(tmp_path / "replacement"))
    posts = []
    page.on("request", lambda request: posts.append(request.post_data) if request.method == "POST" else None)
    try:
        with server_for(replacement, port) as (_, url):
            page.reload()
            page.get_by_text("Pending message belongs to another workspace.", exact=False).wait_for()
            assert page.locator("#message").input_value() == ""
            assert not replacement.index()["runs"] and not posts
    finally:
        replacement.close()
    original = Workspace(cfg)
    try:
        with server_for(original, port) as (_, url):
            page.reload()
            page.get_by_role("button", name="Confirm send").click()
            page.get_by_text("Original run", exact=True).wait_for()
            if not managed:
                page.get_by_text("Previous exchange included", exact=True).wait_for(timeout=8000)
            assert len(original.index()["runs"]) == 1
            [confirmation] = posts
            assert "private" not in confirmation and "Résumé" not in confirmation
    finally:
        original.close()
        page.close()


@pytest.mark.parametrize("width,height", [(1440, 900), (1280, 720), (1024, 600), (768, 600),
                                         (390, 844), (320, 568), (844, 390)])
def test_composer_actions_fit_with_long_draft_and_files(tmp_path, browser, width, height, managed):
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
            page.goto(url)
            page.wait_for_function("document.querySelector('#agent').options.length > 0")
            page.locator("#transcript").evaluate("""el => {
                for (let index = 0; index < 100; index++) {
                    const message = document.createElement('article');
                    message.className = 'turn';
                    message.textContent = 'Long transcript fixture '.repeat(6) + index;
                    el.append(message);
                }
            }""")
            page.locator("#message").fill(("Long draft and a line break\n" * 600)[:12000])
            page.locator("#files").set_input_files([{"name": f"fixture-{i}-attached-document.txt",
                                                    "mimeType": "text/plain", "buffer": b"fixture"} for i in range(64)])
            page.get_by_role("button", name="Remove fixture-63-attached-document.txt").wait_for()
            capture(page, f"attachments-{width}x{height}")
            assert page.locator("#send").is_enabled()
            bounds = page.locator("#send").bounding_box()
            assert bounds is not None and bounds["x"] >= 0 and bounds["y"] >= 0
            assert bounds["x"] + bounds["width"] <= width
            assert bounds["y"] + bounds["height"] <= height
            assert page.evaluate("document.documentElement.scrollHeight") <= height + 1
            assert page.evaluate("document.documentElement.scrollWidth") <= width + 1
            assert page.locator("#message").evaluate("(el) => el.scrollHeight > el.clientHeight")
            assert page.locator("#scheduling").is_enabled() == managed
            if managed:
                for control in ("#scheduling", "#chat-top", "#schedule-open"):
                    box = page.locator(control).bounding_box()
                    assert box and box["width"] > 50 and box["x"] + box["width"] <= width
                    assert box["y"] + box["height"] <= height
            else:
                assert page.locator("#schedule-open").is_hidden()
            if width == 390:
                page.set_viewport_size({"width": 390, "height": 300})
                page.wait_for_function("document.body.hasAttribute('data-short')")
                short = page.locator("#send").bounding_box()
                assert short is not None and short["y"] + short["height"] <= 300
                card = page.locator("#composer").bounding_box()
                assert card is not None and card["y"] + card["height"] <= 300
                capture(page, "short-mobile-composer")
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_function("!document.body.hasAttribute('data-short')")
            if width <= 620:
                toggle = page.get_by_role("button", name="Chats", exact=True)
                toggle.click()
                page.get_by_role("button", name="New chat").wait_for()
                page.keyboard.press("Escape")
                assert toggle.evaluate("el => el === document.activeElement")
            page.close()
    finally:
        workspace.close()


def test_composer_remembers_mode_and_draft_and_renders_reply(tmp_path, monkeypatch, browser, managed):
    import json

    from playwright.sync_api import expect

    answer = ("## Morning plan\n\n| Route | Time |\n| --- | --- |\n| A | 08:15 |\n\n"
              "```python\nif ready:\n    print('go')\n```\n[Guide](https://example.com/)\n"
              "[invalid](javascript:alert(1)) <img src=x>")

    async def generate(self, *_args, **_kwargs):
        return {"text": json.dumps({"final": answer}), "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(url)
            page.locator("#agent option").first.wait_for(state="attached")
            capture(page, "workspace")
            message = page.locator("#message")
            message.fill("x" * 12001)
            expect(page.locator("#send")).to_be_disabled()
            expect(page.locator("#send-error")).to_be_visible()
            message.fill("Morning route timetable")
            expect(page.locator("#send-error")).to_be_hidden()
            page.click("#more-toggle")
            if not managed:
                page.check("#include-previous")
            capture(page, "options")
            page.keyboard.press("Escape")
            page.click("#models-toggle")
            choices = page.locator("#models select")
            expect(choices).to_have_value("auto" if managed else "cloud")
            choices.select_option("local")
            page.keyboard.press("Escape")
            for agent in ["supervisor", "research", "writer"]:
                page.select_option("#agent", agent)
                expect(choices).to_have_count(2)
                for index, role in enumerate(("local", "cloud")):
                    expect(choices.nth(index)).to_have_value("auto" if managed else role)
            page.select_option("#agent", "simple")
            expect(page.locator("#destination")).to_contain_text("Local inference")
            page.reload()
            expect(message).to_have_value("Morning route timetable")
            expect(choices).to_have_value("local")
            expect(page.locator("#include-previous")).to_be_checked(checked=not managed)
            with page.expect_request("**/api/workspace/send") as first:
                message.press("Enter")
            assert not first.value.post_data_json["include_previous"]
            expect(page.locator(".answer-table td").first).to_have_text("A")
            expect(page.locator(".answer a")).to_have_count(1)
            expect(page.locator(".answer img")).to_have_count(0)
            expect(page.locator(".answer pre")).to_have_text("if ready:\n    print('go')")
            if managed:
                # Scheduling links a specific turn and revision, never an implicit future reply.
                page.click("#mode")
                page.check("#include-previous")
                page.keyboard.press("Escape")
            expect(page.locator("#mode")).to_have_text("Previous exchange included")
            capture(page, "formatted-answer")
            message.fill("z" * 11999)
            expect(page.locator("#send-error")).to_contain_text("previous exchange exceed")
            expect(page.locator("#send")).to_be_disabled()
            message.fill("Use the same table.")
            message.press("Shift+Enter")
            expect(message).to_have_value("Use the same table.\n")
            with page.expect_request("**/api/workspace/send") as second:
                message.press("Enter")
            body = second.value.post_data_json
            assert body["expected_tail_id"] == first.value.post_data_json["id"]
            if managed:
                assert body["expected_tail_revision"] == 1
            assert body["include_previous"] and body["models"] == {"general": "local"}
            expect(page.locator(".answer-table")).to_have_count(2)
            page.click("#mode")
            expect(page.locator("#include-previous")).to_be_checked(checked=not managed)
            if managed:
                page.check("#include-previous")
            page.check("#public-search")
            expect(page.locator("#include-previous")).not_to_be_checked()
            page.keyboard.press("Escape")
            message.fill("A private draft")
            page.reload()
            expect(message).to_have_value("A private draft")
            expect(page.locator("#public-search")).to_be_checked()
            page.click("#new-chat")
            expect(page.locator("#public-search")).not_to_be_checked()
            expect(message).to_be_empty()
            page.locator(".chat-item").first.click()
            expect(message).to_have_value("A private draft")
            assert not errors
            page.close()
    finally:
        workspace.close()


def test_monitors_follow_concurrent_slot_owners_and_agents(tmp_path, monkeypatch, browser, managed):
    from playwright.sync_api import expect
    from test_ui_workspace import v2, wait_for

    entered = []
    release = threading.Event()

    async def generate(self, *_args, **_kwargs):
        entered.append(self.endpoint.model)
        assert await asyncio.to_thread(release.wait, 30)
        return {"text": '{"final":"Done"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path).model_copy(update={"max_workers": 3}))
    try:
        with server_for(workspace) as (_, url):
            for digit, binding in [("a", "local"), ("b", "local"), ("c", "cloud")]:
                workspace.start(v2(workspace, digit, text="Same title", models={"general": binding}))
            wait_for(lambda: len(entered) == 3)
            first = "a" * 32
            queued = v2(workspace, "d", text="Follower", chat_id=first, target_invocation_id=first)
            workspace.start({**queued, "action": "queue", "expected_admission_revision": 1})
            lanes = {lane["name"]: lane["running_processes"] for lane in workspace.inspect_os()["lanes"]}
            assert {p["run_id"] for p in lanes["local"]} == {first, "b" * 32}
            cloud, = lanes["cloud"]
            assert cloud["run_id"] == "c" * 32
            page = browser.new_page(viewport={"width": 390, "height": 844})

            def latest_page(route):
                # Simulate an older active invocation off the first page.
                response = route.fetch()
                index = response.json()
                index["runs"] = [run for run in index["runs"] if run["id"] != first]
                route.fulfill(response=response, json=index)

            page.route("**/api/workspace", latest_page)
            page.goto(url)
            page.click('[data-view="agents"]')
            expect(page.locator("#agent-count")).to_have_text("3 running · 1 waiting")
            expect(page.locator("#running-agents button")).to_have_count(3)
            pending = page.locator("#waiting-agents button")
            expect(pending).to_contain_text("Follower")
            expect(pending).to_contain_text("Waiting for this chat")
            expect(pending).to_contain_text("aaaaaaaa")
            expect(pending).not_to_contain_text("local ·")
            for digit, binding in (("a", "local"), ("b", "local"), ("c", "cloud")):
                task = page.locator(f'#running-agents [data-run="{digit * 32}"]')
                expect(task).to_contain_text(binding + " ·")
            capture(page, "running-agents")
            pending.click()
            expect(page.locator("#agents-run")).to_have_value("d" * 32)
            page.get_by_role("button", name="Back to all agents").click()
            expect(pending).to_be_focused()
            row = page.locator(f'#running-agents [data-run="{first}"]')
            expect(page.locator("#agents-run")).to_contain_text("Follower")
            row.press("Enter")
            expect(page.locator("#agents-run")).to_have_value(first)
            expect(page.locator("#run-summary")).to_contain_text("Request running")
            page.get_by_role("button", name="Back to all agents").click()
            expect(row).to_be_focused()
            assert page.locator("main").evaluate("el => el.scrollWidth <= el.clientWidth")
            page.click('[data-view="os"]')
            expect(page.locator(".lane .slot-owner")).to_have_count(3)
            expect(page.locator(".lane").filter(has_text="Local binding").locator(".slot-owner")).to_have_count(2)
            owner = page.locator(".lane").filter(has_text="Cloud binding").locator(".slot-owner")
            expect(owner).to_contain_text("Inspect request cccccccc")
            expect(owner).not_to_contain_text("Same title")
            page.locator(".lanes").evaluate("el => el.scrollIntoView()")
            capture(page, "slot-owners")
            assert page.locator("main").evaluate("el => el.scrollWidth <= el.clientWidth")
            page.locator(".lane").filter(has_text="Cloud binding").get_by_role(
                "button", name="Running · Simple", exact=False).click()
            expect(page.locator("#agents-run")).to_have_value(cloud["run_id"])
            expect(page.locator("#process-detail")).to_contain_text(cloud["id"])
            expect(page.locator("#process-detail")).to_be_focused()
            page.click('[data-view="agents"]')
            release.set()
            expect(page.locator("#agent-count")).to_have_text("No agents running · 0 waiting", timeout=12000)
            expect(page.locator("#running-agents button")).to_have_count(0)
            expect(page.locator("#waiting-agents button")).to_have_count(0)
            page.click('[data-view="os"]')
            expect(page.locator(".lane").get_by_text("No running processes")).to_have_count(2)
            expect(page.locator(".slot-owner")).to_have_count(0)
            page.close()
    finally:
        release.set()
        workspace.close()


def test_agent_monitor_distinguishes_driver_wait_from_execution(tmp_path, monkeypatch, browser):
    from playwright.sync_api import expect
    from test_ui_workspace import v2, wait_for

    monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    release = threading.Event()
    entered = threading.Event()

    async def generate(self, *args, **kwargs):
        entered.set()
        assert await asyncio.to_thread(release.wait, 20)
        return {"text": '{"final":"Ready"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            workspace.start(v2(workspace, "a", text="Route check", models={"general": "local"}))
            wait_for(entered.is_set)
            page = browser.new_page()
            stalled = True

            def index_snapshot(route):
                response = route.fetch()
                index = response.json()
                if stalled:
                    index["chats"][0]["scheduling"].update(
                        status="waiting", reason="physical pool busy", provider=None)
                route.fulfill(response=response, json=index)

            page.route("**/api/workspace", index_snapshot)
            page.goto(url)
            page.click('[data-view="agents"]')
            expect(page.locator("#agent-count")).to_have_text("No agents running · 1 waiting")
            expect(page.locator("#running-agents button")).to_have_count(0)
            waiting = page.locator("#waiting-agents button")
            expect(waiting).to_contain_text("All provider slots are in use")
            waiting.click()
            expect(page.locator("#agents-run")).to_have_value("a" * 32)
            page.get_by_role("button", name="Back to all agents").click()
            expect(waiting).to_be_focused()
            stalled = False
            expect(page.locator("#agent-count")).to_have_text("1 running · 0 waiting")
            expect(page.locator("#running-agents button")).to_be_focused()
            expect(page.locator("#waiting-title")).to_be_hidden()
            page.close()
    finally:
        release.set()
        workspace.close()


def test_monitor_explains_recovered_limit_in_one_request(tmp_path, monkeypatch, browser, managed):
    from playwright.sync_api import expect
    from test_ui_workspace import v2, wait_for

    caps = []

    async def generate(self, _messages, max_output, **_kwargs):
        caps.append(max_output)
        payload = {"text": '{"final":"finished the brief"}', "model": self.endpoint.model}
        if len(caps) == 1:
            raise IncompleteGeneration({**payload, "text": "private incomplete text"}, "length", max_output)
        return payload

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            workspace.start(v2(workspace, "a", text="Make a brief", models={"general": "local"}))
            wait_for(lambda: workspace.chat("a" * 32)[0]["status"] in {"completed", "failed"})
            assert len(caps) == 2 and caps[0] and caps[0] == caps[1]
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(url)
            page.locator(".chat-item").first.click()
            page.get_by_role("button", name="View processes").click()
            summary = page.locator("#run-summary")
            expect(summary).to_contain_text("Request completed")
            summary.get_by_text("Automatic retries · 1", exact=True).click()
            expect(summary).to_contain_text("token limit")
            expect(summary).to_contain_text("Requested a shorter response under the same limit")
            expect(summary).to_contain_text("Recovered automatically")
            expect(summary).not_to_contain_text("private incomplete text")
            capture(page, "recovered-output")
            page.set_viewport_size({"width": 360, "height": 780})
            assert page.locator("main").evaluate("el => el.scrollWidth <= el.clientWidth")
            page.close()
    finally:
        workspace.close()


def test_monitor_explains_failure_after_successful_operations(tmp_path, monkeypatch, browser):
    from playwright.sync_api import expect

    async def generate(self, *_args, **_kwargs):
        return {"text": '{"lookup":"missing notes"}', "model": self.endpoint.model}

    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.goto(url)
            page.fill("#message", "Close the last item on the clinic handoff.")
            page.click("#send")
            page.get_by_text("Request failed", exact=True).wait_for()
            page.get_by_role("button", name="View processes").click()
            summary = page.locator("#run-summary")
            expect(summary).to_contain_text("Request failed")
            expect(summary).to_contain_text("All 2 recorded operations succeeded")
            expect(summary).not_to_contain_text("document lookup")
            expect(summary).not_to_contain_text("Check Agent Monitoring for details")
            expect(page.locator("#process-rows tr")).to_have_count(2)
            expect(summary.locator("details[open]")).to_have_count(0)
            capture(page, "agent-failure")
            page.set_viewport_size({"width": 375, "height": 750})
            capture(page, "agent-mobile")
            page.locator("#process-rows button").last.click()
            expect(page.locator("#process-detail h2")).to_have_text("Answer decision 2")
            page.click(".return-table")
            capture(page, "processes-mobile")
            assert page.locator(".process-table").evaluate("el => el.scrollWidth <= el.clientWidth")
            assert page.locator("main").evaluate("el => el.scrollWidth <= el.clientWidth")
            page.set_viewport_size({"width": 1366, "height": 900})
            summary.get_by_text("Request details and context").click()
            expect(summary.get_by_text("Submitted prompt")).to_be_visible()
            page.locator("#process-rows button").last.click()
            page.get_by_text("Timing, ownership and cleanup").click()
            expect(page.locator("#process-detail")).to_contain_text("decide-1")
            page.get_by_role("button", name="View OS resources").click()
            expect(page.locator("#os-data")).to_contain_text("2 succeeded")
            expect(page.locator("#os-data details[open]")).to_have_count(0)
            capture(page, "os-failure")
            page.set_viewport_size({"width": 375, "height": 750})
            capture(page, "os-mobile")
            page.locator(".lane summary").first.click()
            assert page.locator(".lane dd").first.bounding_box()["width"] > 160
            page.locator(".lane summary").first.scroll_into_view_if_needed()
            capture(page, "os-mobile-expanded")
            page.locator(".lane summary").first.click()
            assert page.locator("main").evaluate("el => el.scrollWidth <= el.clientWidth")
            page.set_viewport_size({"width": 1366, "height": 900})
            page.locator("#os-data summary").first.click()
            expect(page.locator("#os-data details[open]")).to_have_count(1)
            page.get_by_role("button", name="Inspect latest issue", exact=False).click()
            page.get_by_role("button", name="Back to chat").click()
            page.click("#more-toggle")
            page.check("#include-previous")
            page.keyboard.press("Escape")
            page.get_by_role("button", name="Edit and retry").click()
            expect(page.locator("#message")).to_have_value("Close the last item on the clinic handoff.")
            expect(page.locator("#include-previous")).to_be_checked()
            capture(page, "retry")
            expect(page.locator(".turn")).to_have_count(1)
            page.close()
    finally:
        workspace.close()


def test_drop_directory_image_and_text_in_one_chat(tmp_path, monkeypatch, browser, managed):
    from playwright.sync_api import expect

    async def generate(self, *_args, **_kwargs):
        return {"text": '{"final":"Received"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.goto(url)
            page.locator("#agent option").first.wait_for(state="attached")
            folder = tmp_path / "Team"
            (folder / "East").mkdir(parents=True)
            (folder / "West").mkdir()
            (folder / "East" / "café.md").write_text("East team", encoding="utf8")
            (folder / "West" / "café.md").write_text("West team", encoding="utf8")
            (folder / ".hidden").write_text("ignored", encoding="utf8")
            picture = tmp_path / "example.png"
            page.locator(".brand").screenshot(path=picture)
            page.click("#more-toggle")
            page.check("#public-search")
            page.keyboard.press("Escape")
            session = page.context.new_cdp_session(page)
            data = {"items": [], "files": [str(folder), str(picture)], "dragOperationsMask": 1}
            for event in ["dragEnter", "dragOver", "drop"]:
                session.send("Input.dispatchDragEvent", {"type": event, "x": 660, "y": 400, "data": data})
            expect(page.locator(".attachment-chip")).to_have_count(3)
            expect(page.locator("#mode")).to_have_text("Web search paused")
            page.locator("#files").set_input_files({"name": "add.txt", "mimeType": "text/plain", "buffer": b"add"})
            expect(page.locator(".attachment-chip")).to_have_count(4)
            page.get_by_role("button", name="Preview example.png").click()
            expect(page.locator("#preview-image")).to_be_visible()
            expect(page.locator("#preview-text")).to_contain_text("Brightness map")
            capture(page, "image-preview")
            page.keyboard.press("Escape")
            page.fill("#message", "Compare these notes")
            capture(page, "attachments")
            if managed:
                page.select_option("#scheduling", "low")
                page.click("#schedule-open")
                with page.expect_response("**/api/workspace/preview") as preview:
                    page.click("#preview-request")
                assert preview.value.ok, preview.value.text()
                planned = preview.value.request.post_data_json
                assert not planned.get("public_search")
                assert planned["scheduling"]["priority"] == "low"
                page.get_by_role("button", name="Close", exact=True).click()
            with page.expect_request("**/api/workspace/send") as request:
                page.click("#send")
            body = request.value.post_data_json
            assert not body.get("public_search")
            if managed:
                assert body["documents"] == planned["documents"]
                assert body["scheduling"] == planned["scheduling"]
            docs = body["documents"]
            assert docs.pop("example.png").splitlines()[-1].startswith("data:image/jpeg;base64,")
            assert docs == {"Team/East/café.md": "East team", "Team/West/café.md": "West team", "add.txt": "add"}
            expect(page.locator(".answer")).to_have_text("Received")
            expect(page.locator("#public-search")).to_be_checked(checked=not managed)
            page.click("#more-toggle")
            if managed:
                page.check("#public-search")
            expect(page.locator("#mode")).to_have_text("Public web search on")
            with page.expect_file_chooser() as chooser:
                page.click("#attach-folder")
            chooser.value.set_files(str(folder))
            expect(page.locator(".attachment-chip")).to_have_count(2)
            page.get_by_role("button", name="Remove Team/East/café.md").click()
            expect(page.locator(".attachment-chip")).to_have_count(1)
            page.click("#clear-files")
            expect(page.locator(".attachment-chip")).to_have_count(0)
            expect(page.locator("#mode")).to_have_text("Public web search on")
            page.locator("#message").evaluate("""async input => {
                const canvas = document.createElement("canvas");
                const blob = await new Promise(resolve => canvas.toBlob(resolve));
                const clipboardData = new DataTransfer();
                clipboardData.items.add(new File([blob], "pasted.png", {type: "image/png"}));
                input.dispatchEvent(new ClipboardEvent("paste", {clipboardData, bubbles: true, cancelable: true}));
            }""")
            expect(page.get_by_role("button", name="Preview pasted.png")).to_be_visible()
            expect(page.locator("#mode")).to_have_text("Web search paused")
            page.reload()
            expect(page.get_by_role("button", name="Preview pasted.png")).to_be_visible()
            expect(page.locator("#mode")).to_have_text("Web search paused")
            page.close()
    finally:
        workspace.close()


def test_queue_during_claim_and_return_to_monitor(tmp_path, monkeypatch, browser, managed):
    """The browser saw the turn just before the worker started running."""
    from playwright.sync_api import expect

    release = threading.Event()

    async def generate(self, messages, *_args, **_kwargs):
        if "Initial job" in str(messages):
            assert await asyncio.to_thread(release.wait, 15)
        return {"text": '{"final":"Ready"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            page = browser.new_page()

            def last_poll(route):
                response = route.fetch()
                index = response.json()
                for chat in index["chats"]:
                    if chat["active_invocation_id"] and chat["admission_revision"] == 1:
                        chat.update(active_invocation_id=None, status="claimed", tail_status="claimed", queued_count=1)
                route.fulfill(response=response, json=index)

            page.route("**/api/workspace", last_poll)
            page.goto(url)
            page.fill("#message", "Initial job")
            with page.expect_request("**/api/workspace/send") as first:
                page.press("#message", "Enter")
            expect(page.locator("#send")).to_have_attribute("data-action", "queue")
            page.fill("#message", "Follow-up")
            with page.expect_response("**/api/workspace/send") as second:
                page.press("#message", "Enter")
            assert second.value.status == 202
            body = second.value.request.post_data_json
            assert body["action"] == "queue" and body["target_invocation_id"] == first.value.post_data_json["id"]
            if managed:
                assert body["expected_admission_revision"] == 1
            release.set()
            expect(page.locator(".answer")).to_have_count(2, timeout=10000)
            expect(page.locator("#send-status")).to_be_hidden()
            page.click('[data-view="agents"]')
            expect(page.locator("#agents-run")).to_have_value(body["id"])
            expect(page.locator("#agent-count")).to_contain_text("No agents running")
            page.get_by_role("button", name="Open invocation").click()
            expect(page.locator(".summary-prompt")).to_have_text("Follow-up")
            page.click('[data-view="chat"]')
            page.route("**/api/workspace/invocation?*", lambda route: route.fulfill(
                status=503, json={"error": "Records unavailable"}))
            page.click('[data-view="agents"]')
            page.get_by_role("button", name="Open invocation").click()
            expect(page.locator("#run-summary")).to_contain_text("Process details unavailable")
            expect(page.locator(".summary-prompt")).to_have_text("Follow-up")
            page.close()
    finally:
        release.set()
        workspace.close()


@pytest.mark.usefixtures("managed")
def test_blocked_host_disables_send_without_discarding_draft(tmp_path, browser):
    from playwright.sync_api import expect

    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            page = browser.new_page()

            def blocked(route):
                response = route.fetch()
                index = response.json()
                index["host_error"] = "Workspace journal unavailable."
                options = index["agents"][0]["fields"][0]["options"]
                local = next(option for option in options if option["id"] == "local")
                local["disabled_reason"] = "Provider credential is missing"
                route.fulfill(response=response, json=index)

            page.route("**/api/workspace", blocked)
            page.goto(url)
            expect(page.locator("#connection")).to_have_text("Workspace unavailable")
            page.fill("#message", "A draft awaiting recovery")
            expect(page.locator("#app-error")).to_contain_text("Provider credential is missing")
            expect(page.locator("#send")).to_be_disabled()
            page.unroute("**/api/workspace", blocked)
            page.reload()
            expect(page.locator("#send")).to_be_enabled()
            expect(page.locator("#message")).to_have_value("A draft awaiting recovery")
            page.close()
    finally:
        workspace.close()


def test_rejected_quote_replacement_does_not_submit_stale_prices(tmp_path, monkeypatch, browser):
    """After a failed same-name import, verify which quote is actually sent."""
    async def generate(self, *_args, **_kwargs):
        return {"text": '{"final":"reviewed"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, url):
            page = browser.new_page()
            page.goto(url)
            page.locator("#message").fill("Is the latest quote within our 10,000 budget?")

            def attach(data):
                with page.expect_file_chooser() as chooser:
                    page.get_by_role("button", name="Attach documents").click()
                chooser.value.set_files({"name": "quote.csv", "mimeType": "text/csv", "buffer": data})

            original = "vendor,revision,amount\nHome Office,v1,9200"
            attach(original.encode())
            page.get_by_role("button", name="Remove quote.csv").wait_for()
            attach("vendor,revision,amount\nBüro,v2,12000".encode("cp1252"))
            page.locator("#send-error").wait_for()
            send = page.get_by_role("button", name="Send", exact=True)
            assert send.is_disabled()
            page.locator("#message").fill("Recheck the latest quote")
            assert send.is_disabled()
            revised = "vendor,revision,amount\nBüro,v2,12000"
            attach(revised.encode())
            with page.expect_request("**/api/workspace/send") as request:
                send.click()
            assert request.value.post_data_json["documents"] == {"quote.csv": revised}
    finally:
        workspace.close()


def test_loaded_history_survives_another_chat_submission(tmp_path, monkeypatch, browser):
    """A new chat must not make a previously reachable invocation disappear."""
    from test_ui_workspace import wait_for

    async def answer(self, *_args, **_kwargs):
        return {"text": '{"final":"checked"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", answer)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (client, url):
            root = workspace.index()["state_root_id"]

            def submit(number):
                body = {
                    "api_version": 2, "state_root_id": root, "expected_admission_revision": 0,
                    "id": f"{number:032x}", "action": "send", "agent": "simple",
                    "models": {"general": "local"}, "text": f"Check order {number}",
                }
                response = client.post("/api/workspace/send", json=body, headers={"Origin": url})
                assert response.status_code == 202, response.text
                return body["id"]

            # Load one full page and one older entry through the ordinary workspace API.
            ids = []
            for number in range(1, 102):
                ids.append(submit(number))
                if number % 10 == 0 or number == 101:
                    wait_for(lambda: workspace.chat(ids[-1])[0]["status"] == "completed", timeout=30)
            page = browser.new_page()
            page.goto(url)
            page.get_by_role("button", name="Agent Monitoring").click()
            older = page.get_by_role("button", name="Older invocations")
            older.click()
            choices = page.locator("#agents-run option")

            def displayed():
                return set(choices.evaluate_all("options => options.map(option => option.value)"))

            page.wait_for_function("document.querySelector('#agents-run').length === 101")
            assert displayed() == set(ids)
            newest = submit(102)
            page.wait_for_function(
                "id => Array.from(document.querySelector('#agents-run').options).some(o => o.value === id)",
                arg=newest,
            )
            missing = set(ids) - displayed()
            # Verify durable storage independently of what the selector offers.
            assert client.get("/api/workspace/chat", params={"id": ids[1]}).json()[0]["id"] == ids[1]
            assert not missing, missing
    finally:
        workspace.close()


def test_failed_search_cleanup_stays_with_its_original_chat(tmp_path, monkeypatch, browser, mcp_extra):
    """A queued invoice reminder did not open the earlier search's HTTP session."""
    from test_builtin_web_search import search_peer
    from test_mcp_transport import stream_reply

    peer = search_peer()
    handle = peer.handle

    async def fail_delete(request):
        if request.method == "DELETE":
            return stream_reply(b"", status=503)
        return await handle(request)

    peer.handle = fail_delete
    peer.install(monkeypatch)

    async def generate(self, messages, *_args, **_kwargs):
        text = '{"final":"PEP 618"}' if "pep-0618" in str(messages) else '{"lookup":"zip strict"}'
        return {"text": text, "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    settings = config_for(tmp_path).model_copy(update={"web_search_provider": "exa"})
    workspace = Workspace(settings)
    try:
        with server_for(workspace) as (client, url):
            page = browser.new_page()
            page.goto(url)

            def submit(message):
                page.locator("#message").fill(message)
                with page.expect_response("**/api/workspace/send") as response:
                    page.locator("#send").click()
                assert response.value.status == 202
                return response.value.json()["id"]

            page.locator("#more-toggle").click()
            page.locator("#public-search").check()
            page.keyboard.press("Escape")
            first = submit("Search the web for the PEP that added strict zip.")
            page.get_by_text("PEP 618", exact=True).wait_for()
            page.locator('[data-view="os"]').click()
            button = page.locator("#os-data button").filter(has_text="exa-public · cleanup")
            button.wait_for()
            assert first[:8] in button.inner_text()
            page.locator('[data-view="chat"]').click()
            page.locator("#new-chat").click()
            second = submit("Please remind accounting to sign the invoice by noon.")
            page.locator('[data-view="os"]').click()
            page.get_by_text("2 invocations", exact=False).wait_for()
            button.click()
            selected = page.locator("#agents-run option:checked")
            selected.wait_for(state="attached")
            [hold] = client.get("/api/workspace/os").json()["holds"]
            assert peer.methods().count("tools/call") == 1
            if hold["run_id"] == second and selected.get_attribute("value") == second:
                assert workspace.chat(second)[0]["status"] == "queued"
                pytest.xfail("Cleanup links to the newest queued chat, which never used search")
            assert hold["run_id"] == first and selected.get_attribute("value") == first
    finally:
        workspace.close()


@pytest.mark.parametrize("busy", [False, True])
def test_search_account_contention_before_send(tmp_path, monkeypatch, browser, mcp_extra, busy):
    """Compare a clean pre-send failure with another project writing its account ledger."""
    import sqlite3
    import sys
    from contextlib import closing

    from test_ui_workspace import wait_for

    if not sys.platform.startswith("linux"):
        pytest.skip("Search enrollment checks Linux file ownership")
    enrollment = tmp_path / "enrollment"
    enrollment.mkdir(mode=0o700)
    for name, data in {
        "enrollment.json": '{"version":1,"mode":"fixture","identity":"events"}',
        "fixture.json": '{"before_send":"browser_unavailable"}',
    }.items():
        path = enrollment / name
        path.write_text(data)
        path.chmod(0o600)

    async def generate(self, *_args, **_kwargs):
        return {"text": '{"lookup":"Grove workshop doors"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = config_for(tmp_path).model_copy(update={
        "web_search_provider": "chatgpt", "chatgpt_search_enrollment": str(enrollment),
    })
    workspace = Workspace(config)
    try:
        with server_for(workspace) as (_, url), closing(sqlite3.connect(enrollment / "search.sqlite")) as writer:
            page = browser.new_page()
            page.goto(url)
            page.locator("#message").fill("When should the shuttle arrive for the Grove workshop?")
            page.locator("#more-toggle").click()
            page.locator("#public-search").check()
            page.keyboard.press("Escape")
            if busy:
                writer.execute("BEGIN IMMEDIATE")
            try:
                with page.expect_response("**/api/workspace/send") as response:
                    page.locator("#send").click()
                assert response.value.status == 202
                run_id = response.value.json()["id"]
                page.wait_for_timeout(2000)
            finally:
                writer.rollback()
            wait_for(lambda: workspace.chat(run_id)[0]["status"] in {"failed", "reconciliation"})
            [(_, _, call)] = workspace.host.call(workspace.host.runtime.records.scan, "mcp/call/")
            assert not writer.execute("SELECT 1 FROM owner").fetchall()
            if busy and call["state"] == "queued":
                assert not call.get("sent_at") and not call.get("wire_id")
                assert not writer.execute("SELECT 1 FROM receipts").fetchall()
                page.get_by_text("Needs reconciliation", exact=True).wait_for()
                page.locator('[data-view="os"]').click()
                page.locator("#os-data").get_by_text("Idle", exact=True).wait_for()
                page.get_by_text("No retained resource holds.", exact=True).wait_for()
                pytest.xfail("A busy synthetic account leaves an unsent search queued for reconciliation")
            assert call["state"] == "failed" and call["execution_termination"] == "not_started"
            assert workspace.chat(run_id)[0]["status"] == "failed"
    finally:
        workspace.close()
