"""Chromium tests against the real loopback workspace and scripted inference."""

import asyncio
import os
import threading
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from test_ui_workspace import config_for, server_for

from polyinference.runtime.inference import HTTPInference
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
        result = page.evaluate(_RUN_CHAT, {"message": "Fixture", "model": INSTANT_MODEL})
        if instant_available:
            assert result["model"] == INSTANT_MODEL
            submission, = submissions
            assert submission["model"] == submission["model_slug"] == submission["requested_default_model"] == INSTANT_MODEL
        else:
            assert result["code"] == "models_unavailable"
            assert not submissions
    finally:
        page.close()


def test_single_tab_can_send_again_while_other_chat_runs(tmp_path, monkeypatch, browser):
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
            page.locator("#send[data-action=steer]").wait_for(timeout=7000)
            page.locator("#queue").wait_for()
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


def test_lost_browser_acknowledgement_is_confirmed_on_original_root(tmp_path, monkeypatch, browser):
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
            assert len(original.index()["runs"]) == 1
            [confirmation] = posts
            assert "private" not in confirmation and "Résumé" not in confirmation
    finally:
        original.close()
        page.close()


@pytest.mark.parametrize("width,height", [(1440, 900), (1280, 720), (1024, 600), (768, 600),
                                         (390, 844), (320, 568), (844, 390)])
def test_composer_actions_fit_with_long_draft_and_files(tmp_path, browser, width, height):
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
            assert page.locator("#scheduling").is_disabled()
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
