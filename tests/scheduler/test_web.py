"""Offline Chromium checks of the managed workspace through its loopback API."""

import asyncio
import threading
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from test_ui_workspace import config_for, server_for, v2, wait_for
from test_ui_workspace_browser import (
    browser,  # noqa: F401
    capture,
)

from polyinference.primitives import canonical, digest, now
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler.routing import RoutingConfig
from polyinference.ui_workspace import Workspace


@pytest.fixture
def managed(tmp_path, monkeypatch, browser):  # noqa: F811
    monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    sent = []
    release = threading.Event()

    async def generate(self, messages, *args, **kwargs):
        sent.append(str(messages))
        if "Slow review" in str(messages):
            assert await asyncio.to_thread(release.wait, 30)
        if "Please update the count" in sent[-1] and len(sent) == 2:
            return {"text": '{"lookup":"note"}', "model": self.endpoint.model}
        return {"text": '{"final":"Verified reply"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    errors = []
    try:
        with server_for(workspace) as (_, origin):
            # The schedule assertions below use a 24-hour clock.
            page = browser.new_context(timezone_id="America/Toronto", locale="en-GB").new_page()
            page.set_default_timeout(7500)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(origin)
            page.locator("#schedule-open").wait_for()
            yield page, workspace, sent, release
            assert not errors
    finally:
        release.set()
        workspace.close()


def test_choosing_a_workspace_clears_public_search(tmp_path, browser, monkeypatch):  # noqa: F811
    monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    inputs = {"simple": ("optional", {"notes": {"label": "Research notes", "revision": "123"}})}
    workspace = Workspace(config_for(tmp_path), workspace_inputs=inputs)
    try:
        with server_for(workspace) as (_, origin):
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.goto(origin)
            page.locator("#schedule-open").wait_for()
            page.locator("#more-toggle").click()
            page.locator("#public-search").check()
            page.keyboard.press("Escape")
            page.locator("#workspace-input").select_option("notes")
            assert not page.locator("#public-search").is_checked()
            page.locator("#more-toggle").click()
            assert not page.locator("#search-option").is_visible()
            page.keyboard.press("Escape")
            page.locator("#workspace-input").select_option("")
            page.locator("#more-toggle").click()
            assert page.locator("#search-option").is_visible()
            assert not page.locator("#public-search").is_checked()
            page.close()
    finally:
        workspace.close()


def test_open_ended_schedule_edit_preserves_draft_and_rejects_second_tab(managed):
    page, workspace, sent, _ = managed
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#message").fill("Shift handover")
    page.locator("#schedule-open").click()
    start = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(start.strftime("%Y-%m-%dT07:15"))
    page.locator("[name=repeat]").select_option("daily")
    page.locator("[name=end]").select_option("until_cancelled")
    assert not page.locator("[name=count]").is_visible()
    page.locator("#preview-request").click()
    preview = page.locator(".schedule-preview")
    preview.get_by_text("Daily · Until cancelled", exact=True).wait_for()
    assert "Last start" not in preview.inner_text()
    assert "America/Toronto" in preview.inner_text()
    assert "08:15" in preview.locator("dt", has_text="Next expiry").locator("+ dd").inner_text(timeout=1200)
    assert "close the browser" in preview.inner_text()
    assert "latest due" in preview.inner_text()
    assert "on restart" in preview.inner_text()
    capture(page, "ongoing-series")
    page.get_by_role("button", name="Apply to draft").click()
    with page.expect_response("**/api/workspace/send") as submit:
        page.locator("#send").click()
    chat = submit.value.json()["chat_id"]
    page.locator("#transcript").get_by_text("Until cancelled", exact=False).wait_for()
    assert "Cancel occurrence" in page.locator("#transcript").inner_text()
    assert "Pause occurrence" in page.locator("#transcript").inner_text()
    assert "until you resume" in page.locator("#transcript").inner_text()
    capture(page, "series-actions")
    page.locator("#message").fill("Unrelated draft")
    other = page.context.new_page()
    other.set_default_timeout(7500)
    other.goto(page.url)
    other.locator(".chat-item").first.click()
    for tab in [page, other]:
        tab.locator("#transcript").get_by_role("button", name="Edit schedule").click()
        assert tab.locator("[name=end]").input_value() == "until_cancelled"
    page.locator("[name=repeat]").select_option("interval")
    page.get_by_label("Interval length").fill("8")
    page.locator("[name=end]").select_option("count")
    page.locator("[name=count]").fill("3")
    page.locator("#preview-request").click()
    preview.get_by_text("Every 8 hours × 3", exact=True).wait_for()
    assert "Last start" in preview.inner_text()
    assert "16:15" in preview.locator("dt", has_text="Next expiry").locator("+ dd").inner_text()
    assert "00:15" in preview.locator("dt", has_text="Last expiry").locator("+ dd").inner_text()
    capture(page, "series-edit")
    page.get_by_role("button", name="Save schedule").click()
    page.locator("#transcript").get_by_text("Every 8 hours · Occurrence 1", exact=False).wait_for()
    assert page.locator("#message").input_value() == "Unrelated draft"
    other.locator("[name=repeat]").select_option("weekly")
    other.get_by_role("button", name="Save schedule").click()
    other.locator("#schedule-error").get_by_text("schedule changed", exact=False).wait_for()
    assert other.locator("[name=repeat]").input_value() == "weekly"
    other.close()
    page.reload()
    page.locator("#transcript").get_by_role("button", name="Edit schedule").click()
    assert page.get_by_label("Interval length").input_value() == "8"
    assert page.locator("[name=count]").input_value() == "3"
    row, = workspace.chat(chat)
    assert row["id"] == chat and row["scheduling"]["series_revision"] == 2 and not sent


def test_repeating_shift_preview_and_cancellation_scope(managed):
    page, workspace, sent, _ = managed
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#message").fill("Shift handover")
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    start = tomorrow.strftime("%Y-%m-%dT07:15")
    page.locator("[name=release_at]").fill(start)
    repeat = page.locator("[name=repeat]")
    assert "Custom interval" in repeat.locator("option").all_text_contents()
    repeat.select_option("interval")
    page.get_by_label("Interval length").fill("8")
    page.get_by_label("Interval unit").select_option("hours")
    page.locator("[name=count]").fill("3")
    with page.expect_response("**/api/workspace/preview") as preview:
        page.locator("#preview-request").click()
    assert preview.value.ok, preview.value.text()
    assert preview.value.json()["scheduling"]["interval_minutes"] == 480
    page.locator(".schedule-preview").get_by_text("Every 8 hours × 3", exact=True).wait_for()
    assert "clock" in page.locator("#series-note").inner_text()
    preview_table = page.locator(".schedule-preview")
    assert "15:15" in preview_table.locator("dt", has_text="Next start").locator("+ dd").inner_text()
    assert "23:15" in preview_table.locator("dt", has_text="Last start").locator("+ dd").inner_text()
    assert "occurrence 1" in preview_table.inner_text().lower()
    assert not workspace.index()["runs"] and not sent
    page.get_by_role("button", name="Apply to draft").click()
    assert "Every 8 hours × 3" in page.locator("#send-status").inner_text()
    page.locator("#schedule-open").click()
    assert page.get_by_label("Interval length").input_value() == "8"
    assert page.get_by_label("Interval unit").input_value() == "hours"
    repeat.select_option("daily")
    assert not page.get_by_label("Interval length").is_visible()
    repeat.select_option("interval")
    page.get_by_label("Interval unit").select_option("minutes")
    page.get_by_label("Interval length").fill("30")
    page.get_by_role("button", name="Apply to draft").click()
    with page.expect_response("**/api/workspace/send") as submit:
        page.locator("#send").click()
    assert submit.value.status == 202
    chat = submit.value.json()["chat_id"]
    turn = page.locator("#transcript .turn")
    turn.get_by_text("Every 30 minutes · Occurrence 1", exact=False).wait_for()
    assert turn.get_by_text("Auto → Mid", exact=True).count() == 1
    assert page.locator("#transcript").evaluate("el => el.scrollWidth === el.clientWidth")
    page.once("dialog", lambda dialog: dialog.accept())
    turn.get_by_role("button", name="Cancel occurrence", exact=True).click()
    turn.nth(1).get_by_text("Every 30 minutes · Occurrence 2", exact=False).wait_for()
    assert "Only this occurrence cancelled" in turn.first.inner_text()
    assert "Series cancelled" not in turn.first.inner_text()
    first, following = workspace.chat(chat)
    a, b = (datetime.fromisoformat(r["scheduling"]["release_at"]) for r in (first, following))
    assert b - a == timedelta(minutes=30)
    page.once("dialog", lambda dialog: dialog.accept())
    turn.nth(1).get_by_role("button", name="Cancel series").click()
    turn.nth(1).get_by_text("Series cancelled", exact=False).wait_for()
    assert not sent
    page.locator("[data-view=os]").click()
    page.get_by_role("heading", name="Scheduled work · 0 outstanding", exact=False).wait_for()
    card = page.locator("#os-view .schedule-item").first
    card.locator("summary").click()
    assert "Every 30 minutes" in card.inner_text()
    assert "Series cancelled" in card.inner_text()


def test_preview_schedule_edit_prioritize_pause_resume_and_cancel(managed):
    page, workspace, sent, _ = managed
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.locator("#scheduling").input_value() == "auto"
    assert page.locator("#scheduling option").all_text_contents() == ["Auto", "Low", "Mid", "High", "Top"]
    page.locator("#message").fill("Draft the next handover")
    page.locator("#schedule-open").click()
    assert "leave time for the reply" in page.locator(".schedule-options").inner_text()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT09:00"))
    page.locator("[name=target_at]").fill(tomorrow.strftime("%Y-%m-%dT10:00"))
    page.locator("[name=repeat]").select_option("daily")
    page.locator("[name=count]").fill("3")
    with page.expect_response("**/api/workspace/preview") as preview:
        page.locator("#preview-request").click()
    assert preview.value.ok, preview.value.text()
    page.locator(".schedule-preview").get_by_text("No provider or tool contacted.", exact=False).wait_for()
    expiry = preview.value.json()["window"]["expires_at"]
    page.locator(".schedule-preview").get_by_text("Hard expiry includes", exact=False).wait_for()
    assert page.locator(".schedule-preview dt", has_text="Hard expiry").locator("+ dd").inner_text() != "—"
    assert not workspace.index()["runs"] and not sent
    page.get_by_role("button", name="Apply to draft").click()
    summary = page.locator("#send-status").inner_text()
    assert "Starts" in summary and summary.count("Desired finish") == 1
    assert "10:00" in summary
    with page.expect_response("**/api/workspace/send") as response:
        page.locator("#send").click()
    assert response.value.status == 202, response.value.text()
    request = response.value.request.post_data_json
    assert request["scheduling"]["timezone"] == "America/Toronto"
    assert request["scheduling"]["count"] == 3
    chat = response.value.json()["chat_id"]
    assert workspace.chat(chat)[0]["scheduling"]["cutoff"] == expiry
    turn = page.locator("#transcript .turn")
    turn.get_by_text("Desired finish", exact=False).wait_for()
    assert "Auto → Mid" in turn.locator(".reply-heading").inner_text()
    assert "Desired finish" not in page.locator("#send-status").inner_text()
    turn.get_by_role("button", name="Edit queued request").click()
    page.get_by_text("this occurrence and all remaining repeats", exact=False).wait_for()
    page.get_by_label("Corrected message").fill("Draft the revised handover")
    page.get_by_role("button", name="Apply correction").click()
    turn.get_by_text("Draft the revised handover", exact=True).wait_for()
    with page.expect_response("**/api/workspace/scheduler") as paused:
        turn.get_by_role("button", name="Pause occurrence", exact=True).click()
    turn.get_by_role("button", name="Resume occurrence", exact=True).wait_for()
    assert "Projected expiry" in turn.inner_text()
    assert "America/Toronto" in turn.inner_text()
    assert paused.value.json()["message"] == "Paused."
    assert "Resume to continue" not in turn.inner_text()
    assert "Time limits still apply" in turn.inner_text()
    assert "later runs can proceed" in turn.inner_text()
    capture(page, "series-paused")
    turn.get_by_role("button", name="Resume occurrence", exact=True).click()
    turn.get_by_role("button", name="Pause occurrence", exact=True).wait_for()
    page.locator("#chat-top").click()
    turn.locator(".top-priority").wait_for()
    page.locator("#toggle-chats").click()
    page.locator(".chat-item.has-top").wait_for()
    page.reload()
    page.locator("#toggle-chats").click()
    page.locator(".chat-item.has-top").click()
    turn.get_by_role("button", name="Change priority").click()
    page.locator("dialog").get_by_role("button", name="Low").click()
    turn.get_by_role("button", name="Change priority · Low").wait_for()
    page.locator("[data-view=os]").click()
    card = page.locator("#os-view .schedule-item")
    card.locator("summary").click()
    heading = card.locator("summary").text_content()
    assert heading.count("Scheduled") == 1 and "09:00" in heading
    card.get_by_text("Estimated step finish").wait_for()
    assert "Shared provider quotas and external workloads are unavailable" not in page.locator("#os-view").inner_text()
    assert "handover" not in card.inner_text()
    page.get_by_role("button", name="Show chat titles").click()
    card.locator("strong", has_text="handover").first.wait_for()
    assert card.get_attribute("open") is not None
    page.get_by_role("button", name="Outstanding only").click()
    page.get_by_role("button", name="Hide chat titles").click()
    assert "handover" not in card.inner_text()
    card.get_by_text("Sent", exact=True).wait_for()
    card.get_by_role("button", name="View processes").click()
    page.locator("#agents-view .schedule-item[open]").get_by_text("Eligible", exact=True).wait_for()
    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_response("**/api/workspace/scheduler") as cancelled:
        page.locator("#agents-view").get_by_role("button", name="Cancel series").click()
    assert cancelled.value.ok, cancelled.value.text()
    assert workspace.chat(chat)[0]["text"] == "Draft the revised handover"
    page.locator("[data-view=os]").click()
    page.get_by_role("heading", name="Scheduled work · 0 outstanding", exact=False).wait_for()
    assert card.count() == 0
    page.get_by_role("button", name="Outstanding only").click()
    card.get_by_text("Cancelled", exact=True).wait_for()
    assert not sent


def test_overrun_explains_the_missing_finish_estimate_until_completion(managed):
    page, workspace, sent, release = managed
    page.locator("#message").fill("Slow review")
    page.locator("#send").click()
    wait_for(lambda: len(sent) == 1)
    gate = workspace.host.dispatcher
    saved = gate.clock
    try:
        page.locator("[data-view=os]").click()
        card = page.locator("#os-view .schedule-item")
        card.locator("summary").click()
        finish = card.locator("dt", has_text="Estimated step finish").locator("+ dd")
        assert ":" in finish.inner_text()
        workspace.host.call(lambda: setattr(gate, "clock", lambda: saved() + timedelta(minutes=5)))
        wait_for(lambda: workspace.host.call(workspace.host.monitor)["items"][0]["estimated_finish"] is None)
        card.get_by_text("Still running · finish time unknown", exact=True).wait_for()
    finally:
        workspace.host.call(lambda: setattr(gate, "clock", saved))
        release.set()
    card.get_by_text("Completed", exact=True).first.wait_for()
    assert "Still running" not in card.inner_text()
    assert len(sent) == 1


def test_scheduled_files_are_visible_in_the_draft_and_correction_only(managed):
    page, workspace, sent, _ = managed
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#message").fill("Draft event reminder")
    page.locator("#files").set_input_files([
        {"name": name, "mimeType": "text/plain", "buffer": b"private roster"}
        for name in ("east roster.txt", "entry & map.txt")
    ])
    page.get_by_role("button", name="Remove entry & map.txt").wait_for()
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT09:00"))
    dialog = page.get_by_role("dialog")
    for name in ("east roster.txt", "entry & map.txt"):
        assert name in dialog.inner_text()
    assert "private roster" not in dialog.inner_text()
    with page.expect_response("**/api/workspace/preview") as preview:
        page.locator("#preview-request").click()
    assert preview.value.ok
    dialog.get_by_text("No provider or tool contacted.", exact=False).wait_for()
    assert "east roster.txt" in dialog.locator(".schedule-preview").inner_text()
    assert dialog.inner_text().count("east roster.txt") == 1
    page.locator("[name=target_at]").fill(tomorrow.strftime("%Y-%m-%dT10:00"))
    assert dialog.inner_text().count("east roster.txt") == 1
    assert not dialog.locator(".schedule-preview").is_visible()
    dialog.get_by_role("button", name="Apply to draft").click()
    with page.expect_response("**/api/workspace/send") as response:
        page.locator("#send").click()
    assert response.value.status == 202
    page.locator("#transcript").get_by_role("button", name="Edit queued request").click()
    for name in ("east roster.txt", "entry & map.txt"):
        assert name in dialog.inner_text()
    assert "private roster" not in dialog.inner_text()
    assert "Cancel" in dialog.inner_text()
    dialog.get_by_role("button", name="Discard correction").click()
    page.locator("[data-view=os]").click()
    card = page.locator("#os-view .schedule-item")
    card.locator("summary").click()
    card.get_by_text("Input version", exact=True).wait_for()
    assert "east roster" not in card.inner_text() and "private roster" not in card.inner_text()
    assert len(workspace.index()["runs"]) == 1 and not sent


def test_calendar_monitor_pages_and_filters_without_leaking_chat_titles(managed):
    page, workspace, _, _ = managed
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#message").fill("Bluebird stock sheet")
    page.locator("#send").click()
    page.get_by_text("Verified reply", exact=True).wait_for()
    actual = workspace.host.call(workspace.host.monitor)["items"][0]
    # Exercise a full monitoring response without creating thousands of
    # synthetic conversations, making provider calls, or changing host state.
    items = [dict(actual, id=f"{i:08d}", chat_id=f"other-{i}", title=f"Simple · {i:08d}",
                  status="scheduled", routes=[], actions=[]) for i in range(4095)]
    page.route("**/api/workspace/scheduler?state_root_id=*", lambda route: route.fulfill(
        json={"enabled": True, "items": [*items, actual]}))

    def full_calendar(route):
        index = route.fetch().json()
        index["chats"][0].update(queued_count=len(items), queued_invocations=[
            dict(id=item["id"], title=item["title"], agent="simple", status="scheduled",
                 release_at="2027-09-10T13:00:00Z") for item in items[:64]
        ])
        route.fulfill(json=index)

    page.route("**/api/workspace", full_calendar)
    page.locator("[data-view=agents]").click()
    page.get_by_text("No agents running · 4,095 waiting", exact=True).wait_for()
    waiting = page.locator("#waiting-agents button")
    assert waiting.count() == 64
    assert "Scheduled for" in waiting.first.inner_text()
    page.get_by_role("button", name="4,031 more waiting · View all in OS Monitoring").click()
    panel = page.locator("#os-view .schedule-list")
    panel.get_by_text("1–75 of 4096", exact=True).wait_for()
    cards = panel.locator(".schedule-item")
    assert cards.count() == 75
    panel.get_by_role("button", name="Next page").click()
    panel.get_by_text("76–150 of 4096", exact=True).wait_for()
    assert "00000075" in cards.first.inner_text()
    panel.get_by_role("button", name="Previous page").click()
    query = panel.get_by_role("searchbox", name="Filter scheduled work")
    query.fill("bluebird")
    panel.get_by_text("No matches", exact=True).wait_for()
    panel.get_by_role("button", name="Show chat titles").click()
    cards.get_by_text("Bluebird", exact=False).first.wait_for()
    assert cards.count() == 1
    panel.get_by_role("button", name="Hide chat titles").click()
    assert not query.input_value() and "Bluebird" not in panel.inner_text()
    query.fill(actual["id"])
    cards.first.locator("summary").click()
    assert cards.count() == 1 and cards.first.is_visible()
    panel.get_by_role("button", name="Outstanding only").click()
    panel.get_by_text("No matches", exact=True).wait_for()
    query.fill("Scheduled")
    panel.get_by_text("1–75 of 4095", exact=True).wait_for()
    assert panel.evaluate("el => el.scrollWidth === el.clientWidth")


@pytest.mark.parametrize("view", ["os", "agents"])
def test_returning_to_a_monitor_waits_for_the_new_receipt(managed, view):
    page, _, sent, _ = managed
    page.locator("#message").fill("Collect the latest sheet")
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT09:00"))
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#send").click()
    page.get_by_role("button", name="Pause", exact=True).click()
    page.get_by_role("button", name="Resume", exact=True).wait_for()
    select = page.locator(f"[data-view={view}]")

    def open_monitor():
        select.click()
        if view == "agents":
            page.get_by_role("button", name="Open invocation").click()

    open_monitor()
    panel = page.locator(f"#{view}-view .schedule-list")
    if view == "os":
        panel.get_by_role("searchbox").fill("Simple")
        panel.locator("summary").first.click()
    panel.get_by_role("button", name="Resume", exact=True).wait_for()
    page.locator("[data-view=chat]").click()
    page.get_by_role("button", name="Resume", exact=True).click()
    page.get_by_role("button", name="Pause", exact=True).wait_for()
    held = []
    page.route("**/api/workspace/scheduler?state_root_id=*", lambda route: held.append(route), times=1)
    try:
        with page.expect_request("**/api/workspace/scheduler?state_root_id=*"):
            open_monitor()
        page.get_by_text("Refreshing scheduler status…", exact=True).filter(visible=True).wait_for()
        assert not panel.is_visible()
    finally:
        for route in held:
            route.continue_()
    panel.get_by_role("button", name="Pause", exact=True).wait_for()
    if view == "os":
        assert panel.get_by_role("searchbox").input_value() == "Simple"
    assert not sent


def test_live_reservation_does_not_count_as_reported_usage(managed):
    page, _, sent, release = managed
    page.locator("#message").fill("Slow review")
    page.locator("#send").click()
    wait_for(lambda: len(sent) == 1)
    page.locator("[data-view=os]").click()
    card = page.locator("#os-view .schedule-item")
    card.locator("summary").click()
    card.get_by_text("Reserved tokens", exact=True).wait_for()
    reported = card.locator("dt", has_text="Reported tokens").locator("+ dd")
    assert reported.inner_text() == "Unknown"
    release.set()
    card.get_by_text("Estimated tokens (unreported)", exact=True).wait_for()
    assert card.get_by_text("Reserved tokens", exact=True).count() == 0
    assert reported.inner_text() == "Unknown"


@pytest.mark.parametrize("receipt", ["accepted", "another_chat", "lost", "reload", "rejected"])
def test_top_immediately_after_send_follows_only_the_accepted_receipt(managed, receipt):
    page, workspace, sent, release = managed
    held = []
    page.route("**/api/workspace/send", lambda route: held.append(route), times=1)
    page.locator("#message").fill("Slow review")
    page.locator("#scheduling").select_option("low")
    with page.expect_request("**/api/workspace/send"):
        page.locator("#send").click()
    page.locator("#send[data-action=confirm]").wait_for()
    top = page.locator("#chat-top")
    try:
        assert top.is_enabled()
        top.click()
        assert "pending" in top.inner_text().lower()
        assert held[0].request.post_data_json["scheduling"]["priority"] == "low"
        if receipt == "another_chat":
            page.locator("#new-chat").click()
            assert page.locator("#scheduling").input_value() == "auto"
        if receipt == "rejected":
            held.pop().fulfill(status=409, json={"error": "Draft changed", "code": "chat_changed"})
            page.locator("#send[data-action=send]").wait_for()
            assert top.is_enabled() and "pending" not in top.inner_text().lower()
            page.locator("#send").click()
            page.get_by_role("button", name="Change priority · Low").wait_for()
            assert len(workspace.index()["runs"]) == 1
            return
        if receipt in {"lost", "reload"}:
            assert held[0].fetch().status == 202
            held.pop().abort()
            page.get_by_role("button", name="Confirm send").wait_for()
            if receipt == "reload":
                page.reload()
                page.get_by_role("button", name="Confirm send").wait_for()
                assert "pending" in top.inner_text().lower()
        with page.expect_response("**/api/workspace/scheduler") as promoted:
            if receipt in {"lost", "reload"}:
                page.get_by_role("button", name="Confirm send").click()
            else:
                held.pop().continue_()
        assert promoted.value.ok
        assert promoted.value.request.post_data_json["action"] == "top"
        assert "1 request in this chat" in promoted.value.json()["message"]
        if receipt == "another_chat":
            assert page.locator("#scheduling").input_value() == "auto"
            page.locator(".chat-item.has-top").click()
        page.get_by_role("button", name="Change priority · Top").wait_for()
        release.set()
        page.get_by_text("Verified reply", exact=True).wait_for()
        assert len(sent) == len(workspace.index()["runs"]) == 1
    finally:
        for route in held:
            route.abort()
        release.set()


def test_new_chat_waits_for_a_queue_target_before_offering_queue(managed):
    page, workspace, sent, release = managed
    held = []

    def first_send(route):
        # The receipt arrives before the chat appears in the next index.
        page.route("**/api/workspace", lambda poll: held.append(poll))
        route.continue_()

    page.route("**/api/workspace/send", first_send, times=1)
    try:
        page.fill("#message", "Slow review")
        with page.expect_response("**/api/workspace/send") as receipt:
            page.press("#message", "Enter")
        chat = receipt.value.json()["chat_id"]
        page.fill("#message", "Follow-up")
        send = page.locator("#send")
        assert send.is_disabled()
        assert send.get_attribute("data-action") == "refreshing"
        status = page.locator("#send-status").inner_text()
        assert "Last request accepted" in status and "Updating chat" in status
        assert "draft is unsent" in status
        assert page.locator("#mode").inner_text() == "No earlier replies included"
        page.press("#message", "Enter")
        assert page.input_value("#message") == "Follow-up"
        assert len(workspace.chat(chat)) == 1
        page.unroute("**/api/workspace")
        while held:
            held.pop().continue_()
        page.locator("#send[data-action=queue]:enabled").wait_for()
        with page.expect_response("**/api/workspace/send") as queued:
            page.press("#message", "Enter")
        assert queued.value.status == 202
        body = queued.value.request.post_data_json
        assert body["action"] == "queue"
        assert body["target_invocation_id"] == receipt.value.request.post_data_json["id"]
        assert len(workspace.chat(chat)) == 2
        release.set()
        page.locator(".answer").nth(1).wait_for()
        assert len(sent) == 2
    finally:
        for route in held:
            route.abort()
        release.set()


@pytest.mark.parametrize("earlier", ["pause", "top"])
def test_top_on_pending_queue_is_distinct_from_a_slow_first_receipt(managed, earlier):
    page, workspace, sent, release = managed
    page.locator("#message").fill("Slow review")
    page.locator("#send").click()
    wait_for(lambda: len(sent) == 1)
    page.locator("#send[data-action=queue]").wait_for()
    held = []
    page.route("**/api/workspace/scheduler", lambda route: held.append(route) if not held else route.continue_())
    page.route("**/api/workspace/send", lambda route: held.append(route))
    top = page.locator("#chat-top")
    try:
        with page.expect_request("**/api/workspace/scheduler"):
            (page.get_by_role("button", name="Pause", exact=True) if earlier == "pause" else top).click()
        prior = held[0].fetch()
        assert prior.ok and held[0].request.post_data_json["action"] == earlier
        page.locator("#message").fill("Another request for this desk")
        page.locator("#scheduling").select_option("low")
        with page.expect_request("**/api/workspace/send"):
            page.locator("#send").click()
        page.locator("#send[data-action=confirm]").wait_for()
        top.click()
        assert "pending" in top.inner_text().lower()
        with page.expect_response("**/api/workspace/scheduler", timeout=3500) as promoted:
            held.pop().continue_()
        assert promoted.value.ok, promoted.value.text()
        assert promoted.value.request.post_data_json["action"] == "top"
        assert "2 requests in this chat" in promoted.value.json()["message"]
        chat = promoted.value.request.post_data_json["chat_id"]
        assert [r["scheduling"]["priority"] for r in workspace.chat(chat)] == ["top", "top"]
        with page.expect_response("**/api/workspace/scheduler"):
            held.pop().fulfill(response=prior)
        page.locator(".turn").nth(1).get_by_role("button", name="Change priority · Top").wait_for()
        assert len(sent) == 1
    finally:
        for route in held:
            route.abort()
        release.set()


def test_running_priority_and_late_edit_do_not_create_an_extra_turn(managed):
    page, workspace, sent, release = managed
    page.locator("#message").fill("Slow review")
    page.locator("#send").click()
    page.locator("#send[data-action=queue]").wait_for()
    page.locator("#chat-top").click()
    page.locator(".turn .top-priority").wait_for()
    assert page.get_by_role("button", name="Steer this request").count() == 0
    page.locator("#message").fill("Continue with the original facts")
    page.locator("#more-toggle").click()
    page.locator("#include-previous").check()
    page.keyboard.press("Escape")
    with page.expect_response("**/api/workspace/send") as response:
        page.locator("#send").click()
    assert response.value.status == 202, response.value.text()
    request = response.value.request.post_data_json
    assert request["action"] == "queue"
    assert request["expected_tail_id"] == request["target_invocation_id"]
    assert request["expected_tail_revision"] == 1
    page.get_by_role("button", name="Edit queued request").click()
    page.get_by_label("Corrected message").fill("A late correction")
    release.set()
    wait_for(lambda: len(sent) == 2)
    with page.expect_response("**/api/workspace/scheduler") as response:
        page.get_by_role("button", name="Apply correction").click()
    assert not response.value.ok
    assert page.get_by_label("Corrected message").input_value() == "A late correction"
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Review correction").click()
    assert page.get_by_label("Corrected message").input_value() == "A late correction"
    page.get_by_role("button", name="Discard correction").click()
    page.get_by_text("Verified reply", exact=True).nth(1).wait_for()
    assert len(workspace.index()["runs"]) == len(sent) == 2
    assert "A late correction" not in str(sent)
    assert page.locator("#send-status").is_hidden()


def test_overdue_repeating_request_answers_once_then_allows_cancelling_series(managed):
    page, workspace, sent, _ = managed
    page.set_viewport_size({"width": 320, "height": 568})
    page.locator("#message").fill("Repeat the daily standup review")
    page.locator("#schedule-open").click()
    start = datetime.now(ZoneInfo("America/Toronto")) - timedelta(hours=1)
    page.locator("[name=release_at]").fill(start.strftime("%Y-%m-%dT%H:%M"))
    page.locator("[name=target_at]").fill((start + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M"))
    page.locator("[name=repeat]").select_option("daily")
    page.locator("[name=count]").fill("3")
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#send").click()
    page.get_by_text("Verified reply", exact=True).wait_for()
    page.get_by_text("Finish target missed", exact=True).wait_for()
    page.get_by_text("Occurrence 2 · 1 remaining", exact=False).wait_for()
    assert page.locator("#transcript").evaluate("el => el.scrollWidth === el.clientWidth")
    assert page.get_by_role("button", name="Cancel series").count() == 1
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Cancel series").click()
    page.get_by_role("button", name="Cancel series").wait_for(state="hidden")
    [future, completed] = workspace.index()["runs"]
    assert future["status"] == "cancelled" and completed["status"] == "completed"
    assert len(sent) == 1
    assert page.get_by_text("Finish target missed", exact=True).count() == 1
    assert " remaining" not in page.locator("#transcript").inner_text()
    assert "Series cancelled" in page.locator("#transcript").inner_text()
    page.locator("[data-view=os]").click()
    cards = page.locator("#os-view .schedule-item")
    cards.nth(0).locator("summary").click()
    cards.nth(0).get_by_text("Withdrawn", exact=True).wait_for()
    assert cards.nth(0).get_by_text("Since scheduled start", exact=True).count() == 0
    cards.nth(1).locator("summary").click()
    assert " ms" in cards.nth(1).inner_text()
    cards.nth(1).get_by_text("Estimated tokens (unreported)", exact=True).wait_for()
    cards.nth(1).get_by_text("Since scheduled start", exact=True).wait_for()
    cards.nth(1).get_by_text("Finished", exact=True).wait_for()
    assert cards.nth(1).get_by_text("Reserved tokens", exact=True).count() == 0
    assert cards.nth(1).locator("summary").first.inner_text().count("Completed") == 1
    page.locator("[data-view=chat]").click()
    assert "1 answer retained" in page.locator(".chat-item").get_attribute("aria-label")
    page.locator("#message").fill("Use this morning's answer")
    page.locator("#more-toggle").click()
    page.get_by_role("button", name="Use reply from occurrence 1").click()
    assert page.locator("#include-previous").is_checked()
    page.keyboard.press("Escape")
    with page.expect_response("**/api/workspace/send") as response:
        page.locator("#send").click()
    assert response.value.ok
    assert response.value.request.post_data_json["expected_tail_id"] == completed["id"]
    assert response.value.request.post_data_json["scheduling"]["included_occurrence"] == 1
    assert response.value.request.post_data_json["action"] == "send"
    page.get_by_text("Verified reply", exact=True).nth(1).wait_for()
    assert "Verified reply" in sent[-1] and "Cancelled" not in sent[-1]


def test_queue_while_first_turn_crosses_from_claimed_to_running(managed, monkeypatch):
    page, workspace, sent, release = managed
    allow_start = threading.Event()
    original = workspace.host._drive

    async def delayed(row):
        assert await asyncio.to_thread(allow_start.wait, 15)
        await original(row)

    def start_during_submission(route):
        allow_start.set()
        wait_for(lambda: len(sent) == 1)
        route.continue_()

    monkeypatch.setattr(workspace.host, "_drive", delayed)
    try:
        page.locator("#message").fill("Slow review")
        page.locator("#send").click()
        page.get_by_role("button", name="Queue", exact=True).wait_for()
        page.locator("#message").fill("Use the previous seating count")
        page.locator("#more-toggle").click()
        page.locator("#include-previous").check()
        page.keyboard.press("Escape")
        page.route("**/api/workspace/send", start_during_submission, times=1)
        with page.expect_response("**/api/workspace/send") as queued:
            page.get_by_role("button", name="Queue", exact=True).click()
        assert queued.value.status == 202, queued.value.text()
        body = queued.value.request.post_data_json
        assert body["action"] == "queue"
        assert body["target_invocation_id"] == body["expected_tail_id"]
        assert body["expected_tail_revision"] == body["expected_admission_revision"] == 1
        # A new admission in another tab must still invalidate an earlier snapshot.
        conflict = page.request.post(
            page.url + "api/workspace/send", headers={"Origin": page.url.rstrip("/")},
            data={**body, "id": "8" * 32, "include_previous": False})
        assert conflict.status == 409 and conflict.json()["code"] == "chat_changed"
        release.set()
        page.get_by_text("Verified reply", exact=True).nth(1).wait_for()
        assert len(sent) == len(workspace.index()["runs"]) == 2
        assert "Verified reply" in sent[-1]
    finally:
        allow_start.set()
        release.set()


def test_only_a_draft_waiting_for_the_future_reply_offers_queue(managed):
    page, workspace, sent, _ = managed
    page.locator("#message").fill("Prepare the draw notice")
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT09:00"))
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#send").click()
    page.get_by_role("button", name="Edit queued request").wait_for()
    page.locator("#message").fill("Publish the updated draw")
    assert page.locator("#send").get_attribute("aria-label") == "Send"
    page.locator("#more-toggle").click()
    page.locator("#include-previous").check()
    assert page.locator("#send").get_attribute("aria-label") == "Queue"
    assert "Waits for the scheduled reply" in page.locator("#send-status").inner_text()
    assert page.locator("#schedule-open").inner_text() == "Scheduled"
    page.locator("#include-previous").uncheck()
    assert page.locator("#send").get_attribute("aria-label") == "Send"
    assert "Waits for" not in page.locator("#send-status").inner_text()
    assert page.locator("#schedule-open").inner_text() == "Schedule"
    page.locator("#include-previous").check()
    page.keyboard.press("Escape")
    page.locator("#scheduling").select_option("top")
    page.locator("#schedule-open").click()
    assert page.locator("[name=release_at]").input_value() == tomorrow.strftime("%Y-%m-%dT09:00")
    with page.expect_response("**/api/workspace/preview") as preview:
        page.locator("#preview-request").click()
    assert preview.value.ok, preview.value.text()
    page.get_by_role("button", name="Close", exact=True).click()
    with page.expect_response("**/api/workspace/send") as response:
        page.get_by_role("button", name="Queue", exact=True).click()
    assert response.value.status == 202, response.value.text()
    request = response.value.request.post_data_json
    assert request["action"] == "queue"
    assert request["target_invocation_id"] == request["expected_tail_id"]
    assert request["expected_tail_revision"] == request["expected_admission_revision"] == 1
    assert len(workspace.index()["runs"]) == 2 and not sent
    first, second = workspace.chat(request["chat_id"])
    assert second["scheduling"]["release_at"] == first["scheduling"]["release_at"]
    assert second["scheduling"]["priority"] == "top"
    assert second["scheduling"]["status"] == "scheduled"
    page.locator("#transcript").get_by_text("Linked to previous reply", exact=False).wait_for()
    assert datetime.fromisoformat(preview.value.request.post_data_json["scheduling"]["release_at"]) == (
        datetime.fromisoformat(first["scheduling"]["release_at"]))


@pytest.mark.parametrize("clear", [False, True])
def test_waiting_draft_respects_explicit_start_and_own_limits(managed, clear):
    page, workspace, sent, _ = managed
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("#message").fill("Morning board")
    page.locator("#schedule-open").click()
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT08:00"))
    page.locator("[name=repeat]").select_option("daily")
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#send").click()
    page.get_by_role("button", name="Edit queued request").wait_for()
    page.locator("#message").fill("Add the count")
    page.locator("#more-toggle").click()
    page.locator("#include-previous").check()
    page.keyboard.press("Escape")
    page.locator("#schedule-open").click()
    assert page.locator("[name=repeat]").input_value() == ""
    page.locator("[name=release_at]").fill("" if clear else tomorrow.strftime("%Y-%m-%dT08:15"))
    page.get_by_text("Hard limits", exact=True).click()
    page.locator("[name=expires_at]").fill(tomorrow.strftime("%Y-%m-%dT08:45"))
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#scheduling").select_option("high")
    with page.expect_response("**/api/workspace/send") as response:
        page.get_by_role("button", name="Queue", exact=True).click()
    assert response.value.status == 202, response.value.text()
    request = response.value.request.post_data_json
    start = request["scheduling"].get("release_at")
    slot = tomorrow.replace(hour=8, minute=15, second=0, microsecond=0)
    assert (start is None) if clear else datetime.fromisoformat(start) == slot
    assert datetime.fromisoformat(request["scheduling"]["expires_at"]) == slot + timedelta(minutes=30)
    assert "repeat" not in request["scheduling"]
    assert request["scheduling"]["included_occurrence"] == 1
    assert len(workspace.index()["runs"]) == 2 and not sent


def test_future_link_shows_the_selected_occurrence_in_chat_and_monitoring(managed, monkeypatch):
    from test_workspace_resilience import shift_clock

    page, workspace, sent, _ = managed
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#message").fill("Count the pears")
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT09:00"))
    page.locator("[name=repeat]").select_option("daily")
    page.locator("[name=count]").fill("3")
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#send").click()
    page.get_by_role("button", name="Pause occurrence", exact=True).click()
    page.get_by_role("button", name="Resume occurrence", exact=True).wait_for()
    page.locator("#message").fill("Divide that count by four")
    page.locator("#more-toggle").click()
    page.locator("#include-previous").check()
    page.keyboard.press("Escape")
    with page.expect_response("**/api/workspace/send") as response:
        page.get_by_role("button", name="Queue", exact=True).click()
    request = response.value.request.post_data_json
    page.locator("#transcript").get_by_text("Linked to occurrence 1", exact=False).wait_for()
    assert not sent and workspace.runs[request["id"]]["status"] == "queued"
    page.locator("[data-view=os]").click()
    card = page.locator(".schedule-item").filter(has_text=request["id"][:8])
    card.locator("summary").first.click()
    card.get_by_text("Linked reply", exact=True).wait_for()
    card.get_by_text("Occurrence 1 · " + request["expected_tail_id"][:8], exact=True).wait_for()
    assert not sent

    # The last turn is now the failed link. The operator must be able to
    # make a fresh selection after the recurring parent catches up.
    shift_clock(monkeypatch, days=4)
    workspace.host.call(workspace.host._pump)
    page.locator("[data-view=chat]").click()
    page.locator("#transcript").get_by_text("The selected occurrence was skipped.", exact=False).wait_for()
    assert not sent
    page.get_by_role("button", name="Resume", exact=True).click()
    page.get_by_text("Verified reply", exact=True).wait_for()
    page.locator("#message").fill("Split evenly")
    page.locator("#more-toggle").click()
    assert not page.locator("#include-previous").is_checked()
    page.get_by_role("button", name="Use reply from occurrence 3").click()
    assert page.locator("#include-previous").is_checked()
    page.keyboard.press("Escape")
    with page.expect_response("**/api/workspace/send") as recovered:
        page.locator("#send").click()
    body = recovered.value.request.post_data_json
    assert recovered.value.ok and body["expected_tail_id"] == request["expected_tail_id"]
    assert body["scheduling"]["included_occurrence"] == 3 and body["id"] != request["id"]
    page.get_by_text("Verified reply", exact=True).nth(1).wait_for()
    assert len(sent) == 2 and "Verified reply" in sent[1] and "Divide that count by four" not in sent[1]
    assert workspace.runs[request["id"]]["status"] == "failed"


@pytest.mark.parametrize("skip", [True, False])
def test_draft_detects_a_shift_skipped_while_waiting_to_submit(managed, monkeypatch, skip):
    from test_workspace_resilience import shift_clock

    page, workspace, sent, _ = managed
    page.locator("#message").fill("Prepare opening count")
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT09:00"))
    page.locator("[name=repeat]").select_option("daily")
    page.locator("[name=count]").fill("7")
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#send").click()
    page.get_by_role("button", name="Pause occurrence", exact=True).click()
    page.get_by_role("button", name="Resume occurrence", exact=True).wait_for()
    page.locator("#message").fill("Correct today's count")
    page.locator("#more-toggle").click()
    page.locator("#include-previous").check()
    page.keyboard.press("Escape")
    page.locator("#schedule-open").click()
    with page.expect_response("**/api/workspace/preview") as preview:
        page.locator("#preview-request").click()
    assert preview.value.ok and preview.value.request.post_data_json["scheduling"]["included_occurrence"] == 1
    page.get_by_role("button", name="Close", exact=True).click()
    page.context.set_offline(True)
    try:
        page.get_by_text("Waiting for the workspace to reconnect", exact=False).wait_for()
        assert page.locator("#send").is_disabled()
        page.locator("#message").fill("Correct today's revised count")
        page.locator("#message").press("Control+Enter")
        assert page.locator("#send").is_disabled() and page.locator("#message").is_editable()
        if skip:
            shift_clock(monkeypatch, days=4)
            workspace.host.call(workspace.host._pump)
    finally:
        page.context.set_offline(False)
    page.get_by_text("Connected", exact=True).wait_for()
    if skip:
        page.get_by_text("The previous exchange changed", exact=False).wait_for()
        assert page.locator("#send").is_disabled() and page.locator("#send-status").is_hidden()
        page.locator("#more-toggle").click()
        page.locator("#include-previous").uncheck()
        page.locator("#include-previous").check()
        page.keyboard.press("Escape")
    assert page.locator("#send").is_enabled() and not sent and len(workspace.runs) == 1
    assert page.locator("#message").input_value() == "Correct today's revised count"


def test_other_tab_edits_previous_request_while_continuation_is_a_draft(managed):
    page, workspace, sent, _ = managed
    page.locator("#message").fill("Draft the revised update")
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT09:00"))
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#send").click()
    page.get_by_role("button", name="Edit queued request").wait_for()
    page.locator("#message").fill("Check the original details")
    page.locator("#more-toggle").click()
    page.locator("#include-previous").check()
    page.keyboard.press("Escape")
    second = page.context.new_page()
    second.set_default_timeout(7500)
    second.goto(page.url)
    second.locator(".chat-item").click()
    second.get_by_role("button", name="Edit queued request").click()
    second.get_by_label("Corrected message").fill("A different request")
    second.get_by_role("button", name="Apply correction").click()
    second.get_by_text("Input v2", exact=True).wait_for()
    page.bring_to_front()
    page.get_by_text("The previous exchange changed", exact=False).wait_for()
    assert page.locator("#send").is_disabled()
    assert page.locator("#message").input_value() == "Check the original details"
    assert len(workspace.index()["runs"]) == 1 and not sent


def test_independent_chat_does_not_inherit_draft_files_or_priority(managed):
    page, workspace, sent, release = managed
    page.locator("#message").fill("Slow review")
    page.locator("#send").click()
    page.locator("#independent").wait_for()
    assert page.locator("#independent").inner_text() == "Separate chat"
    page.locator("#message").fill("Private follow-up")
    page.locator("#files").set_input_files({"name": "notes.txt", "mimeType": "text/plain", "buffer": b"private"})
    page.get_by_role("button", name="Remove notes.txt").wait_for()
    page.locator("#scheduling").select_option("low")
    page.locator("#independent").click()
    assert page.locator("#message").input_value() == ""
    assert page.locator("#scheduling").input_value() == "auto"
    page.locator("#chat-top").click()
    assert page.locator("#scheduling").input_value() == "top"
    page.locator("#message").fill("Quick question")
    with page.expect_response("**/api/workspace/send") as response:
        page.locator("#send").click()
    assert response.value.status == 202, response.value.text()
    request = response.value.request.post_data_json
    assert request["chat_id"] is None and not request["include_previous"] and not request["documents"]
    assert request["scheduling"]["priority"] == "top"
    page.get_by_text("Verified reply", exact=True).wait_for()
    assert len(sent) == 2 and "private" not in sent[-1]
    page.locator(".chat-item").filter(has_text="Slow review").click()
    assert page.locator("#message").input_value() == "Private follow-up"
    assert page.locator("#scheduling").input_value() == "low"
    page.get_by_role("button", name="Remove notes.txt").wait_for()
    release.set()
    page.get_by_text("Verified reply", exact=True).wait_for()
    assert len(workspace.index()["runs"]) == 2


@pytest.mark.parametrize("queued", [True, False])
def test_previous_exchange_discloses_that_files_need_reattachment(managed, queued):
    page, workspace, sent, release = managed
    first = "Slow review" if queued else "Prepare handover"
    page.locator("#message").fill(first)
    page.locator("#files").set_input_files({"name": "shift.txt", "mimeType": "text/plain", "buffer": b"old note"})
    page.get_by_role("button", name="Remove shift.txt").wait_for()
    page.locator("#send").click()
    if queued:
        page.locator("#send[data-action=queue]").wait_for()
        wait_for(lambda: len(sent) == 1)
        page.get_by_role("button", name="Pause", exact=True).wait_for()
    else:
        page.get_by_text("Verified reply", exact=True).wait_for()
    page.locator("#message").fill("Please update the count")
    page.locator("#more-toggle").click()
    page.locator("#include-previous").check()
    page.keyboard.press("Escape")
    hint = page.locator("#send-status").inner_text()
    assert "message and reply" in hint and "Reattach" in hint
    page.locator("#files").set_input_files({"name": "change.txt", "mimeType": "text/plain", "buffer": b"new note"})
    page.get_by_role("button", name="Remove change.txt").wait_for()
    with page.expect_response("**/api/workspace/send") as response:
        page.locator("#send").click()
    request = response.value.request.post_data_json
    assert request["include_previous"] and request["documents"] == {"change.txt": "new note"}
    release.set()
    wait_for(lambda: len(sent) == 3)
    assert first in sent[-1] and "Verified reply" in sent[-1]
    assert "shift.txt" not in sent[-1] and "old note" not in sent[-1]
    assert "change.txt" in sent[-1] and "new note" in sent[-1]
    assert len(workspace.index()["runs"]) == 2
    page.get_by_text("Verified reply", exact=True).nth(1).wait_for()
    assert page.get_by_text("after previous reply", exact=False).count() == int(queued)
    page.locator("[data-view=os]").click()
    card = page.locator(".schedule-item").filter(has_text=request["id"][:8])
    card.locator("summary").first.click()
    card.get_by_text("Previous reply wait", exact=True).wait_for()
    card.get_by_text("Time to model receipts", exact=True).wait_for()
    assert card.get_by_text("After previous reply", exact=True).count() == int(queued)
    card.get_by_text("Document matches by lookup", exact=True).wait_for()
    card.get_by_text("1 match", exact=True).wait_for()
    original = page.locator(".schedule-item").filter(has_not_text=request["id"][:8])
    original.locator("summary").first.click()
    original.get_by_text("No document lookup recorded", exact=True).wait_for()


def test_same_model_distinguishes_prepaid_and_metered_pins(tmp_path, monkeypatch, browser):  # noqa: F811
    monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    cfg = config_for(tmp_path).model_dump()
    config = RoutingConfig.model_validate({
        **cfg, "accounts": {"private-plan": {}, "private-invoice": {}},
        "routes": {
            "cloud": {"account": "private-plan", "billing": "subscription"},
            "burst": {"account": "private-invoice", "pool": "shared", "billing": "metered",
                      "endpoint": {**cfg["cloud"], "estimated_microusd_per_token": 1}},
        },
    })
    workspace = Workspace(config)
    try:
        with server_for(workspace) as (_, origin):
            page = browser.new_page(viewport={"width": 390, "height": 844}, locale="en-GB")
            page.set_default_timeout(5000)
            page.goto(origin)
            page.locator("#schedule-open").wait_for()
            page.locator("#models-toggle").click()
            models = page.locator("#models select")
            labels = models.locator("option").all_text_contents()
            assert len(labels) == len(set(labels)), labels
            for key, label in [("cloud", "Subscription"), ("burst", "Metered")]:
                text = models.locator(f"option[value='{key}']").text_content()
                assert key in text and label in text and "hosted" in text and "Cloud" in text
                models.select_option(key)
                assert label in page.locator("#models-toggle").inner_text()
            assert "metered" in models.locator("option[value=auto]").text_content().lower()
            assert "private-" not in page.locator("#models").text_content()
            assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
            page.keyboard.press("Escape")
            page.locator("#message").fill("Fictional handover")
            page.locator("#schedule-open").click()
            day = datetime.now() + timedelta(days=2)
            page.locator("[name=release_at]").fill(day.strftime("%Y-%m-%dT14:22"))
            page.get_by_role("button", name="Apply to draft").click()
            page.locator("#send").click()
            turn = page.locator("#transcript .turn")
            turn.get_by_role("button", name="Pause", exact=True).click()
            turn.get_by_role("button", name="Resume", exact=True).wait_for()
            assert "14:22" in turn.inner_text()
            assert "burst" in turn.inner_text()
            assert "private-" not in turn.inner_text()
    finally:
        workspace.close()


def test_model_groups_and_live_cli_limits_before_first_send(tmp_path, monkeypatch, browser):  # noqa: F811
    from playwright.sync_api import expect
    from test_plan_policy import payload, subscription

    from polyinference.scheduler.routing.codex_plan import parse_plan

    monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    monkeypatch.setattr("polyinference.ui_workspace.shutil.which", lambda _: "/bin/true")
    reads = []

    async def read(command, clock):
        reads.append(command)
        report = payload(short=100, long=17)
        stamp = clock()
        for window in report["rateLimitsByLimitId"]["codex"].values():
            window["resetsAt"] = int(stamp.timestamp()) + 3600
        return parse_plan(report, stamp)

    monkeypatch.setattr("polyinference.scheduler.routing.codex_plan.read_plan", read)
    ws = Workspace(subscription(tmp_path).model_copy(update={"builtin_web_search": False}))
    try:
        with server_for(ws) as (_, origin):
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(5000)
            page.goto(origin)
            page.locator("#models-toggle").click()
            choices = page.locator("#models select").first
            expect(choices).to_have_value("auto")
            assert choices.locator("optgroup").evaluate_all(
                "groups => groups.map(g => [g.label, [...g.children].map(o => o.value)])"
            ) == [["Frontier", ["astra"]], ["Solid worker", ["cloud"]], ["Small worker", ["local", "luna"]]]
            assert "terra" not in choices.text_content().lower()
            choices.select_option("astra")
            page.keyboard.press("Escape")
            page.locator("[data-view=os]").click()
            group = page.locator(".schedule-subscription")
            expect(group).to_have_count(1)
            expect(group).to_contain_text("Plan limit blocks new calls")
            expect(group).to_contain_text("5 h · 100% used")
            expect(group).to_contain_text("Weekly · 17% used")
            expect(group).to_contain_text("3 models")
            assert "Auto" in group.inner_text() and "local" in group.inner_text()
            assert "Schedule → Preview" in group.inner_text()
            assert page.evaluate("Intl.DateTimeFormat().resolvedOptions().timeZone") in group.inner_text()
            assert "paid" not in group.inner_text()
            assert page.locator("main").evaluate("el => el.scrollWidth <= el.clientWidth")
            group.scroll_into_view_if_needed()
            capture(page, "simulated-plan-window")
            page.locator("[data-view=chat]").click()
            expect(choices).to_have_value("astra")
            page.close()
        assert reads == [("codex", "app-server")]
        assert not ws.runs
    finally:
        ws.close()


def test_route_evidence_and_quota_windows_are_safe_and_survive_polling(
    tmp_path, monkeypatch, browser,  # noqa: F811
):
    monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    monkeypatch.setenv("PRIVATE_FIXTURE_KEY", "do-not-expose")
    inputs = config_for(tmp_path).model_dump()
    inputs["cloud"].update(api_key_env="PRIVATE_FIXTURE_KEY", estimated_microusd_per_token=2)
    at = now()
    config = RoutingConfig.model_validate({
        **inputs, "accounts": {"private-account": {
            "max_inflight": 2, "windows": [
                {"seconds": 180, "limit": 1},
                {"seconds": 18000, "limit": 42, "used": 1, "observed_at": at},
                {"calendar": "month", "anchor": at - timedelta(days=7), "limit": 400, "used": 2,
                 "observed_at": at},
            ],
        }}, "routes": {"cloud": {"account": "private-account", "billing": "metered", "output_tokens": 100}},
    })
    sent = []

    async def generate(self, messages, *args, **kwargs):
        sent.append(self.endpoint.model)
        return {"text": '{"final":"Ready"}', "model": self.endpoint.model, "usage": {"total_tokens": 17}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config)
    try:
        with server_for(workspace) as (_, origin):
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(8000)
            page.goto(origin)
            page.locator("#schedule-open").wait_for()
            page.locator("#models-toggle").click()
            page.locator("#models select").select_option("cloud")
            page.keyboard.press("Escape")
            page.locator("#message").fill("Check the case")
            page.locator("#schedule-open").click()
            with page.expect_response("**/api/workspace/preview") as preview:
                page.locator("#preview-request").click()
            assert preview.value.ok, preview.value.text()
            route = page.locator(".schedule-preview .schedule-route").filter(has_text="hosted")
            route.locator("summary").click()
            rolling = route.locator("dl", has_text="Rolling 5 h · requests available")
            rolling.get_by_text("41 / 42", exact=True).wait_for()
            assert "Estimated usage expiry" in rolling.inner_text() and "1 request ·" in rolling.inner_text()
            assert "reset" not in rolling.inner_text().lower()
            monthly = route.locator("dl", has_text="Calendar month · requests available")
            monthly.get_by_text("398 / 400", exact=True).wait_for()
            monthly.get_by_text("Window reset", exact=True).wait_for()
            assert "Metered" in route.inner_text() and not sent
            page.keyboard.press("Escape")
            page.locator("#send").click()
            page.get_by_text("Ready", exact=True).wait_for()
            page.locator("[data-view=os]").click()
            card = page.locator("#os-view .schedule-item")
            card.locator(":scope > summary").click()
            card.get_by_text("Model attempts", exact=True).wait_for()
            assert card.get_by_text("Attempt failures", exact=True).is_visible()
            assert "Finished " in card.locator(":scope > summary").inner_text()
            assert "Check the case" not in card.inner_text()
            assert "Last route decision" in card.inner_text()
            assert "17" in card.locator(".schedule-facts dd").all_text_contents()
            route = card.locator(".schedule-route").filter(has_text="hosted")
            route.locator("summary").click()
            route.get_by_text("Account slots in use").wait_for()
            with page.expect_response("**/api/workspace/scheduler?*") as poll:
                page.wait_for_timeout(1800)
            assert poll.value.ok
            assert route.get_by_text("Account slots in use").is_visible()
            assert route.get_by_text("Evaluated", exact=True).is_visible()
            assert route.get_by_text("Estimated duration per call", exact=True).is_visible()
            assert route.locator("dl", has_text="Rolling 3 min").get_by_text("1 / 1", exact=True).is_visible()
            assert "Window reset" in route.locator("dl", has_text="Calendar month").inner_text()
            assert "USD" in route.inner_text()
            assert card.evaluate("el => el.scrollWidth === el.clientWidth")
            for private in ["fixture.cloud", "PRIVATE_FIXTURE_KEY", "do-not-expose", "private-account", "Check the case"]:
                assert private not in preview.value.text() and private not in poll.value.text()
            card.get_by_role("button", name="Open chat").click()
            page.get_by_text("Check the case", exact=True).last.wait_for()
            page.locator("#message").fill("Check again")
            page.locator("#schedule-open").click()
            page.locator("#preview-request").click()
            route = page.locator(".schedule-preview .schedule-route").filter(has_text="hosted")
            route.locator("summary").click()
            route.get_by_text("Next route check", exact=True).wait_for()
            rolling = route.locator("dl", has_text="Rolling 3 min · requests available")
            rolling.get_by_text("0 / 1", exact=True).wait_for()
            assert "Next usage expiry" in rolling.inner_text() and "1 request ·" in rolling.inner_text()
            assert "reset" not in rolling.inner_text().lower()
            monthly = route.locator("dl", has_text="Calendar month")
            assert "397 / 400" in monthly.inner_text() and "Window reset" in monthly.inner_text()
            assert sent == ["hosted"]
    finally:
        workspace.close()


def test_direct_composer_explains_retained_managed_work(tmp_path, monkeypatch, browser):  # noqa: F811
    config = config_for(tmp_path)
    calls = []

    async def generate(self, *_args, **_kwargs):
        calls.append(self.endpoint.model)
        return {"text": '{"final":"Receipt saved"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "on")
    workspace = Workspace(config)
    try:
        earlier = workspace.start(v2(workspace, "a", text="Earlier result"))
        wait_for(lambda: workspace.chat(earlier["chat_id"])[0]["status"] == "completed")
        future = workspace.start(v2(workspace, "b", text="Opening reminder",
                                    scheduling={"release_at": (now() + timedelta(days=1)).isoformat()}))
    finally:
        workspace.close()

    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    workspace = Workspace(config)
    try:
        with server_for(workspace) as (_, origin):
            page = browser.new_page()
            page.set_default_timeout(7500)
            page.route("**/scheduler.*", lambda route: route.abort())
            page.goto(origin)
            page.get_by_role("button", name="Opening reminder").click()
            page.locator("#transcript article").wait_for()
            page.locator("#message").fill("Note for the next operator")
            assert "Reopen with scheduling" in page.locator("#send-status").inner_text()
            assert page.locator("#send").is_disabled() and page.locator("#queue").is_disabled()
            page.locator("#message").press("Control+Enter")
            page.get_by_role("button", name="Earlier result").click()
            page.get_by_text("Receipt saved", exact=True).wait_for()
            page.locator("#message").fill("Independent message")
            assert page.locator("#send").is_enabled()
            page.locator("#more-toggle").click()
            page.locator("#include-previous").check()
            assert "Reopen with scheduling" in page.locator("#send-status").inner_text()
            assert page.locator("#send").is_disabled()
            page.locator("#include-previous").uncheck()
            page.keyboard.press("Escape")
            page.locator("#send").click()
            page.locator("#transcript article").nth(1).get_by_text("Receipt saved", exact=True).wait_for()
            page.get_by_role("button", name="Opening reminder").click()
            assert page.locator("#message").input_value() == "Note for the next operator"
            assert len(workspace.chat(future["chat_id"])) == 1
            # The first request pinned local. The independent direct draft
            # uses the fixture's default general role.
            assert calls == ["on-device", config.cloud.model]
            page.close()
    finally:
        workspace.close()


def test_direct_workspace_without_scheduler_assets(tmp_path, monkeypatch, browser):  # noqa: F811
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")

    async def generate(self, *_args, **_kwargs):
        return {"text": '{"final":"Direct answer"}', "model": self.endpoint.model}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path))
    try:
        with server_for(workspace) as (_, origin):
            page = browser.new_page()
            page.set_default_timeout(7500)
            page.route("**/scheduler.*", lambda route: route.abort())
            page.goto(origin)
            page.locator("#message").fill("Direct request")
            page.locator("#more-toggle").click()
            page.get_by_text("Direct mode", exact=False).wait_for()
            page.keyboard.press("Escape")
            with page.expect_response("**/api/workspace/send") as response:
                page.locator("#send").click()
            assert "scheduling" not in response.value.request.post_data_json
            page.get_by_text("Direct answer", exact=True).wait_for()

            # A scheduled draft from the same tab may have lost its acknowledgement
            # before the scheduler package was removed. Confirm must still work,
            # but an absent receipt cannot turn a future request into an immediate one.
            body = v2(workspace, "a", chat_id=None, documents={}, include_previous=False,
                      scheduling={"priority": "mid", "release_at": (now() + timedelta(days=2)).isoformat()})
            key = "polyinference:pending:" + body["state_root_id"] + ":" + body["id"]
            envelope = {"key": "draft:scheduled", "body": body, "fingerprint": digest(canonical(body))}
            page.evaluate("([key, data]) => sessionStorage.setItem(key, JSON.stringify(data))", [key, envelope])
            page.reload()
            with page.expect_response("**/api/workspace/confirm") as receipt:
                page.get_by_role("button", name="Confirm send").click()
            assert receipt.value.json()["disposition"] == "not_accepted"
            page.wait_for_function("!document.querySelector('#message').readOnly")
            assert page.locator("#message").input_value() == body["text"]
            assert page.locator("#send").is_disabled() and page.locator("#queue").is_disabled()
            assert "schedul" in page.locator("#send-error").inner_text().lower()
    finally:
        workspace.close()


def test_unused_native_steer_is_recoverable_without_an_extra_request(
    tmp_path, monkeypatch, browser,  # noqa: F811
):
    from polyinference.general_agents.os_v1 import _invoke

    monkeypatch.delenv("POLYINFERENCE_SCHEDULER", raising=False)
    sent = []
    release = threading.Event()

    async def generate(self, messages, *args, **kwargs):
        sent.append(str(messages))
        return {"text": '{"final":"Original result"}', "model": self.endpoint.model}

    async def adapter(io):
        result = await _invoke(io)
        assert await asyncio.to_thread(release.wait, 20)
        return result

    adapter.supports_steer = True
    monkeypatch.setattr(HTTPInference, "generate", generate)
    workspace = Workspace(config_for(tmp_path), adapters={"simple": adapter})
    try:
        with server_for(workspace) as (_, origin):
            page = browser.new_page()
            page.set_default_timeout(7500)
            page.goto(origin)
            page.locator("#schedule-open").wait_for()
            page.locator("#models-toggle").click()
            page.locator("#models select").select_option("local")
            page.keyboard.press("Escape")
            page.locator("#message").fill("Long analysis")
            page.locator("#send").click()
            steer = page.get_by_role("button", name="Steer this request")
            steer.wait_for()
            page.locator("#message").fill("Clarify the price")
            with page.expect_response("**/api/workspace/send") as response:
                steer.click()
            assert response.value.json()["disposition"] == "steered"
            release.set()
            page.get_by_role("button", name="Restore draft").click()
            assert page.locator("#message").input_value() == "Clarify the price"
            assert len(workspace.index()["runs"]) == len(sent) == 1
    finally:
        release.set()
        workspace.close()


def test_tab_reload_keeps_scheduled_draft_and_original_scope(managed):
    page, workspace, sent, _ = managed
    assert page.locator(".composer-selectors .selector-caption").all_text_contents() == ["Model", "Priority"]
    assert page.locator("#destination").inner_text() == "Auto routing"
    page.locator("#message").fill("Prepare opening notes")
    page.locator("#files").set_input_files({"name": "rota.txt", "mimeType": "text/plain", "buffer": b"East"})
    page.get_by_role("button", name="Remove rota.txt").wait_for()
    page.locator("#models-toggle").click()
    page.locator("#models select").select_option("local")
    page.keyboard.press("Escape")
    page.locator("#scheduling").select_option("high")
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    start = tomorrow.strftime("%Y-%m-%dT07:15")
    page.locator("[name=release_at]").fill(start)
    page.locator("[name=repeat]").select_option("daily")
    page.locator("[name=count]").fill("3")
    page.get_by_role("button", name="Apply to draft").click()
    page.reload()
    page.locator("#schedule-open").wait_for()
    assert not workspace.runs and not sent
    assert page.locator("#scheduling").input_value() == "high"
    assert page.locator("#models select").input_value() == "local"
    page.locator("#schedule-open").click()
    assert page.locator("[name=release_at]").input_value() == start
    with page.expect_response("**/api/workspace/preview") as preview:
        page.locator("#preview-request").click()
    assert preview.value.ok
    expected = preview.value.request.post_data_json
    assert expected["scheduling"]["count"] == 3 and expected["scheduling"]["priority"] == "high"
    assert expected["text"] == "Prepare opening notes" and expected["documents"] == {"rota.txt": "East"}
    page.get_by_role("button", name="Close", exact=True).click()
    with page.expect_response("**/api/workspace/send") as response:
        page.locator("#send").click()
    assert response.value.ok
    body = response.value.request.post_data_json
    for key in ("scheduling", "models", "documents", "text"):
        assert body[key] == expected[key]
    page.get_by_role("button", name="Edit queued request").wait_for()
    page.reload()
    page.get_by_role("button", name="Edit queued request").wait_for()
    assert page.locator("#message").input_value() == ""
    assert page.locator("#scheduling").input_value() == "auto"
    assert page.locator(".attachment-chip").count() == 0
    assert len(workspace.runs) == 1 and not sent


def test_restore_linked_draft_checks_the_selected_revision(managed):
    page, workspace, sent, _ = managed
    page.locator("#message").fill("Plan site visit")
    page.locator("#schedule-open").click()
    tomorrow = datetime.now(ZoneInfo("America/Toronto")) + timedelta(days=1)
    page.locator("[name=release_at]").fill(tomorrow.strftime("%Y-%m-%dT09:00"))
    page.get_by_role("button", name="Apply to draft").click()
    page.locator("#send").click()
    page.get_by_role("button", name="Edit queued request").wait_for()
    page.locator("#message").fill("Check the original site")
    page.locator("#mode").click()
    page.locator("#include-previous").check()
    page.keyboard.press("Escape")
    page.locator("#scheduling").select_option("low")
    page.reload()
    page.locator("#send[data-action=queue]:enabled").wait_for()
    assert page.locator("#include-previous").is_checked()
    assert page.locator("#scheduling").input_value() == "low"
    page.get_by_role("button", name="Edit queued request").click()
    page.get_by_label("Corrected message").fill("Plan alternate site visit")
    page.get_by_role("button", name="Apply correction").click()
    page.get_by_text("Input v2", exact=True).wait_for()
    page.reload()
    page.get_by_text("The previous exchange changed", exact=False).wait_for()
    assert page.locator("#send").is_disabled()
    assert page.locator("#message").input_value() == "Check the original site"
    assert len(workspace.runs) == 1 and not sent
