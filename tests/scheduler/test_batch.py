"""Exercise managed entry points with real OS journals and local, scripted providers."""

import asyncio
import json
import sqlite3
import subprocess
import sys
from datetime import timedelta

import pytest

from polyinference import cli
from polyinference.config import Endpoint, RuntimeConfig
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler.batch import (
    HostProgram,
    Workflow,
    WorkStep,
    command,
    inspect_batch,
    open_managed_batch,
    preview_managed_batch,
)
from polyinference.scheduler.batch.host import config_pin
from polyinference.scheduler.batch.manifest import parse_manifest


@pytest.fixture
def settings(tmp_path):
    return RuntimeConfig(repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=Endpoint(model="near", inference_location="local", max_inflight=1),
        cloud=Endpoint(model="far", inference_location="cloud", max_inflight=1),
        role_bindings={"general": "local", "local": "local", "cloud": "cloud"},
        chatgpt_search_enrollment=str(tmp_path / "no-enrollment"),
        prepare_repository=False, max_workers=2, model_call_retries=0)


def simple(key, **extra):
    return {"id": key, "design": "simple", "task": "private " + key, **extra}


def host(key, **extra):
    return {"id": key, "design": "host", "program": "copy", "task": key, **extra}


def reply(model):
    return {"text": json.dumps({"final": model}), "model": model, "usage": {"total_tokens": 5}}


def test_preview_checks_all_rows_without_state_or_credentials(settings, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("No provider or tool may be contacted during preview")

    monkeypatch.setattr(HTTPInference, "generate", unexpected)
    rows = [simple("one", task_classification="public"), simple("two", documents={}, task_classification="public"),
            simple("three", preferences={"model_selection": {"mode": "exact", "model": "near"}}, binding="cloud"),
            simple("four", preferences={"release_at": "2026-12-25T12:30:00"}),
            simple("five", step_preferences={"lookup-3": {}}), simple("six", depends_on=["six"]),
            simple("seven", preferences={"priority": "Top", "model_selection": {"mode": "set", "models": ["near"]}})]
    plans = preview_managed_batch(settings, rows)
    assert not settings.state_path.exists()
    assert "private" not in json.dumps(plans)
    assert plans[0]["search_tool"] == "web.search.chatgpt" and not plans[1]["search_tool"]
    assert all(row["status"] == "rejected" for row in plans[2:-1])
    assert plans[-1]["priority"] == "top"
    assert [c["model"] for c in plans[-1]["routes"]["decide-0"] if c["state"] == "run"] == ["near"]
    with pytest.raises(ValueError):
        preview_managed_batch(settings, rows, allow_add=250)


async def test_bad_rows_repeats_and_reopen_preserve_original_receipts(settings, monkeypatch):
    sent = []

    async def generate(client, messages, *args, **kwargs):
        sent.append(client.endpoint.model)
        return reply(client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = parse_manifest("""[
        {"id":"a","design":"simple","task":"one","binding":"cloud"},
        {"id":"b","design":"simple","task":"two","task":"three"},
        {"id":"c","design":"simple","task":"four","binding":"local"}
    ]""")
    rows.extend([rows[0], simple("a", task="not allowed")])
    for _ in range(2):
        async with open_managed_batch(settings, rows) as batch:
            report = await batch.wait()
            assert [r.get("answer") for r in report] == ["far", None, "near", "far", None]
            assert report[1]["status"] == report[4]["status"] == "rejected"
            assert report[3] == report[0]
            usage = batch.status()["objectives"][0]["inference"]
            assert usage["attempts"] == 1 and usage["accounted_tokens"] == 5
            assert usage["estimated_microusd"] is None and not usage["in_flight"]
    assert sorted(sent) == ["far", "near"]
    rows[0]["documents"] = {}
    with pytest.raises(ValueError, match="Saved batch changed"):
        async with open_managed_batch(settings, rows):
            pytest.fail("Changed input must never reopen this batch")


async def test_preview_and_forecast_follow_restrictions_through_prerequisites(settings, monkeypatch):
    from polyinference.scheduler.routing import RoutingConfig

    async def run(task, documents, dependencies):
        return task

    async def generate(*args, **kwargs):
        pytest.fail("The only qualified model is scheduled for later")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "data_policy": {"policy_ref": "grant/run", "maximum_classification": "restricted",
                        "allowed_inference_locations": ["local", "cloud"],
                        "allowed_destination_classes": ["local", "cloud"]},
        "routes": {"local": {"maximum_classification": "project"}, "cloud": {"maximum_classification": "restricted"}},
    })
    programs = {"copy": HostProgram("v1", run)}
    later = {"release_at": (now() + timedelta(minutes=10)).isoformat(), "priority": "high"}
    source = host("source", task_classification="restricted", preferences=later)
    middle = host("middle", depends_on=["source"])
    end = simple("end", depends_on=["middle"], preferences=later)
    pinned = dict(end, id="pinned", binding="local")
    rows = [pinned, end, middle, source, pinned, host("join", depends_on=["pinned"])]
    preview = preview_managed_batch(config, rows, programs=programs)
    assert [r["status"] for r in preview] == ["rejected", "eligible", "eligible", "eligible", "rejected", "rejected"]
    routes = {r["binding"]: r for r in preview[1]["routes"]["decide-0"]}
    assert routes["cloud"]["state"] == "wait"
    assert routes["local"]["reason"] == "input classification"
    assert not config.state_path.exists()
    for reopen in [False, True]:
        async with open_managed_batch(config, rows, programs=programs, allow_add=2) as batch:
            if not reopen:
                with pytest.raises(ValueError):
                    batch.submit(dict(pinned, id="new"))
                batch.submit(dict(end, id="live"))
                batch.correct("live", expected_revision=1, task="Please summarize")
            assert set(batch.rows) == {"end", "middle", "source", "live"}
            assert {r.objective_id: r.classification for r in batch.dispatcher.future(now())} == {
                "end": "restricted", "live": "restricted"}


async def test_old_accepted_batch_keeps_unrelated_work_when_preview_gets_stricter(settings, monkeypatch):
    from polyinference.scheduler.batch import manifest
    from polyinference.scheduler.routing import RoutingConfig

    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "data_policy": {"policy_ref": "grant/run", "maximum_classification": "restricted",
                        "allowed_inference_locations": ["local", "cloud"],
                        "allowed_destination_classes": ["local", "cloud"]},
        "routes": {"local": {"maximum_classification": "project"}, "cloud": {"maximum_classification": "restricted"}},
    })
    sent = []

    async def generate(client, messages, *_args, **_kwargs):
        sent.append(client.endpoint.model)
        return reply("kept")

    async def run(task, documents, dependencies):
        return task

    rows = [host("source", task_classification="restricted"),
            simple("pinned", depends_on=["source"], binding="local"), simple("other", binding="cloud")]
    programs = {"copy": HostProgram("1", run)}
    monkeypatch.setattr(HTTPInference, "generate", generate)
    original = manifest.resolve

    def earlier(config, row, **kwargs):
        # First generation used only the child's own declared classification.
        return original(config, row, **{**kwargs, "parents": None})

    with monkeypatch.context() as old:
        old.setattr(manifest, "resolve", earlier)
        async with open_managed_batch(config, rows, programs=programs) as batch:
            assert set(batch.rows) == {"source", "pinned", "other"}
    assert not sent
    for _ in range(2):
        async with open_managed_batch(config, rows, programs=programs) as batch:
            results = await batch.wait()
            assert [r["status"] for r in results] == ["completed", "failed", "completed"]
            assert results[-1]["answer"] == "kept"
            assert sent == ["far"]


async def test_host_dependency_pins_and_one_shot_completion(settings):
    called = []

    async def run(task, documents, dependencies):
        called.append(task)
        return documents.get("notes", task) + "".join(dependencies.values())

    programs = {"copy": HostProgram("v1", run)}
    rows = [host("join", depends_on=["a", "b"]), host("a", documents={"notes": "A"}),
            host("b", documents={"notes": "B"})]
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        report = await batch.wait()
        assert [r["answer"] for r in report] == ["joinAB", "A", "B"]
        assert len(batch.records.scan("process/")) == 3
        assert not batch.records.scan("effect/")
        assert set(batch.records.get("scheduler/batch/dependencies/join")[1]) == {"a", "b"}
    assert not settings.repo_path.exists()
    with pytest.raises(ValueError, match="Saved batch changed"):
        async with open_managed_batch(settings, rows, programs={"copy": HostProgram("v2", run)}):
            pytest.fail("Changed program must not run")
    assert sorted(called) == ["a", "b", "join"]


async def test_pure_host_step_survives_closed_send_window(settings):
    async def run(task, documents, dependencies):
        return "done"

    past = (now() - timedelta(minutes=1)).isoformat()
    rows = [host("a", preferences={"stop_sending_at": past},
                 step_preferences={"run": {"stop_sending_at": past}})]
    async with open_managed_batch(settings, rows, programs={"copy": HostProgram("v1", run)}) as batch:
        [result] = await batch.wait()
        assert result["answer"] == "done"
        assert not batch.records.scan("effect/")


@pytest.mark.parametrize("priority", ["top", "low"])
async def test_initial_top_order_across_host_workflow_and_graph(settings, monkeypatch, priority):
    calls = []

    async def run(task, documents, dependencies):
        calls.append(task)
        return task

    async def generate(client, messages, *args, **kwargs):
        calls.append("z-model")
        return reply("z-model")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    programs = {"copy": HostProgram("1", run),
                "branch": Workflow("1", (WorkStep("one", compute=run),), "one")}
    # Journal order is the reverse of Top arrival order. The direct host
    # calculation can enqueue before either of the first two drivers.
    rows = [simple("z-model", binding="local", preferences={"priority": "top"}),
            host("y-flow", program="branch", preferences={"priority": "top"}),
            host("a-host", preferences={"priority": priority})]
    config = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(config, rows, programs=programs) as batch:
        results = await asyncio.wait_for(batch.wait(), 5)
    assert calls == ["z-model", "y-flow", "a-host"]
    assert [row["answer"] for row in results] == calls


@pytest.mark.parametrize("peer", ["low", "top"])
@pytest.mark.parametrize("chain", ["dependency", "calculation", "model"])
async def test_ready_top_continuation_precedes_waiting_peer(settings, monkeypatch, peer, chain):
    from polyinference.scheduler.dispatch import Dispatcher

    starts = []

    class Watch(Dispatcher):
        async def _start(self, key, pid, perform):
            starts.append(key)
            return await super()._start(key, pid, perform)

    async def run(task, documents, dependencies):
        return task

    async def generate(*args, **kwargs):
        return reply("answer")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    programs = {"copy": HostProgram("1", run)}
    top = {"priority": "top"}
    if chain == "dependency":
        rows = [host("parent", preferences=top), host("child", depends_on=["parent"], preferences=top)]
        expected = ["parent", "child"]
    else:
        action = {"prompt": "Check this.", "role": "local"} if chain == "model" else {"compute": run}
        programs["chain"] = Workflow("1", (WorkStep("one", **action), WorkStep("two", ("one",), **action)),
                                     "two", synchronous=True)
        rows = [host("chain", program="chain")]
        expected = ["chain", "chain"]
    rows.append(host("peer", preferences={"priority": peer}))
    config = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(config, rows, programs=programs, controller_factory=Watch) as batch:
        results = await asyncio.wait_for(batch.wait(), 6)
    assert starts == [*expected, "peer"]
    assert all(r["status"] == "completed" for r in results)


async def test_unprepared_top_steps_due_at_worker_checkpoint(settings, monkeypatch):
    from polyinference.scheduler.batch import host as batch_host
    from polyinference.scheduler.dispatch import Dispatcher

    at = now()
    busy, release = asyncio.Event(), asyncio.Event()
    starts = []

    async def run(task, documents, dependencies):
        starts.append(task)
        if task == "parent":
            busy.set()
            await release.wait()
        return task

    monkeypatch.setattr(batch_host, "POLL_INTERVAL", 5)
    window = {"run": {"not_before": (at + timedelta(seconds=30)).isoformat()}}
    rows = [host("parent", preferences={"priority": "high"})]
    rows += [host(f"top-{i}", step_preferences=window, preferences={"priority": "top"}) for i in range(2)]
    rows += [host(f"low-{i}", preferences={"priority": "low"}) for i in range(4)]
    config = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)},
                                  controller_factory=lambda rt: Dispatcher(rt, clock=lambda: at)) as batch:
        try:
            await asyncio.wait_for(busy.wait(), 5)
            assert "top-0" not in batch.tasks and "top-1" not in batch.tasks
            at += timedelta(seconds=31)
        finally:
            release.set()
        results = await asyncio.wait_for(batch.wait(), 6)
    assert starts == [r["id"] for r in rows]
    assert all(r["status"] == "completed" for r in results)


@pytest.mark.parametrize("blocked", ["paused", "cancelled", "future", "other-parent"])
async def test_blocked_top_dependent_leaves_a_turn_for_low(settings, blocked):
    from polyinference.scheduler.dispatch import Dispatcher

    at = now()
    actions = []

    class Watch(Dispatcher):
        def top_callback(self, key, **kwargs):
            if key == "child":
                actions.append("offer")
            super().top_callback(key, **kwargs)

    async def run(task, documents, dependencies):
        nonlocal at
        actions.append(task)
        if task == "parent" and blocked in {"paused", "cancelled"}:
            batch.control("child", "pause" if blocked == "paused" else "cancel")
        if task == "low":
            if blocked == "paused":
                batch.control("child", "resume")
            if blocked == "future":
                at += timedelta(seconds=61)
                batch.dispatcher.wake()
        return task

    parents = ["parent", "low"] if blocked == "other-parent" else ["parent"]
    window = {"run": {"not_before": (at + timedelta(minutes=1)).isoformat()}} if blocked == "future" else {}
    rows = [host("parent", preferences={"priority": "high"}),
            host("child", depends_on=parents, step_preferences=window, preferences={"priority": "top"}),
            host("low", preferences={"priority": "low"})]
    config = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)},
                                  controller_factory=lambda rt: Watch(rt, clock=lambda: at)) as batch:
        results = await asyncio.wait_for(batch.wait(), 5)
    assert actions[:2] == ["parent", "low"]
    assert results[1]["status"] == ("cancelled" if blocked == "cancelled" else "completed")
    assert ("child" in actions) == (blocked != "cancelled")


@pytest.mark.parametrize("peer", ["desk", "team"])
async def test_initial_fork_shares_workers_with_an_independent_thread(settings, peer):
    calls = []

    async def run(task, documents, dependencies):
        calls.append(task)
        return task

    children = tuple(WorkStep(f"child-{i}", compute=run) for i in range(8))
    join = WorkStep("join", tuple(step.name for step in children), compute=run)
    programs = {"fork": Workflow("1", (*children, join), "join"), "copy": HostProgram("1", run)}
    rows = [host("first", program="fork", agent_id="team"), host("other", agent_id=peer)]
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        results = await asyncio.wait_for(batch.wait(), 10)
    assert sorted(calls[:2]) == ["first", "other"]
    assert calls.count("first") == 9 and calls.count("other") == 1
    assert [r["answer"] for r in results] == ["first", "other"]


@pytest.mark.parametrize("interrupt", [True, False])
async def test_one_poll_publishes_progress_together_or_rolls_back(settings, monkeypatch, interrupt):
    from polyinference.scheduler.batch.operator import STATE
    from polyinference.scheduler.port import ManualPolicy

    async def never(*args):
        pytest.fail("No dispatch was granted")

    rows = [host("first"), host("second")]
    programs = {"copy": HostProgram("v1", never)}
    async with open_managed_batch(settings, rows, programs=programs, policy=ManualPolicy("test")) as batch:
        publish = batch.records.compare_and_publish
        both = asyncio.Event()
        observed = []

        def check(expected, updates, immutable=None):
            publish(expected, updates, immutable)
            if any(key.startswith(STATE) and value.get("process") for key, value in updates.items()):
                observed.append([row.get("process") for row in batch.status()["objectives"]])
                if len(observed) == 2:
                    both.set()
                    if interrupt:
                        raise OSError("interrupt progress")

        monkeypatch.setattr(batch.records, "compare_and_publish", check)
        await asyncio.wait_for(both.wait(), 5)
        if interrupt:
            with pytest.raises(OSError, match="interrupt progress"):
                await batch.wait()
        # An independent reader sees the last complete poll even between writes.
        assert observed == [[None, None], [None, None]]
        for row in [*batch.rows.values(), *batch.status()["objectives"]]:
            assert bool(row.get("process")) is not interrupt
            assert row["claimed_at"]
        assert not batch.records.db.in_transaction


async def test_batch_receipts_do_not_expose_mutable_prerequisites(settings):
    async def run(task, documents, dependencies):
        return task + "".join(dependencies.values())

    parent = host("a")
    child = host("b", depends_on=["a"])
    async with open_managed_batch(settings, [parent], allow_add=1,
                                  programs={"copy": HostProgram("v1", run)}) as batch:
        batch.submit(child)["depends_on"].clear()
        batch.submit(child)["dependency_revisions"].clear()
        batch.control("b", "pause")["depends_on"].clear()
        batch.correct("b", expected_revision=1, task="updated")["depends_on"].clear()
        batch.control("b", "resume")
        assert batch.result("b")["depends_on"] == ["a"]
        assert batch.result("b")["dependency_revisions"] == {"a": 1}
        assert [row["answer"] for row in await batch.wait()] == ["a", "updateda"]


async def test_scheduled_workflow_forecasts_the_first_required_model(settings):
    async def prepare(task, documents, answers):
        return task

    program = Workflow("1", (
        WorkStep("write", after=("plan",), role="local", prompt="Draft the note."),
        WorkStep("prepare", compute=prepare),
        WorkStep("plan", after=("prepare",), role="cloud", prompt="Plan the note."),
    ), "write")
    start = now() + timedelta(minutes=1)
    ready = start + timedelta(minutes=2)
    rows = [host("report", preferences={"priority": "high", "release_at": start.isoformat()},
                 step_preferences={"plan": {"not_before": ready.isoformat()}})]
    async with open_managed_batch(settings, rows, programs={"copy": program}) as batch:
        demand, = batch.dispatcher.future(now())
        assert (demand.role, demand.phase, demand.start) == ("cloud", "plan", ready)
        assert demand.reserve_allowed and not batch.records.scan("effect/")


@pytest.mark.parametrize("offline_resume, interrupted_pause", [(False, False), (True, False), (False, True)])
async def test_pause_freezes_only_the_selected_workflow(settings, monkeypatch, offline_resume, interrupted_pause):
    from polyinference.scheduler.dispatch import Dispatcher
    from polyinference.scheduler.port import ManualPolicy

    at = now()

    def controller(runtime):
        return Dispatcher(runtime, clock=lambda: at, policy=ManualPolicy("fixture"))

    async def compute(task, documents, answers):
        pytest.fail("A manual policy has granted no process")

    async def waiting(batch):
        for _ in range(200):
            if len(batch.dispatcher.waiting) == 4:
                return
            await asyncio.sleep(0.01)
        pytest.fail("Missing workflow tickets")

    program = Workflow("1", (
        WorkStep("read", prompt="Read the notes."),
        WorkStep("count", compute=compute),
        WorkStep("later", compute=compute),
        WorkStep("join", after=("read", "count", "later"), compute=compute),
    ), "join")
    options = dict(programs={"report": program, "copy": HostProgram("1", compute)},
                   controller_factory=controller)
    rows = [host("work", program="report", step_preferences={
                "later": {"not_before": (at + timedelta(seconds=60)).isoformat()}}),
            host("work-next")]
    async with open_managed_batch(settings, rows, **options) as batch:
        await waiting(batch)
        at += timedelta(seconds=5)
        if interrupted_pause:
            # The receipt committed but the live dispatcher never saw it.
            with monkeypatch.context() as patch:
                patch.setattr(batch.dispatcher, "update", lambda *args, **kwargs: None)
                assert batch.control("work", "pause")["disposition"] == "applied"
    if not interrupted_pause:
        await command(settings.state_path, {"id": "work", "action": "pause"})
    async with open_managed_batch(settings, rows, **options) as batch:
        assert batch.rows["work"]["paused"]
        at += timedelta(seconds=125)
        if not offline_resume:
            batch.control("work", "resume")
    if offline_resume:
        await command(settings.state_path, {"id": "work", "action": "resume"})
    async with open_managed_batch(settings, rows, **options) as batch:
        await waiting(batch)
        at += timedelta(seconds=2)
        assert {t.step: t.earned(at) for t in batch.dispatcher.waiting.values()} == {
            "read": 7, "count": 7, "later": 2, "run": 132}
        assert batch.dispatcher.snapshot("work")["eligible_seconds"] == 16
        assert batch.dispatcher.snapshot("work-next")["eligible_seconds"] == 132
        assert not batch.records.scan("effect/")


@pytest.mark.parametrize("boundary", ["claim", "busy-claim", "result", "stalled", "next-top"])
async def test_top_driver_gets_a_bounded_turn_at_graph_boundaries(settings, monkeypatch, boundary):
    from polyinference.scheduler import dispatch
    from polyinference.scheduler.batch import host as batch_host
    from polyinference.scheduler.dispatch import Dispatcher

    busy, release, started, delivered = (asyncio.Event() for _ in range(4))
    actions = []
    invoke = batch_host.invoke
    start = Dispatcher._start
    clock = dispatch.perf_counter
    offset = 0
    claiming = boundary in {"claim", "busy-claim"}
    monkeypatch.setattr(dispatch, "perf_counter", lambda: clock() + offset)

    async def run(task, documents, dependencies):
        if task == "occupant":
            busy.set()
            await release.wait()
        return task

    async def generate(*args, **kwargs):
        return reply("near")

    async def graph(io):
        nonlocal offset
        if claiming:
            if boundary == "busy-claim":
                # Simulate other durable work while the only worker is busy.
                offset += 1
            release.set()
            # The previous worker exits while this Top driver is preparing
            # its first graph step. No external effect has started.
            for _ in range(12):
                await asyncio.sleep(0)
        result = await invoke(io)
        if boundary in {"stalled", "next-top"}:
            await asyncio.wait_for(started.wait(), 2)
        actions.append("delivered")
        delivered.set()
        return result

    async def observe(dispatcher, key, *args, **kwargs):
        actions.append(key)
        if key == "peer":
            started.set()
        return await start(dispatcher, key, *args, **kwargs)

    monkeypatch.setattr(Dispatcher, "_start", observe)
    monkeypatch.setattr(batch_host, "invoke", graph)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = settings.model_copy(update={"max_workers": 1})
    top = simple("urgent", binding="local", preferences={"priority": "top"})
    peer = host("peer", preferences={"priority": "top" if boundary == "next-top" else "mid"})
    rows = [host("occupant", preferences={"priority": "high"}), peer] if claiming else [top, peer]
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)}, allow_add=1) as batch:
        try:
            if claiming:
                await asyncio.wait_for(busy.wait(), 5)
                batch.submit(top)
            results = await asyncio.wait_for(batch.wait(), 6)
        finally:
            release.set()
            started.set()
    assert all(r["status"] == "completed" for r in results)
    assert delivered.is_set() and actions.index("urgent") < actions.index("peer")
    if claiming or boundary == "result":
        assert actions.index("delivered") < actions.index("peer")


@pytest.mark.parametrize("window", ["open", "roomy", "tight", "step", "later-top"])
async def test_top_publication_respects_contender_slack_and_eventual_progress(settings, monkeypatch, window):
    """Compete for a free worker while a Top model reply is still in the graph."""
    from polyinference.scheduler import dispatch
    from polyinference.scheduler.dispatch import Dispatcher

    tick = 1.0
    target = now() + timedelta(seconds=20)
    checks = []
    select = Dispatcher._select

    def advance(gate):
        nonlocal tick
        if checks or gate._top_callbacks.get("urgent", (0,))[0] is not None:
            return select(gate)
        # Force three real dispatch passes before publication can finish.
        # Only the scheduler clocks advance. Do not depend on disk speed.
        for elapsed in (0, 0.08, 0.18):
            tick = 1 + elapsed
            gate.clock = lambda: target - timedelta(seconds=0.12 - elapsed)
            select(gate)
            checks.append(any(t.job.id == "peer" for t in gate.active.values()))

    async def serve(*args, **kwargs):
        return reply("near")

    async def calculate(task, *_):
        return task

    monkeypatch.setattr(dispatch, "perf_counter", lambda: tick)
    monkeypatch.setattr(Dispatcher, "_select", advance)
    monkeypatch.setattr(HTTPInference, "generate", serve)
    deadline = {"target_at": target.isoformat()}
    prefs = {"priority": "top" if window == "later-top" else "mid"}
    if window == "tight":
        prefs.update(deadline)
    if window in {"roomy", "step"}:
        prefs["target_at"] = (target + timedelta(seconds=10)).isoformat()
    rows = [simple("urgent", binding="local", preferences={"priority": "top"}),
            host("peer", preferences=prefs, step_preferences={"run": deadline} if window == "step" else {})]
    config = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", calculate)}) as batch:
        results = await asyncio.wait_for(batch.wait(), 6)
    assert all(r["status"] == "completed" for r in results)
    assert checks == [window == "later-top", window in {"tight", "step", "later-top"}, True]


async def test_stalled_preparation_does_not_hold_workers_or_live_arrivals(settings, monkeypatch):
    from polyinference.scheduler.batch import host as batch_host

    entered, release, live, sibling = (asyncio.Event() for _ in range(4))
    original = batch_host.invoke

    async def delayed(io):
        entered.set()
        await release.wait()
        return await original(io)

    async def run(task, documents, dependencies):
        (live if task == "new" else sibling).set()
        return task

    async def generate(client, messages, *args, **kwargs):
        return reply("ready")

    monkeypatch.setattr(batch_host, "invoke", delayed)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = settings.model_copy(update={"max_workers": 1})
    rows = [simple("stalled", binding="local", preferences={"priority": "top"}), host("sibling")]
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)}, allow_add=1) as batch:
        try:
            await asyncio.wait_for(entered.wait(), 5)
            batch.submit(host("new", preferences={"priority": "top"}))
            await asyncio.wait_for(live.wait(), 5)
            await asyncio.wait_for(sibling.wait(), 5)
        finally:
            release.set()
        results = await asyncio.wait_for(batch.wait(), 5)
    assert [r["answer"] for r in results] == ["ready", "sibling", "new"]


async def test_continue_uses_accepted_revision_and_rejects_stale_drafts(settings):
    async def run(task, documents, dependencies):
        return dependencies.get("parent", task)

    programs = {"copy": HostProgram("1", run)}
    inputs = [host("parent")]
    async with open_managed_batch(settings, inputs, allow_add=1, programs=programs) as batch:
        batch.correct("parent", expected_revision=1, task="edited")
        stale = host("child", depends_on=["parent"], dependency_revisions={"parent": 1})
        with pytest.raises(ValueError, match="revision changed"):
            batch.submit(stale)
        batch.submit({**stale, "dependency_revisions": {"parent": 2}})
        assert inspect_batch(settings.state_path, input_id="parent")["used_by"] == ["child"]
        with pytest.raises(ValueError, match="revision 2 is already linked to child"):
            batch.correct("parent", expected_revision=2, task="second edit")
        results = await batch.wait()
        assert [r["answer"] for r in results] == ["edited", "edited"]
    async with open_managed_batch(settings, inputs, allow_add=1, programs=programs) as batch:
        assert await batch.wait() == results


async def test_live_additional_cloud_answer_before_local_release(settings, monkeypatch):
    sent, entered, release = [], asyncio.Event(), asyncio.Event()

    async def generate(client, messages, *args, **kwargs):
        model = client.endpoint.model
        sent.append(model)
        if model == "near":
            entered.set()
            await asyncio.wait_for(release.wait(), 12)
        return reply(model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple("initial", binding="local"), simple("other", binding="local")]
    async with open_managed_batch(settings, rows, allow_add=1) as batch:
        await asyncio.wait_for(entered.wait(), 10)
        request = {"action": "submit", "batch": batch.meta["id"], "config": config_pin(settings, False)}
        candidates = [simple(key, binding="cloud", preferences={"priority": "top"}) for key in ("urgent", "rival")]
        replies = await asyncio.gather(*(command(settings.state_path, {**request, "row": row})
                                         for row in candidates), return_exceptions=True)
        assert sum(isinstance(result, ValueError) for result in replies) == 1
        winner = next(row for row, result in zip(candidates, replies) if isinstance(result, dict))
        for _ in range(200):
            if batch.result(winner["id"]).get("answer") == "far":
                break
            await asyncio.sleep(0.025)
        assert batch.result(winner["id"])["answer"] == "far"
        assert sent == ["near", "far"]
        release.set()
        report = await batch.wait()
        assert [r["answer"] for r in report] == ["near", "near", "far"]
    assert (await command(settings.state_path, {**request, "row": winner}))["status"] == "completed"
    with pytest.raises(ValueError, match="different input"):
        await command(settings.state_path, {**request, "row": {**winner, "task": "change"}})
    async with open_managed_batch(settings, rows, allow_add=1) as batch:
        assert await batch.wait() == report
    assert sent == ["near", "far", "near"]


async def test_paused_restart_revision_controls_and_follower_expiry(settings, monkeypatch):
    from polyinference.runtime.mcp_deadline import MCPDeadline

    called = []

    async def run(task, documents, dependencies):
        called.append(task)
        return task

    programs = {"copy": HostProgram("v1", run)}
    cutoff = (now() + timedelta(minutes=1)).isoformat()
    rows = [host("a"), host("b"), host("c", depends_on=["b"]),
            host("d", depends_on=["a"], preferences={"expires_at": cutoff})]
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        batch.control("a", "pause")
        batch.control("b", "pause")
        first = batch.control("a", "set_priority", priority="Top")
        original = batch.result("a")["cutoff"]
        with pytest.raises(ValueError, match="Correction not applied"):
            batch.correct("a", expected_revision=1, task="cannot rewrite a dependency")
        batch.correct("d", expected_revision=1, task="edited before dispatch")
        with pytest.raises(ValueError):
            batch.correct("d", expected_revision=1, task="stale edit")
        await asyncio.sleep(0.02)
    remaining = MCPDeadline.remaining
    monkeypatch.setattr(MCPDeadline, "remaining",
                        lambda deadline: 0 if deadline.cutoff.isoformat() == cutoff else remaining(deadline))
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        higher = batch.control("b", "set_priority", priority="top")
        assert higher["top_order"] > first["top_order"]
        assert batch.result("a")["cutoff"] == original
        assert batch.result("d")["input_revision"] == 2
        await command(settings.state_path, {"id": "b", "action": "cancel"})
        batch.control("a", "resume")
        assert [r["status"] for r in await batch.wait()] == ["completed", "cancelled", "dependency_failed", "expired"]
    assert called == ["a"]


async def test_live_controls_do_not_advertise_stale_scheduled_starts(settings):
    release = (now() + timedelta(minutes=2)).isoformat()
    rows = [simple("repeat", preferences={"release_at": release})]
    async with open_managed_batch(settings, rows) as batch:
        for _ in range(200):
            if batch.result("repeat").get("blocker") == "scheduled":
                break
            await asyncio.sleep(.01)
        assert batch.result("repeat")["next_event"] == release
        held = batch.control("repeat", "pause")
        assert held["status"] == "paused" and held["next_event"] != release
        assert "earliest start" in held["status_line"] and "resume" in held["status_line"]
        resumed = batch.control("repeat", "resume")
        assert not resumed["paused"] and resumed["next_event"] == release
        receipt = batch.control("repeat", "cancel", request_id="cancel-repeat")
        assert receipt["disposition"] == "applied"
        assert receipt["status"] == "cancelling" and receipt["sent"] is False
        assert receipt.get("next_event") is None and receipt["blocker"] is None
        assert "waiting until" not in receipt["status_line"] and "Not sent" in receipt["status_line"]
        assert not receipt["actions"]
        current, = batch.status()["objectives"]
        assert current["status"] == "cancelling" and "Not sent" in current["status_line"]
        done, = await asyncio.wait_for(batch.wait(), 3)
        assert done["status"] == "cancelled"
        final, = batch.status()["objectives"]
        assert final["sent"] is False and "Not sent" in final["status_line"]
        assert "resume" not in final["status_line"]
        assert batch.control("repeat", "cancel", request_id="cancel-repeat") == receipt


async def test_cancel_during_a_pausing_call_never_confirms_an_early_stop(settings, monkeypatch):
    started, release = asyncio.Event(), asyncio.Event()

    async def generate(client, *_args, **_kwargs):
        started.set()
        await asyncio.wait_for(release.wait(), 5)
        return reply("near")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    async with open_managed_batch(settings, [simple("active", binding="local")]) as batch:
        try:
            await asyncio.wait_for(started.wait(), 3)
            pause = batch.control("active", "pause")
            assert pause["status"] == "pausing"
            receipt = batch.control("active", "cancel")
            assert receipt["status"] == "cancelling"
            assert "Not sent" not in receipt["status_line"]
            row, = batch.status()["objectives"]
            assert row["inference"]["in_flight"] == 1 and row["status"] == "cancelling"
            assert "resume" not in row["status_line"] and "Not sent" not in row["status_line"]
        finally:
            release.set()
        await asyncio.wait_for(batch.wait(), 5)
        final, = batch.status()["objectives"]
        assert final["status"] == "cancelled" and final["sent"] is True
        assert "Model submission confirmed" in final["status_line"]
        assert "resume" not in final["status_line"]


async def test_inspect_only_explicit_accepted_task_while_paused(settings):
    release = (now() + timedelta(minutes=2)).isoformat()
    rows = [simple("notice", preferences={"release_at": release}, documents={"secret.txt": "private file"})]
    async with open_managed_batch(settings, rows) as batch:
        batch.control("notice", "pause")
        state = settings.state_path
        assert inspect_batch(state, input_id="notice")["task"] == "private notice"
        receipt = batch.correct("notice", expected_revision=1, task="Close at 2 instead")
        assert "input revision 2" in receipt["status_line"]
        for public in (receipt, inspect_batch(state), inspect_batch(state, "notice")):
            assert all(s not in json.dumps(public) for s in ("private notice", "Close at 2", "private file"))
        assert inspect_batch(state, input_id="notice") == {
            "id": "notice", "input_revision": 2, "control_revision": receipt["control_revision"],
            "task": "Close at 2 instead"}
        with pytest.raises(ValueError, match="Unknown invocation"):
            inspect_batch(state, input_id="missing")
        with pytest.raises(ValueError):
            inspect_batch(state, "notice", input_id="notice")
        batch.correct("notice", expected_revision=2, task="Close at noon")
        with pytest.raises(ValueError, match="revision changed"):
            batch.control("notice", "resume", revision=receipt["control_revision"])
        assert inspect_batch(state, input_id="notice")["input_revision"] == 3
        assert batch.result("notice")["paused"] is True
        batch.control("notice", "cancel")
        await asyncio.wait_for(batch.wait(), 3)
    # A stale or damaged input must never fall back to the original text.
    with sqlite3.connect(state / "records.sqlite") as db:
        db.execute("UPDATE records SET body=? WHERE key=?",
                   (json.dumps({"task": "forged answer"}), "scheduler/batch/input/notice/3"))
    with pytest.raises(ValueError, match="Accepted task is unavailable"):
        inspect_batch(state, input_id="notice")


async def test_pinned_edit_explains_what_still_uses_the_unchanged_input(settings, monkeypatch):
    async def unexpected(*args, **kwargs):
        pytest.fail("No work should reach a provider")

    monkeypatch.setattr(HTTPInference, "generate", unexpected)
    release = (now() + timedelta(minutes=5)).isoformat()
    jobs = [simple("pickup", preferences={"release_at": release}),
            simple("notice", depends_on=["pickup"]), simple("labels", depends_on=["pickup"]),
            simple("archive", depends_on=["labels"])]
    state = settings.state_path
    async with open_managed_batch(settings, jobs) as batch:
        request = {"action": "correct", "id": "pickup", "revision": 1, "task": "private recount"}
        with pytest.raises(ValueError, match="Correction not applied") as failure:
            await command(state, request)
        message = str(failure.value)
        assert "notice" in message and "1 more" in message and "revision 1" in message
        assert "may still run" in message and "cancel" in message and "--input" in message
        assert "release_at" in message and "run immediately" in message
        original = inspect_batch(state, input_id="pickup")
        assert original["used_by"] == ["notice", "labels"]
        assert original["task"] == "private pickup" and original["input_revision"] == 1
        assert "private" not in message and "private" not in json.dumps(batch.status())
        batch.control("pickup", "pause")
        with pytest.raises(ValueError, match="still paused"):
            await command(state, request)
        batch.control("notice", "cancel")
        assert inspect_batch(state, input_id="pickup")["used_by"] == ["notice", "labels"]
        with pytest.raises(ValueError, match="already linked to notice"):
            await command(state, request)
        batch.control("pickup", "cancel")
        await asyncio.wait_for(batch.wait(), 4)
    assert inspect_batch(state, input_id="pickup")["used_by"] == ["notice", "labels"]
    failed = inspect_batch(state, "labels")
    assert "pickup (revision 1, cancelled)" in failed["status_line"]
    assert "private" not in json.dumps(failed)
    assert inspect_batch(state, "archive")["status_line"].endswith("labels (revision 1, dependency failed)")
    with sqlite3.connect(state / "records.sqlite") as db:
        key = "scheduler/batch/state/notice"
        for change in ("UPDATE records SET body='broken' WHERE key=?", "DELETE FROM records WHERE key=?"):
            db.execute(change, (key,))
            db.commit()
            damaged = inspect_batch(state, input_id="pickup")
            assert "dependency_warning" in damaged and "used_by" not in damaged


def test_old_start_record_drops_queue_forecast_and_tolerates_missing_prerequisite():
    from polyinference.scheduler.batch.operator import _linked_states, _status_line, view

    process = {"status": "waiting", "position": 1, "provider": {"selected": False, "binding": "local"},
               "reason": "physical pool busy", "estimated_finish": (now() + timedelta(minutes=2)).isoformat()}
    row = {"id": "note", "status": "running", "accepted_at": now().isoformat(), "input_revision": 1,
           "depends_on": ["plan"], "dependency_revisions": {"plan": 2}, "process": process,
           "cancelled": False, "paused": False, "inference": {"in_flight": 1}}
    detail = view(row)
    assert detail["process"]["status"] == "running"
    assert detail["process"]["provider"] is None and detail["process"]["position"] is None
    assert process["status"] == "waiting" and process["position"] == 1
    for invalid in (None, [], {"id": "plan"}, {"id": "other", "status": "completed", "input_revision": 2}):
        line = _status_line(detail, _linked_states(detail, lambda _: invalid))
        assert "Waiting for a result" in line and "plan (revision 2, unconfirmed)" in line
        assert all(token not in line for token in ("candidate", "position", "estimated", "slots in use"))


async def test_start_publishes_selected_provider_and_replaces_the_waiting_projection(settings, monkeypatch):
    from polyinference.scheduler.batch.host import Batch

    saved, started = Batch._save, []

    def capture(batch, key, *args, **changes):
        receipt = saved(batch, key, *args, **changes)
        if changes.get("status") == "running":
            started.append((key, receipt.get("process")))
        return receipt

    async def generate(client, *_args, **_kwargs):
        await asyncio.sleep(0.05)
        return reply("done")

    monkeypatch.setattr(Batch, "_save", capture)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple(key, binding="local") for key in ("one", "two")]
    async with open_managed_batch(settings, rows) as batch:
        assert all(r["status"] == "completed" for r in await batch.wait())
    assert {key for key, _ in started} == {"one", "two"}
    for _, state in started:
        assert state and state["status"] == "running" and state["position"] is None
        assert state["provider"]["binding"] == "local" and state["provider"]["selected"]


async def test_scheduled_prerequisite_in_overview_changes_without_disclosing_the_answer(settings, monkeypatch, capsys):
    from types import SimpleNamespace

    from polyinference.scheduler.batch.cli import _main, _overview
    from polyinference.scheduler.batch.operator import _display_time

    started, finish = asyncio.Event(), asyncio.Event()

    async def generate(client, *_args, **_kwargs):
        started.set()
        await asyncio.wait_for(finish.wait(), 6)
        return reply("private answer")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple("screen", binding="local", preferences={
                "stop_sending_at": (now() + timedelta(minutes=2)).isoformat(),
                "expires_at": (now() + timedelta(minutes=3)).isoformat()}),
            simple("summary", depends_on=["screen"], preferences={
                "release_at": (now() + timedelta(minutes=5)).isoformat()})]
    async with open_managed_batch(settings, rows) as batch:
        try:
            await asyncio.wait_for(started.wait(), 4)
            before = _overview(batch.status())["overview"][1]
            assert "earliest start" in before and "Prerequisite screen (revision 1, running)" in before
            # A single unfinished result must explain the same committed
            # work as the overview, including an active model handoff.
            live, waiting = batch.status()["objectives"]
            await _main(SimpleNamespace(command="scheduler-status", state_directory=settings.state_path,
                                        input=None, result="screen", watch=False))
            focused = json.loads(capsys.readouterr().out)
            assert list(focused)[:2] == ["status_line", "timing"]
            assert _display_time(live["cutoff"]) in focused["timing"]
            assert _display_time(live["stop_sending_at"]) in focused["timing"]
            assert "in-flight replies" in focused["timing"]
            assert "in-flight replies" not in batch.result("summary")["timing"]
            # Estimates may turn into overruns between two independent reads.
            assert "No need to resend" in live["status_line"] and "No need to resend" in focused["status_line"]
            assert focused["inference"] == live["inference"]
            assert focused["inference"]["in_flight"] == 1
            assert focused["sent"] == live["sent"]
            assert "private" not in json.dumps(focused)
            assert batch.result("summary")["status_line"] == waiting["status_line"]
            assert "Only named results carry over" in _overview(batch.status())["inspect"]
            inputs = inspect_batch(settings.state_path, input_id="summary")
            assert inputs["prerequisites"] == [
                {"id": "screen", "input_revision": 1, "result_receipt": "not recorded"}]
            assert "Waiting to load" in inputs["dependency_status"]
            assert "screen (revision 1, running)" in inputs["dependency_status"]
            finish.set()
            async with asyncio.timeout(5):
                while batch.result("screen")["status"] != "completed":
                    await asyncio.sleep(0.02)
            after = _overview(batch.status())["overview"][1]
            assert "earliest start" in after and "Prerequisite screen (revision 1, completed)" in after
            waiting = batch.result("summary")
            assert waiting["status_line"] == batch.status()["objectives"][1]["status_line"]
            assert "private answer" not in json.dumps(waiting)
            assert "inference" not in waiting
            assert "status_line" not in batch.result("screen")
            assert "timing" not in batch.result("screen")
            assert "private" not in before + after
            assert "waiting for screen" not in after
            ready = inspect_batch(settings.state_path, input_id="summary")
            assert "Waiting to load" in ready["dependency_status"]
            assert "screen (revision 1, completed)" in ready["dependency_status"]
            assert "private answer" not in json.dumps(ready)
        finally:
            finish.set()
            batch.control("summary", "cancel")
            await asyncio.wait_for(batch.wait(), 6)


async def test_input_inspection_can_confirm_only_the_named_result_was_loaded(settings, monkeypatch):
    async def generate(client, *_args, **_kwargs):
        return reply("private answer")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple("screen", binding="local", documents={"private.txt": "private file"}),
            simple("chairs", binding="local"), simple("summary", depends_on=["screen"], binding="local")]
    async with open_managed_batch(settings, rows) as batch:
        await asyncio.wait_for(batch.wait(), 9)
    value = inspect_batch(settings.state_path, input_id="summary")
    assert value["prerequisites"] == [{"id": "screen", "input_revision": 1, "result_receipt": "loaded"}]
    assert "dependency_status" not in value
    assert all(s not in json.dumps(value) for s in ("private answer", "private file", "chairs", "private.txt"))
    assert "prerequisites" not in inspect_batch(settings.state_path, input_id="chairs")
    # Do not certify receipt if the recorded list or a pinned digest is inconsistent.
    with sqlite3.connect(settings.state_path / "records.sqlite") as db:
        key = "scheduler/batch/dependencies/summary"
        saved = json.loads(db.execute("SELECT body FROM records WHERE key=?", (key,)).fetchone()[0])
        for damaged in ([*saved], {**saved, "chairs": saved["screen"]},
                        {"screen": {**saved["screen"], "output": "mismatch"}}):
            db.execute("UPDATE records SET body=? WHERE key=?", (json.dumps(damaged), key))
            db.commit()
            source, = inspect_batch(settings.state_path, input_id="summary")["prerequisites"]
            assert source["result_receipt"] == "unconfirmed"
        db.execute("UPDATE records SET body=? WHERE key=?", (json.dumps(saved), key))
        for path, damaged in (("state", ["broken"]), ("result", "unreadable"),
                              ("result", {"artifact": "missing"})):
            record = f"scheduler/batch/{path}/screen"
            original, = db.execute("SELECT body FROM records WHERE key=?", (record,)).fetchone()
            db.execute("UPDATE records SET body=? WHERE key=?", (json.dumps(damaged), record))
            db.commit()
            inspected = inspect_batch(settings.state_path, input_id="summary")
            source, = inspected["prerequisites"]
            assert source["result_receipt"] == "unconfirmed"
            if path == "state":
                assert "dependency_status" not in inspected
                assert "dependency_warning" in inspected and "used_by" not in inspected
                with pytest.raises(ValueError, match="Unknown invocation"):
                    inspect_batch(settings.state_path, input_id="screen")
            db.execute("UPDATE records SET body=? WHERE key=?", (original, record))


def test_focused_status_shows_soft_target_and_prerequisite_start_in_local_time(monkeypatch):
    from polyinference.scheduler.batch import operator

    at = now()
    monkeypatch.setattr(operator, "now", lambda: at)
    start = (at + timedelta(minutes=2)).isoformat()
    target = (at + timedelta(minutes=5)).isoformat()
    end = (at + timedelta(minutes=9)).isoformat()
    item = {"status": "queued", "blocker": "dependency", "target_at": target, "cutoff": end,
            "depends_on": ["unloading"], "dependency_revisions": {"unloading": 1}}
    parent = {"input_revision": 1, "status": "queued", "release_at": start}
    peers = {"unloading": parent}
    line = operator._status_line(item, peers)
    assert "unloading (revision 1, queued)" in line
    assert "earliest start " + operator._display_time(start) in line
    assert "Soft target " + operator._display_time(target) in line
    assert "Soft target" not in operator._status_line(dict(item, target_at=end), peers)
    parent["input_revision"] = 2
    assert "earliest start" not in operator._status_line(item, peers)
    parent["input_revision"] = 1
    for unreadable in ("not recorded", "2027-01-01T10:00:00", {"stamp": 1}):
        parent["release_at"] = unreadable
        assert "earliest start" not in operator._status_line(item, peers)
    parent["release_at"] = start
    monkeypatch.setattr(operator, "now", lambda: at + timedelta(minutes=6))
    line = operator._status_line(item, peers)
    assert "earliest start" not in line and "target passed" in line
    assert "target passed" not in operator._status_line(dict(item, status="cancelled"), peers)
    assert "Soft target" not in operator._status_line(dict(item, target_at=None), peers)


def test_overview_separates_batch_deadline_from_per_task_send_and_completion_limits():
    from polyinference.scheduler.batch.cli import _overview
    from polyinference.scheduler.batch.operator import _display_time

    end = now() + timedelta(hours=1)
    finish = (end - timedelta(minutes=15)).isoformat()
    send = (end - timedelta(minutes=20)).isoformat()
    row = {"id": "gate", "status": "queued", "stop_sending_at": send, "cutoff": finish}
    snapshot = {"cutoff": end.isoformat(), "objectives": [row, {"status": "rejected"}]}
    note = _overview(snapshot)["timing"]
    assert "Batch cutoff" in note and _display_time(end.isoformat()) in note
    assert "Task cutoff" in note and _display_time(finish) in note
    assert "New model requests stop at" in note and _display_time(send) in note
    assert "in-flight replies" in note
    snapshot["objectives"].append({"status": "queued", "cutoff": send, "stop_sending_at": send})
    assert "different cutoffs" in _overview(snapshot)["timing"]
    assert "in-flight replies" in _overview(snapshot)["timing"]
    assert "timing" not in snapshot
    row["stop_sending_at"] = finish
    assert "in-flight replies" not in _overview(snapshot)["timing"]


def test_checkpoint_status_requires_matched_parent_and_process():
    from types import SimpleNamespace

    from polyinference.scheduler.batch.operator import _continued_step

    graph = "general-agents/invocations/a/graph/"
    attempt = SimpleNamespace(objective_id="a", process_id="ga-a.simple-general-decide-1")
    intent = {"pid": attempt.process_id, "parent": "c1"}
    receipt = {"checkpoint": "c1", "outcome": {"step": "decide-0"}}
    records = {graph + "intent/decide-1": (1, intent), graph + "consumed/decide-0": (1, receipt)}
    assert _continued_step(records, attempt)
    for key, value in (("parent", "c2"), ("pid", "other")):
        assert not _continued_step({**records, graph + "intent/decide-1": (1, {**intent, key: value})}, attempt)
    for bad in (None, "missing", [], {**receipt, "outcome": {"step": "lookup-0"}}):
        assert not _continued_step({**records, graph + "consumed/decide-0": (1, bad)}, attempt)


def test_cli_overview_includes_scheduled_and_rejected_rows_without_result_content():
    from polyinference.scheduler.batch.cli import _overview

    report = {"objectives": [
        {"id": "first", "status": "scheduled", "status_line": "waiting until 09:30 EST", "priority": "mid"},
        {"index": 1, "status": "rejected", "error": "invalid id"},
        {"id": "rush", "status": "running", "priority": "top", "status_line": "Model request · local"},
        {"id": "first", "status": "rejected", "error": "changed repeat"},
        {"id": "old", "status": "cancelled", "answer": "private"},
    ]}
    assert _overview(report)["overview"] == [
        "first [mid] waiting until 09:30 EST", "Row 2 rejected", "rush [top] Model request · local",
        "first rejected", "old cancelled",
    ]
    assert "overview" not in report


def test_cli_preview_status_and_direct_fallback(tmp_path, settings, monkeypatch, capsys):
    config, manifest = tmp_path / "config.json", tmp_path / "rows.json"
    config.write_text(settings.model_dump_json())
    manifest.write_text(json.dumps([simple("one", binding="local")]))
    sent = []

    async def generate(client, messages, *args, **kwargs):
        sent.append(client.endpoint.model)
        return reply(client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    monkeypatch.setattr(cli, "load_saved_credentials", lambda: None)

    def invoke(*argv):
        monkeypatch.setattr(sys, "argv", ["polyinference", *map(str, argv)])
        cli.main()
        return json.loads(capsys.readouterr().out)

    assert invoke("run-agents", config, manifest, "--preview")[0]["status"] == "eligible"
    with pytest.raises(SystemExit):
        invoke("run-agents", config, manifest, "--add-to", "")
    assert not settings.state_path.exists()
    result = invoke("run-agents", config, manifest)
    assert result[0]["answer"] == "near"
    assert invoke("scheduler-status", settings.state_path, "--result", "one") == result[0]
    assert invoke("scheduler-status", settings.state_path, "--input", "one") == {
        "id": "one", "input_revision": 1, "control_revision": 1, "task": "private one"}
    for flags in ((), ("--watch",)):
        report = invoke("scheduler-status", settings.state_path, *flags)
        assert "--input ID" in report["inspect"] and "--result ID" in report["inspect"]
        assert "private one" not in json.dumps(report)
        assert next(iter(report)) == "overview"
        row = report["objectives"][0]
        assert report["overview"] == [f"one [{row['priority']}] {row['status_line']}"]
        assert "private" not in json.dumps(report["overview"])
        assert report["objectives"] == inspect_batch(settings.state_path)["objectives"]
    assert inspect_batch(settings.state_path)["finished"]
    monkeypatch.setenv("POLYINFERENCE_SCHEDULER", "off")
    with pytest.raises(SystemExit):
        invoke("run-agents", config, manifest)
    config.write_text(settings.model_copy(update={"state_directory": str(tmp_path / "direct")}).model_dump_json())
    assert invoke("run-agents", config, manifest)[0]["answer"] == "near"
    monkeypatch.delenv("POLYINFERENCE_SCHEDULER")
    assert invoke("run-agents", config, manifest)[0]["answer"] == "near"
    assert sent == ["near", "near"]


def test_paired_contested_cli_acceptance(settings, monkeypatch, tmp_path, capsys):
    """One local slot, three identical arrivals and a clock advancing one tick per accepted result.

    Start the urgent question while a calculation is in service and a routine job
    is queued. In managed mode the operator promotes the question after submission.
    A tick includes graph delivery, not just the provider reply. No wall-time gain
    is inferred from this deterministic deadline comparison.
    """
    from polyinference.general_agents.os_v1 import V1AgentIO

    expected = {"active": "20", "routine": "11", "urgent": "56"}
    due = {"active": 1, "routine": 3, "urgent": 2}
    tasks = {"active": "11 + 9", "routine": "19 - 8", "urgent": "7 * 8"}
    manifest = tmp_path / "paired.json"
    manifest.write_text(json.dumps([simple(k, task=task, binding="local") for k, task in tasks.items()]))
    monkeypatch.setattr(cli, "load_saved_credentials", lambda: None)
    original = V1AgentIO.model

    def exercise(mode):
        started, order = asyncio.Event(), []
        config = tmp_path / (mode + ".json")
        cfg = settings.model_copy(update={"max_workers": 3, "state_directory": str(tmp_path / mode)})
        config.write_text(cfg.model_dump_json())
        monkeypatch.setenv("POLYINFERENCE_SCHEDULER", mode)
        monkeypatch.setattr(sys, "argv", ["polyinference", "run-agents", str(config), str(manifest)])

        async def until(check):
            async def ready():
                while not check():
                    await asyncio.sleep(0.005)

            await asyncio.wait_for(ready(), 10)

        def queued():
            if mode == "on":
                return len(first.dispatcher.waiting)
            return len(first.runtime.admission["local"].queues[0])

        first = None

        async def arrive(io, *args, **kwargs):
            nonlocal first
            if io.invocation_id == "active":
                first = io
            else:
                await asyncio.wait_for(started.wait(), 10)
                if io.invocation_id == "urgent":
                    await until(lambda: queued() == 1)
            return await original(io, *args, **kwargs)

        async def generate(client, messages, *args, **kwargs):
            assert client.endpoint.model == "near"
            key, = [k for k, task in tasks.items() if task in str(messages)]
            if not order:
                started.set()
                await until(lambda: queued() == 2)
                if mode == "on":
                    await command(cfg.state_path, {"action": "set_priority", "id": "urgent", "priority": "top"})
            else:
                receipt = f"general-agents/invocations/{order[-1]}/result/simple"
                await until(lambda: first.runtime.records.get(receipt))
                assert first.runtime.records.get(receipt)[1]["answer"] == expected[order[-1]]
            order.append(key)
            return {"model": "near", "text": json.dumps({"final": expected[key]}), "usage": {"total_tokens": 5}}

        monkeypatch.setattr(V1AgentIO, "model", arrive)
        monkeypatch.setattr(HTTPInference, "generate", generate)
        cli.main()
        results = json.loads(capsys.readouterr().out)
        assert {row["id"]: row["answer"] for row in results} == expected
        assert len(order) == len(expected)
        return {key for tick, key in enumerate(order, 1) if tick <= due[key]}

    assert exercise("off") == {"active", "routine"}
    assert exercise("on") == {"active", "routine", "urgent"}


async def test_known_failure_releases_host_seat_for_other_objective(settings):
    async def run(task, docs, dependencies):
        if task == "bad":
            raise RuntimeError("private error")
        return task

    settings = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(settings, [host("bad"), host("good")],
                                  programs={"copy": HostProgram("1", run)}) as batch:
        failed, success = await asyncio.wait_for(batch.wait(), 5)
        assert failed["status"] == "failed" and "private error" not in str(failed)
        assert success["answer"] == "good"
        assert batch.records.get("process-residency/batch-bad.host-run")[1]["state"] == "hibernated"


async def test_pause_during_provider_turn_then_close_and_resume_original_budget(settings, monkeypatch):
    entered, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def generate(client, messages, *args, **kwargs):
        calls.append(client.endpoint.model)
        if len(calls) == 1:
            entered.set()
            await asyncio.wait_for(release.wait(), 10)
            return {"text": '{"lookup":"fact"}', "model": "near", "usage": {"total_tokens": 5}}
        return reply("near")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple("held", documents={"source": "fact"}, binding="local", budget={"max_calls": 1})]
    async with open_managed_batch(settings, rows) as batch:
        await asyncio.wait_for(entered.wait(), 10)
        before = batch.result("held")
        request = batch.control("held", "pause")
        assert request["requested"] == "pause"
        assert batch.dispatcher.snapshot("held")["status"] == "pausing"
        release.set()
        for _ in range(200):
            if batch.result("held")["status"] == "paused":
                break
            await asyncio.sleep(0.02)
        assert batch.result("held")["status"] == "paused"
        assert not batch.records.scan("effect/ga-effect-ga-held.simple-tool")
    async with open_managed_batch(settings, rows) as batch:
        assert batch.result("held")["cutoff"] == before["cutoff"]
        batch.control("held", "resume")
        assert (await asyncio.wait_for(batch.wait(), 10))[0]["status"] == "failed"
        assert batch.records.scan("effect/ga-effect-ga-held.simple-tool")
        assert batch.status()["objectives"][0]["inference"]["attempts"] == 1
    assert calls == ["near"]


@pytest.mark.parametrize("workflow", [False, True])
async def test_paused_before_first_send_expires_after_restart(settings, monkeypatch, workflow):
    from polyinference.runtime.mcp_deadline import MCPDeadline

    async def unexpected(*args, **kwargs):
        pytest.fail("An expired request cannot send")

    monkeypatch.setattr(HTTPInference, "generate", unexpected)
    stop = now() + timedelta(minutes=2)
    task = host("one") if workflow else simple("one")
    step = "read" if workflow else "decide-0"
    programs = {"copy": Workflow("1", (WorkStep("read", prompt="Read the notes"),), "read")} if workflow else {}
    rows = [{**task, "preferences": {"stop_sending_at": stop.isoformat()},
             "step_preferences": {step: {"not_before": (stop - timedelta(minutes=1)).isoformat()}}},
            simple("follow", depends_on=["one"])]
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        for _ in range(200):
            if batch.dispatcher.waiting:
                break
            await asyncio.sleep(0.01)
        assert batch.dispatcher.waiting and batch.rows["one"]["claimed_at"]
        batch.control("one", "pause")
        assert not batch.records.scan("effect/")
    remaining = MCPDeadline.remaining
    monkeypatch.setattr(MCPDeadline, "remaining",
                        lambda deadline: 0 if deadline.cutoff == stop else remaining(deadline))
    for _ in range(2):
        async with open_managed_batch(settings, rows, programs=programs) as batch:
            one, follow = await asyncio.wait_for(batch.wait(), 3)
            assert (one["status"], follow["status"]) == ("expired", "dependency_failed")
            assert batch.status()["objectives"][0]["sent"] is False
            assert not batch.records.scan("effect/")


async def test_paused_workflow_can_use_prior_reply_after_send_cutoff(settings, monkeypatch):
    from polyinference.runtime.mcp_deadline import MCPDeadline

    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append(client.endpoint.model)
        batch.control("one", "pause")
        return {"text": "retained", "model": client.endpoint.model, "usage": {"total_tokens": 5}}

    async def finish(task, documents, inputs):
        return inputs["read"]

    monkeypatch.setattr(HTTPInference, "generate", generate)
    program = Workflow("1", (WorkStep("read", prompt="Read the notes"),
                             WorkStep("finish", after=("read",), compute=finish)), "finish")
    stop = now() + timedelta(minutes=1)
    rows = [host("one", preferences={"stop_sending_at": stop.isoformat()}, budget={"max_calls": 1})]
    async with open_managed_batch(settings, rows, programs={"copy": program}) as batch:
        for _ in range(200):
            if batch.dispatcher.waiting and batch.records.get("scheduler/workflow/one/read"):
                break
            await asyncio.sleep(0.01)
        assert batch.rows["one"]["paused"] and batch.records.get("scheduler/workflow/one/read")
    remaining = MCPDeadline.remaining
    monkeypatch.setattr(MCPDeadline, "remaining",
                        lambda deadline: 0 if deadline.cutoff == stop else remaining(deadline))
    await command(settings.state_path, {"action": "resume", "id": "one"})
    async with open_managed_batch(settings, rows, programs={"copy": program}) as batch:
        one, = await asyncio.wait_for(batch.wait(), 3)
        assert one["answer"] == "retained"
        assert len(calls) == batch.status()["objectives"][0]["inference"]["attempts"] == 1


@pytest.mark.parametrize("live", [False, True])
async def test_large_batch_starts_top_without_constructing_every_driver(settings, live):
    running, release = asyncio.Event(), asyncio.Event()
    actions = []

    async def run(task, documents, dependencies):
        actions.append(task)
        running.set()
        await release.wait()
        return task

    rows = [host(f"ordinary-{i}") for i in range(12)]
    top = host("urgent", preferences={"priority": "top"})
    if not live:
        rows.append(top)
    config = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)},
                                  allow_add=int(live)) as batch:
        try:
            await asyncio.wait_for(running.wait(), 5)
            assert len(batch.tasks) <= 4
            pending = batch.result("ordinary-11")
            assert pending["blocker"] == "preparation" and pending["sent"] is False
            batch.correct("ordinary-11", expected_revision=1, task="edited")
            if live:
                batch.submit(top)
                async with asyncio.timeout(3):
                    while not any(t.job.id == "urgent" for t in batch.dispatcher.waiting.values()):
                        await asyncio.sleep(.01)
        finally:
            release.set()
        results = await asyncio.wait_for(batch.wait(), 12)
    assert len(results) == len(actions) == 13 and actions[int(live)] == "urgent"
    assert all(row["status"] == "completed" for row in results)
    assert "edited" in actions


@pytest.mark.parametrize("offline", [False, True])
async def test_deferred_ready_wait_excludes_pause_across_restart(settings, offline):
    from polyinference.scheduler.dispatch import Dispatcher

    at = now()
    hold, release = asyncio.Event(), asyncio.Event()
    seen = []

    def controller(runtime):
        return Dispatcher(runtime, clock=lambda: at)

    async def run(task, documents, dependencies):
        seen.append(task)
        hold.set()
        await release.wait()
        return task

    rows = [host(f"order-{i}") for i in range(8)]
    options = {"programs": {"copy": HostProgram("1", run)}, "controller_factory": controller}
    config = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(config, rows, **options) as batch:
        try:
            await asyncio.wait_for(hold.wait(), 4)
            key = "order-7"
            assert batch.result(key)["blocker"] == "preparation"
            at += timedelta(seconds=7)
            assert batch.control(key, "pause")["eligible_seconds"] == 7
            batch.control(key, "set_priority", priority="top")
        finally:
            release.set()
    assert seen == ["order-0"]
    at += timedelta(minutes=5)
    if offline:
        await command(config.state_path, {"id": key, "action": "resume"})
    async with open_managed_batch(config, rows, **options) as batch:
        if not offline:
            assert batch.result(key)["eligible_seconds"] == 7
            batch.control(key, "resume")
        at += timedelta(seconds=3)
        results = await asyncio.wait_for(batch.wait(), 10)
        assert batch.rows[key]["eligible_seconds"] == 10
    assert seen[1] == key and len(set(seen)) == len(seen) == 8
    assert all(row["status"] == "completed" for row in results)


def interrupt_write(batch, monkeypatch, matches, after_commit):
    """Drop one publication or its acknowledgement, then let cleanup use healthy storage."""
    publish = batch.records.compare_and_publish

    def interrupt(expected, updates, immutable=None):
        if matches(updates, immutable or {}):
            monkeypatch.setattr(batch.records, "compare_and_publish", publish)
            if after_commit:
                publish(expected, updates, immutable)
            raise sqlite3.OperationalError("simulated journal interruption")
        return publish(expected, updates, immutable)

    monkeypatch.setattr(batch.records, "compare_and_publish", interrupt)


@pytest.mark.parametrize("after_commit", [False, True])
@pytest.mark.parametrize("action", ["cancel", "pause", "resume", "set_priority", "correct", "submit"])
async def test_lost_live_publication_withdraws_grants_until_reopen(settings, monkeypatch, action, after_commit):
    from polyinference.scheduler.batch.operator import STATE

    seen = []

    async def generate(client, messages, *_args, **_kwargs):
        seen.append("revised" if "revised" in json.dumps(messages) else "original")
        return reply(seen[-1])

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple("one", binding="local", documents={})]
    extra = simple("two", binding="local", documents={})
    control = {"request_id": "retry-safe", "priority": "top" if action == "set_priority" else None}
    async with open_managed_batch(settings, rows, allow_add=1) as batch:
        if action == "resume":
            batch.control("one", "pause")
        key = "two" if action == "submit" else "one"
        interrupt_write(batch, monkeypatch, lambda changes, _: STATE + key in changes, after_commit)
        with pytest.raises(sqlite3.OperationalError, match="journal interruption"):
            if action == "submit":
                batch.submit(extra)
            elif action == "correct":
                batch.correct(key, expected_revision=1, task="revised")
            else:
                batch.control(key, action, **control)
        assert batch.closed and batch.dispatcher.unavailable
        with pytest.raises(sqlite3.OperationalError, match="journal interruption"):
            await asyncio.wait_for(batch.wait(), 3)
    assert not seen
    async with open_managed_batch(settings, rows, allow_add=1) as batch:
        if action == "submit":
            assert (key in batch.rows) == after_commit
            batch.submit(extra)
        elif action == "correct":
            assert batch.rows[key]["input_revision"] == 1 + after_commit
            if not after_commit:
                batch.correct(key, expected_revision=1, task="revised")
        else:
            revision = 2 if action == "resume" else 1
            assert batch.rows[key].get("control_revision", 1) == revision + after_commit
            receipt = batch.control(key, action, **control)
            assert receipt["disposition"] == "applied" and receipt["control_revision"] == revision + 1
            if action == "pause":
                assert batch.rows[key]["paused"]
                batch.control(key, "resume")
            if action == "set_priority":
                assert batch.rows[key]["priority"] == "top"
        results = await asyncio.wait_for(batch.wait(), 6)
        assert len(results) == 1 + (action == "submit")
        assert all(r["status"] == ("cancelled" if action == "cancel" else "completed") for r in results)
    assert seen == ([] if action == "cancel" else ["revised" if action == "correct" else "original"] * len(results))


@pytest.mark.parametrize("after_commit", [False, True])
async def test_live_cancel_error_cannot_be_overwritten_by_an_issued_grant(settings, monkeypatch, after_commit):
    from polyinference.scheduler.batch.operator import STATE, OperatorError

    entered, release = asyncio.Event(), asyncio.Event()
    seen = []

    async def generate(client, *_args, **_kwargs):
        seen.append(client.endpoint.model)
        entered.set()
        await release.wait()
        return reply("settled")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple("one", binding="local", documents={}, budget={"max_calls": 1})]
    request = {"id": "one", "action": "cancel", "request_id": "cancel-once"}
    async with open_managed_batch(settings, rows) as batch:
        try:
            await asyncio.wait_for(entered.wait(), 5)
            interrupt_write(batch, monkeypatch, lambda changes, _: changes.get(STATE + "one", {}).get("cancelled"),
                            after_commit)
            with pytest.raises(OperatorError, match="Inspect the original batch"):
                await command(settings.state_path, request)
            assert batch.closed and batch.dispatcher.unavailable
        finally:
            release.set()
        with pytest.raises(sqlite3.OperationalError, match="journal interruption"):
            await asyncio.wait_for(batch.wait(), 5)
        await asyncio.wait_for(asyncio.gather(*batch.tasks.values()), 5)
        row = batch.records.get(STATE + "one")[1]
        assert row["cancelled"] == after_commit and row["status"] not in {"failed", "completed"}
    for _ in range(2):
        async with open_managed_batch(settings, rows) as batch:
            if after_commit:
                assert batch.control("one", "cancel", request_id="cancel-once")["disposition"] == "applied"
            result, = await asyncio.wait_for(batch.wait(), 5)
            assert result["status"] == ("cancelled" if after_commit else "completed")
            if not after_commit:
                assert result["answer"] == "settled"
            assert seen == ["near"]


@pytest.mark.parametrize("after_commit", [False, True])
@pytest.mark.parametrize("stage", ["running", "graph-result"])
async def test_batch_publication_interruptions_keep_one_call_recoverable(settings, monkeypatch, stage, after_commit):
    from polyinference.scheduler.batch.operator import STATE

    seen = []

    async def generate(client, *_args, **_kwargs):
        seen.append(client.endpoint.model)
        return reply("retained")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple("one", binding="local", documents={}, budget={"max_calls": 1})]
    async with open_managed_batch(settings, rows) as batch:
        def matches(changes, immutable):
            if stage == "running":
                return bool(changes.get(STATE + "one", {}).get("last_progress"))
            return "general-agents/invocations/one/result/simple" in immutable

        interrupt_write(batch, monkeypatch, matches, after_commit)
        with pytest.raises(sqlite3.OperationalError, match="journal interruption"):
            await asyncio.wait_for(batch.wait(), 6)
        assert batch.closed and batch.dispatcher.unavailable
        assert batch.result("one")["status"] not in {"failed", "expired"}
        assert seen == ([] if stage == "running" else ["near"])
    for _ in range(2):
        async with open_managed_batch(settings, rows) as batch:
            result, = await asyncio.wait_for(batch.wait(), 6)
            assert result["status"] == "completed" and result["answer"] == "retained"
            assert seen == ["near"]


@pytest.mark.parametrize("after_commit", [False, True])
@pytest.mark.parametrize("step", ["read", "join"])
async def test_branch_publication_recovers_one_model_call(settings, monkeypatch, step, after_commit):
    seen = []

    async def generate(client, *_args, **_kwargs):
        seen.append(client.endpoint.model)
        return {"text": "retained", "model": client.endpoint.model, "usage": {"total_tokens": 5}}

    async def join(task, documents, inputs):
        seen.append("join")
        return inputs["read"]

    monkeypatch.setattr(HTTPInference, "generate", generate)
    program = Workflow("1", (WorkStep("read", prompt="Read", role="local"),
                             WorkStep("join", after=("read",), compute=join)), "join")
    rows = [host("one", budget={"max_calls": 1})]
    options = {"programs": {"copy": program}}
    async with open_managed_batch(settings, rows, **options) as batch:
        key = "scheduler/workflow/one/" + step
        interrupt_write(batch, monkeypatch, lambda changes, immutable: key in immutable, after_commit)
        with pytest.raises(sqlite3.OperationalError, match="journal interruption"):
            await asyncio.wait_for(batch.wait(), 6)
        assert batch.closed and batch.dispatcher.unavailable
        assert batch.result("one")["status"] not in {"failed", "expired"}
        assert seen == (["near"] if step == "read" else ["near", "join"])
    for _ in range(2):
        async with open_managed_batch(settings, rows, **options) as batch:
            result, = await asyncio.wait_for(batch.wait(), 6)
            assert result["status"] == "completed" and result["answer"] == "retained"
            assert batch.status()["objectives"][0]["inference"]["attempts"] == 1
            assert seen == ["near", "join"]


@pytest.mark.parametrize("after_commit", [False, True])
async def test_transient_host_receipt_loss_never_reruns_a_calculation(settings, monkeypatch, after_commit):
    from polyinference.scheduler.batch.operator import BATCH

    seen = []

    async def run(task, documents, answers):
        seen.append(task)
        return "retained"

    options = {"programs": {"copy": HostProgram("1", run)}}
    rows = [host("one")]
    for opening in range(2):
        async with open_managed_batch(settings, rows, **options) as batch:
            if not opening:
                interrupt_write(batch, monkeypatch, lambda _, saved: BATCH + "/host-result/one" in saved, after_commit)
            result, = await asyncio.wait_for(batch.wait(), 6)
            assert result["status"] == "completed" and result["answer"] == "retained"
            assert batch.records.get("process/batch-one.host-run")[1]["state"] == "completed"
            assert seen == ["one"]


async def test_host_can_finish_an_accepted_calculation_even_if_both_acks_are_lost(settings, monkeypatch):
    from polyinference.scheduler.batch.operator import BATCH

    seen = []

    async def run(task, documents, answers):
        seen.append(task)
        return "retained"

    options = {"programs": {"copy": HostProgram("1", run)}}
    rows = [host("one")]
    async with open_managed_batch(settings, rows, **options) as batch:
        put_once = batch.records.put_once

        def lost(name, body):
            put_once(name, body)
            if name == BATCH + "/host-result/one":
                raise OSError("lost host receipt")

        monkeypatch.setattr(batch.records, "put_once", lost)
        with pytest.raises(OSError, match="lost host receipt"):
            await asyncio.wait_for(batch.wait(), 6)
        assert batch.closed and batch.dispatcher.unavailable
        await asyncio.wait_for(asyncio.gather(*batch.tasks.values()), 5)
        assert batch.records.get("process/batch-one.host-run")[1]["state"] == "paused"
    for _ in range(2):
        async with open_managed_batch(settings, rows, **options) as batch:
            result, = await asyncio.wait_for(batch.wait(), 6)
            assert result["status"] == "completed" and result["answer"] == "retained"
            process = batch.records.get("process/batch-one.host-run")[1]
            assert process["state"] == "completed" and process["output_refs"] == [result["artifact"]]
            assert seen == ["one"]


async def test_partial_claim_rolls_back_before_any_driver_launches(settings, monkeypatch):
    observed = []

    async def run(task, documents, dependencies):
        observed.append(task)
        return task

    rows = [host("a"), host("b"), host("c")]
    programs = {"copy": HostProgram("1", run)}
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        publish = batch.records.compare_and_publish

        def stop_on_second_claim(expected, updates, immutable=None):
            publish(expected, updates, immutable)
            if any(row.get("id") == "b" and row.get("status") == "claimed" for row in updates.values()):
                raise OSError("interrupted second claim")

        monkeypatch.setattr(batch.records, "compare_and_publish", stop_on_second_claim)
        with pytest.raises(OSError, match="interrupted second claim"):
            await asyncio.wait_for(batch.wait(), 4)
        assert not observed and not batch.tasks and not batch.records.db.in_transaction
        for row in [*batch.rows.values(), *batch.status()["objectives"]]:
            assert row["status"] == "queued" and not row.get("claimed_at")
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        results = await asyncio.wait_for(batch.wait(), 6)
    assert sorted(observed) == ["a", "b", "c"]
    assert [r["answer"] for r in results] == ["a", "b", "c"]


async def test_progress_failure_drains_one_grant_and_preserves_the_rest(settings, monkeypatch):
    entered = asyncio.Event()
    release = asyncio.Event()
    observed = []

    async def run(task, documents, dependencies):
        observed.append(task)
        entered.set()
        await release.wait()
        return task

    config = settings.model_copy(update={"max_workers": 1})
    rows = [host("a"), host("b")]
    programs = {"copy": HostProgram("1", run)}
    async with open_managed_batch(config, rows, programs=programs) as batch:
        try:
            await asyncio.wait_for(entered.wait(), 5)
            publish = batch.records.compare_and_publish

            def interrupt(expected, updates, immutable=None):
                publish(expected, updates, immutable)
                if any(row.get("id") == "b" and row.get("process") for row in updates.values()):
                    raise OSError("interrupted progress")

            monkeypatch.setattr(batch.records, "compare_and_publish", interrupt)
            batch.dispatcher.jobs["b"].reason = "Pending reply"
            batch.wake.set()
            with pytest.raises(OSError, match="interrupted progress"):
                await asyncio.wait_for(batch.wait(), 5)
            assert batch.closed and batch.dispatcher.unavailable
        finally:
            release.set()
        await asyncio.wait_for(asyncio.gather(*batch.tasks.values()), 5)
        assert observed == ["a"]
        assert batch.result("a")["status"] == "completed"
        assert batch.result("b")["status"] == "queued"
        assert batch.result("b")["blocker"] == "scheduler unavailable"
    async with open_managed_batch(config, rows, programs=programs) as batch:
        results = await asyncio.wait_for(batch.wait(), 5)
    assert observed == ["a", "b"]
    assert [r["answer"] for r in results] == ["a", "b"]


@pytest.mark.parametrize("after_commit", [False, True])
async def test_batch_output_publish_failure_replays_the_receipt_once(settings, monkeypatch, after_commit):
    from polyinference.scheduler.batch.operator import RESULT

    seen = []

    async def generate(client, *_args, **_kwargs):
        seen.append(client.endpoint.model)
        return reply("retained")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple("a", binding="local", documents={}, budget={"max_calls": 1})]
    async with open_managed_batch(settings, rows) as batch:
        publish = batch.records.compare_and_publish

        def interrupt(expected, updates, immutable=None):
            finish = RESULT + "a" in (immutable or {})
            if finish:
                if after_commit:
                    publish(expected, updates, immutable)
                raise OSError("terminal write interrupted")
            publish(expected, updates, immutable)

        monkeypatch.setattr(batch.records, "compare_and_publish", interrupt)
        with pytest.raises(OSError, match="terminal write interrupted"):
            await asyncio.wait_for(batch.wait(), 6)
        assert batch.closed and batch.dispatcher.unavailable
        assert batch.result("a")["status"] not in {"expired", "failed"}
        assert seen == ["near"]
    for _ in range(2):
        async with open_managed_batch(settings, rows) as batch:
            result, = await asyncio.wait_for(batch.wait(), 5)
        assert result["status"] == "completed" and result["answer"] == "retained"
        assert seen == ["near"]


async def test_wait_reports_cleanup_failure_without_erasing_a_published_result(settings, monkeypatch):
    closing, release = asyncio.Event(), asyncio.Event()
    seen = []

    async def run(task, documents, dependencies):
        seen.append(task)
        return task

    async def close(key):
        closing.set()
        await release.wait()
        raise OSError("cleanup interrupted")

    rows = [host("a")]
    programs = {"copy": HostProgram("1", run)}
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        monkeypatch.setattr(batch.runtime, "close_mcp_invocation", close)
        try:
            await asyncio.wait_for(closing.wait(), 5)
            assert batch.result("a")["answer"] == "a"
            # The answer is available independently of driver cleanup.
            await asyncio.sleep(.2)
            assert not batch.done.done()
        finally:
            release.set()
        with pytest.raises(OSError, match="cleanup interrupted"):
            await asyncio.wait_for(batch.wait(), 5)
        assert batch.closed and batch.dispatcher.unavailable
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        result, = await batch.wait()
    assert seen == ["a"] and result["answer"] == "a"


async def test_deferred_poll_rollback_starts_no_work_before_reopen(settings, monkeypatch):
    seen = []

    async def run(task, documents, dependencies):
        seen.append(task)
        return task

    rows = [host(f"order-{i}") for i in range(9)]
    programs = {"copy": HostProgram("1", run)}
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        publish = batch.records.compare_and_publish

        def interrupt(expected, updates, immutable=None):
            publish(expected, updates, immutable)
            if any(row.get("blocker") == "preparation" and row["id"] == "order-7" for row in updates.values()):
                raise OSError("preparation interrupted")

        monkeypatch.setattr(batch.records, "compare_and_publish", interrupt)
        with pytest.raises(OSError, match="preparation interrupted"):
            await batch.wait()
        assert not seen and not batch.tasks
        assert all("blocker" not in r and "admission_wait" not in r for r in batch.rows.values())
        assert all("blocker" not in r for r in batch.status()["objectives"])
    async with open_managed_batch(settings, rows, programs=programs) as batch:
        results = await asyncio.wait_for(batch.wait(), 10)
    assert len(set(seen)) == len(seen) == len(rows)
    assert all(r["status"] == "completed" for r in results)


async def test_large_batch_offers_an_independent_route_before_waiting_for_intervention(settings, monkeypatch):
    from polyinference.scheduler.routing import RoutingConfig

    claims = []

    async def generate(client, *_args, **_kwargs):
        claims.append((client.endpoint.model, sum("claimed_at" in r for r in batch.rows.values())))
        return reply("available")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 1, "accounts": {"queue": {"available": False}},
        "routes": {"local": {"account": "queue"}},
    })
    rows = [simple(f"held-{i}", binding="local") for i in range(14)] + [simple("free", binding="cloud")]
    async with open_managed_batch(config, rows) as batch:
        results = await asyncio.wait_for(batch.wait(until_blocked=True), 12)
    assert results[-1]["answer"] == "available"
    assert all(r["blocker"] == "unknown account availability" for r in results[:-1])
    assert len(claims) == 1 and claims[0][0] == "far" and claims[0][1] < len(rows)


@pytest.mark.parametrize("priority", ["top", "mid"])
@pytest.mark.parametrize("obstacle", ["step-release", "unavailable-model"])
async def test_earlier_top_remains_visible_among_unready_steps(settings, monkeypatch, obstacle, priority):
    from polyinference.scheduler.dispatch import Dispatcher
    from polyinference.scheduler.routing import RoutingConfig

    at = now()
    order = []
    first_pair = asyncio.Event()
    top = {"priority": "top"}
    later = {"priority": priority}

    async def run(task, documents, dependencies):
        order.append(task)
        if len(order) == 2:
            first_pair.set()
        return task

    async def generate(client, *args, **kwargs):
        await run("newer", {}, {})
        return reply("available")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = settings.model_copy(update={"max_workers": 1})
    programs = {"copy": HostProgram("1", run)}
    if obstacle == "step-release":
        windows = {"run": {"not_before": (at + timedelta(seconds=30)).isoformat()}}
        rows = [host(f"soon-{i}", preferences=top, step_preferences=windows) for i in range(4)]
        rows.extend([host("older", preferences=top), simple("newer", preferences=later, binding="local")])
    else:
        config = RoutingConfig.model_validate({
            **config.model_dump(), "accounts": {"queue": {"available": False}},
            "routes": {"local": {"account": "queue"}},
        })
        programs["seed"] = Workflow("1", (WorkStep("prepare", compute=run),
            WorkStep("model", ("prepare",), prompt="Summarize.", role="local")), "model")
        rows = [simple(f"held-{i}", binding="local", preferences=top) for i in range(4)]
        rows.extend([host("older", program="seed", preferences=top), host("newer", preferences=later)])
    async with open_managed_batch(config, rows, programs=programs,
                                  controller_factory=lambda rt: Dispatcher(rt, clock=lambda: at)) as batch:
        await asyncio.wait_for(first_pair.wait(), 5)
        at += timedelta(seconds=31)
        batch.dispatcher.wake()
        results = await asyncio.wait_for(batch.wait(until_blocked=True), 8)
    assert order[:2] == ["older", "newer"]
    assert results[-1]["status"] == "completed"
    if obstacle == "step-release":
        assert all(r["status"] == "completed" for r in results)
        assert [batch.rows[r["id"]]["eligible_seconds"] for r in results[:-2]] == [1] * 4
    else:
        assert all(r["blocker"] == "unknown account availability" for r in results[:-1])


@pytest.mark.parametrize("workers", [2, 3])
async def test_earlier_top_can_fill_every_worker_from_one_path(settings, monkeypatch, workers):
    from polyinference.scheduler.dispatch import Dispatcher
    from polyinference.scheduler.routing import RoutingConfig

    order = []

    class Watch(Dispatcher):
        async def _start(self, key, pid, perform):
            order.append(key)
            return await super()._start(key, pid, perform)

    async def run(task, documents, dependencies):
        return task

    async def generate(client, *args, **kwargs):
        return reply("available")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": workers, "accounts": {"offline": {"available": False}},
        "routes": {"local": {"account": "offline"}},
    })
    top = {"priority": "top"}
    rows = [simple(f"held-{i}", preferences=top, binding="local") for i in range(workers * 2)]
    names = [f"earlier-{i}" for i in range(workers)]
    rows.extend(host(name, preferences=top) for name in names)
    rows.append(simple("later", preferences=top, binding="cloud"))
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)},
                                  controller_factory=Watch) as batch:
        results = await asyncio.wait_for(batch.wait(until_blocked=True), 10)
    assert order == names + ["later"]
    assert len([row for row in results if row["status"] == "completed"]) == workers + 1


async def test_deferred_step_window_excludes_pause_and_future_time(settings):
    from polyinference.scheduler.dispatch import Dispatcher

    at = now()
    occupied, release = asyncio.Event(), asyncio.Event()

    async def run(task, documents, dependencies):
        occupied.set()
        await release.wait()
        return task

    config = settings.model_copy(update={"max_workers": 1})
    rows = [host(f"work-{i}") for i in range(6)]
    windows = {"run": {"not_before": (at + timedelta(seconds=30)).isoformat()}}
    rows.append(host("future", step_preferences=windows, preferences={"priority": "top"}))
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)},
                                  controller_factory=lambda rt: Dispatcher(rt, clock=lambda: at)) as batch:
        try:
            await asyncio.wait_for(occupied.wait(), 5)
            assert "future" not in batch.tasks
            for action, elapsed in [("pause", 3), ("resume", 10), ("pause", 16), ("resume", 16)]:
                at += timedelta(seconds=elapsed)
                batch.control("future", action)
                assert batch.rows["future"]["admission_wait"]["credit"] == 0
            at += timedelta(seconds=5)
            async with asyncio.timeout(3):
                while not any(t.job.id == "future" for t in batch.dispatcher.waiting.values()):
                    await asyncio.sleep(.01)
        finally:
            release.set()
        await asyncio.wait_for(batch.wait(), 6)
        assert batch.rows["future"]["eligible_seconds"] == 5


async def test_step_target_ranks_unprepared_work(settings):
    order = []

    async def run(task, documents, dependencies):
        order.append(task)
        return task

    config = settings.model_copy(update={"max_workers": 1})
    rows = [host(f"routine-{i}") for i in range(5)]
    rows.append(host("due", step_preferences={"run": {"target_at": (now() + timedelta(seconds=5)).isoformat()}}))
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)}) as batch:
        await asyncio.wait_for(batch.wait(), 6)
    assert order[0] == "due"


@pytest.mark.parametrize("peer", ["mid", "top"])
@pytest.mark.parametrize("delayed_step", [False, True])
async def test_due_top_after_resource_wake_before_batch_poll(settings, monkeypatch, peer, delayed_step):
    from datetime import datetime

    from polyinference.scheduler.batch import host as batch_host
    from polyinference.scheduler.dispatch import Dispatcher
    from polyinference.scheduler.routing import Observation, RoutingConfig

    blocked = asyncio.Event()
    order = []

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.now(tz) + timedelta(seconds=61)

    class Watch(Dispatcher):
        def _select(self):
            super()._select()
            if any(t.decision and t.decision.state == "wait" for t in self.waiting.values()):
                blocked.set()

        async def _start(self, key, pid, perform):
            order.append(key)
            return await super()._start(key, pid, perform)

    async def run(client, *_args, **_kwargs):
        return reply("near")

    monkeypatch.setattr(HTTPInference, "generate", run)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 1, "accounts": {"desk": {"available": False}},
        "routes": {"local": {"account": "desk"}},
    })
    start = (now() + timedelta(minutes=1)).isoformat()
    if delayed_step:
        # Fill the preparation wave so the first step has no ticket timer.
        monkeypatch.setattr(batch_host, "POLL_INTERVAL", 5)
        rows = [simple("first", binding="local", preferences={"priority": "top"},
                       step_preferences={"decide-0": {"not_before": start}})]
        rows.extend(simple(f"later-{i}", binding="local", preferences={"priority": peer}) for i in range(4))
    else:
        rows = [simple("first", binding="local", preferences={"priority": "top", "release_at": start}),
                simple("second", binding="local", preferences={"priority": peer})]
    async with open_managed_batch(config, rows, controller_factory=Watch) as batch:
        await asyncio.wait_for(blocked.wait(), 5)
        assert "first" not in batch.tasks
        gate = batch.dispatcher
        monkeypatch.setattr("polyinference.primitives.datetime", Clock)
        gate.router.observe("desk", Observation(observed_at=now(), known_until=now() + timedelta(hours=1),
                                               used=(), evidence_ref="open"), expected_revision=0)
        # Simulate the independent resource timer running before the next host poll.
        gate._select()
        results = await asyncio.wait_for(batch.wait(), 10)
    assert order == [row["id"] for row in rows]
    assert all(row["status"] == "completed" for row in results)


async def test_top_promotions_and_account_recovery_share_one_callback(settings, monkeypatch):
    from polyinference.scheduler.batch import host as batch_host
    from polyinference.scheduler.dispatch import Dispatcher
    from polyinference.scheduler.routing import Observation, RoutingConfig

    blocked = asyncio.Event()
    order = []

    class Watch(Dispatcher):
        def _select(self):
            super()._select()
            if len(self.waiting) >= 4 and all(t.decision and t.decision.state == "wait"
                                              for t in self.waiting.values()):
                blocked.set()

        async def _start(self, key, pid, perform):
            order.append(key)
            return await super()._start(key, pid, perform)

    async def generate(client, *args, **kwargs):
        return reply("online")

    # Hold the next ordinary poll. The control itself must signal the batch.
    monkeypatch.setattr(batch_host, "POLL_INTERVAL", 5)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "max_workers": 1, "accounts": {"queue": {"available": False}},
        "routes": {"local": {"account": "queue"}},
    })
    rows = [simple(f"m{i}", documents={}, binding="local") for i in range(6)]
    async with open_managed_batch(config, rows, controller_factory=Watch) as batch:
        await asyncio.wait_for(blocked.wait(), 5)
        assert "m5" not in batch.tasks
        batch.control("m5", "set_priority", priority="top")
        batch.control("m0", "set_priority", priority="top")
        at = now()
        batch.dispatcher.router.observe("queue", Observation(
            observed_at=at, known_until=at + timedelta(hours=1), evidence_ref="online",
            available=True, used=()), expected_revision=0)
        batch.dispatcher.wake()
        results = await asyncio.wait_for(batch.wait(), 10)
    assert order[:2] == ["m5", "m0"]
    assert all(row["status"] == "completed" for row in results)


@pytest.mark.parametrize("immediate", [False, True])
async def test_top_promotions_across_preparation_keep_fcfs(settings, immediate):
    occupied, release = asyncio.Event(), asyncio.Event()
    order = []

    async def run(task, documents, dependencies):
        order.append(task)
        if task == "h0":
            occupied.set()
            await release.wait()
        return task

    config = settings.model_copy(update={"max_workers": 1})
    rows = [host(f"h{i}") for i in range(5)]
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)}) as batch:
        try:
            await asyncio.wait_for(occupied.wait(), 5)
            assert "h4" not in batch.tasks and "h1" in batch.tasks
            batch.control("h4", "set_priority", priority="top")
            batch.control("h1", "set_priority", priority="top")
            if not immediate:
                await asyncio.sleep(.25)
        finally:
            release.set()
        await asyncio.wait_for(batch.wait(), 6)
    assert order == ["h0", "h4", "h1", "h2", "h3"]


@pytest.mark.parametrize("priority", ["mid", "high"])
async def test_wave_pressure_rotates_a_live_agent_before_parallel_siblings(settings, priority):
    occupied, release = asyncio.Event(), asyncio.Event()
    order = []

    async def run(task, documents, dependencies):
        order.append(task)
        if len(order) == 1:
            occupied.set()
            await release.wait()
        return task

    children = tuple(WorkStep(f"child{i}", compute=run) for i in range(4))
    join = WorkStep("join", tuple(step.name for step in children), compute=run)
    programs = {"bulk": Workflow("1", (*children, join), "join"), "copy": HostProgram("1", run)}
    rows = [host(f"a{i}", program="bulk", agent_id="bulk") for i in range(4)]
    config = settings.model_copy(update={"max_workers": 1})
    async with open_managed_batch(config, rows, programs=programs, allow_add=1) as batch:
        try:
            await asyncio.wait_for(occupied.wait(), 5)
            batch.submit(host("other", agent_id="other", preferences={"priority": priority}))
            await asyncio.sleep(.25)
        finally:
            release.set()
        results = await asyncio.wait_for(batch.wait(), 10)
    assert order[1] == "other" and len(order) == 21
    assert all(r["status"] == "completed" for r in results)


async def test_soft_target_and_expired_unsent_dependencies(settings, monkeypatch):
    calls = []
    cutoff = (now() - timedelta(seconds=1)).isoformat()

    async def generate(client, messages, *args, **kwargs):
        calls.append(client.endpoint.model)
        return reply("near")

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [simple(f"never-{i}", depends_on=["parent"], preferences={"stop_sending_at": cutoff})
            for i in range(64)] + [simple("parent", binding="local", preferences={"target_at": cutoff})]
    async with open_managed_batch(settings, rows) as batch:
        assert [row["status"] for row in await batch.wait()] == ["expired"] * 64 + ["completed"]
        assert batch.status()["objectives"][-1]["target_missed"]
        assert batch.status()["objectives"][0]["sent"] is False
    assert calls == ["near"]


async def test_fixed_cli_releases_writer_for_account_observation_after_independent_work(settings, monkeypatch, capsys):
    from types import SimpleNamespace

    from polyinference.scheduler.batch.cli import _run
    from polyinference.scheduler.routing import Observation, RoutingConfig

    calls = []

    async def generate(client, *_args, **_kwargs):
        calls.append((client.endpoint.model, now()))
        return reply(client.endpoint.model)

    monkeypatch.setattr(HTTPInference, "generate", generate)
    ready = now() + timedelta(seconds=1)
    config = RoutingConfig.model_validate({
        **settings.model_dump(),
        "accounts": {"study": {"available": False}, "remote": {"cooldown_until": ready}},
        "routes": {"local": {"account": "study"}, "cloud": {"account": "remote"}},
    })
    rows = [simple("held", binding="local"), simple("later", depends_on=["held"], binding="local"),
            simple("free", binding="cloud")]
    args = SimpleNamespace(sim_haiku=False, allow_add=0, preview=False, add_to=None)
    with pytest.raises(SystemExit) as stopped:
        await asyncio.wait_for(_run(config, rows, args), 6)
    assert stopped.value.code == 1
    held, dependent, free = json.loads(capsys.readouterr().out)
    assert held["status"] == "queued" and held["blocker"] == "unknown account availability"
    assert held["sent"] is False and dependent["sent"] is False
    assert dependent["blocker"] == "dependency" and free["answer"] == "far"
    assert [model for model, _ in calls] == ["far"] and calls[0][1] >= ready
    async with open_managed_batch(config, rows) as batch:
        batch.dispatcher.router.observe("study", Observation(
            observed_at=now(), known_until=now() + timedelta(hours=1), evidence_ref="account-confirmed",
            available=True, used=(),
        ), expected_revision=0)
        assert batch.rows["held"]["cutoff"] == held["cutoff"]
        results = await asyncio.wait_for(batch.wait(), 6)
        assert [item["answer"] for item in results] == ["near", "near", "far"]
    assert [model for model, _ in calls] == ["far", "near", "near"]


@pytest.mark.parametrize("kind", ["calculation", "model"])
async def test_blocked_tool_wave_leaves_preparation_for_independent_work(settings, monkeypatch, mcp_extra, kind):
    from test_builtin_web_search import search_peer

    peer = search_peer()
    peer.install(monkeypatch)
    release, ran = asyncio.Event(), asyncio.Event()
    attempts = []

    async def hold(message):
        await asyncio.wait_for(release.wait(), 20)

    async def run(task, documents, dependencies):
        ran.set()
        return "calculation"

    async def generate(client, messages, *args, **kwargs):
        attempts.append(client.endpoint.model)
        if client.endpoint.model == "far":
            ran.set()
            return reply("model")
        if not release.is_set():
            return {"text": '{"lookup":"fixture"}', "model": "near", "usage": {"total_tokens": 2}}
        return reply("finished")

    peer.on_call = hold
    monkeypatch.setattr(HTTPInference, "generate", generate)
    config = settings.model_copy(update={"max_workers": 1, "builtin_web_search": True, "web_search_provider": "exa"})
    rows = [simple("search-" + str(i), binding="local", task_classification="public",
                   preferences={"priority": "high"}) for i in range(4)]
    async with open_managed_batch(config, rows, programs={"copy": HostProgram("1", run)}, allow_add=1) as batch:
        gate = batch.dispatcher
        try:
            async with asyncio.timeout(10):
                while (len(gate.parking.waiting) != 1 or len(gate.waiting) != 3
                       or not all(t.pool for t in gate.waiting.values())):
                    await asyncio.sleep(.01)
            assert gate.parking.occupied() == 0
            item = (host("free") if kind == "calculation" else simple("free", binding="cloud", documents={}))
            batch.submit(dict(item, preferences={"priority": "low"}))
            await asyncio.wait_for(ran.wait(), 3)
            assert peer.methods().count("tools/call") == 1
            assert len(gate.parking.waiting) == 1 and len(gate.waiting) == 3
        finally:
            release.set()
        results = await asyncio.wait_for(batch.wait(), 12)
        assert not gate.parking.waiting and not gate.parking.returning
    assert [row["answer"] for row in results] == ["finished"] * 4 + [kind]
    assert attempts.count("near") == 8 and attempts.count("far") == int(kind == "model")
    assert peer.methods().count("tools/call") == 4


@pytest.mark.parametrize("lost", [False, True])
async def test_scheduled_lookups_yield_to_independent_inference(settings, monkeypatch, mcp_extra, lost):
    import httpx
    from test_mcp_transport import Peer

    from polyinference.mcp_contracts import MCPConfig

    schema = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    profile = MCPConfig.model_validate({
        "fixture_loopback": True,
        "servers": {"local": {"transport": "http", "url": "http://127.0.0.1:31401/mcp",
                             "pool": "shared", "principal": "test"}},
        "tools": {"find": {"server": "local", "remote": "search", "version": 1,
                           "effect_class": "read", "max_classification": "public", "input_schema": schema}},
    })
    settings = settings.model_copy(update={"mcp": profile})
    peer = Peer(schema=schema, remote="search")
    peer.install(monkeypatch)
    called, release, calls = asyncio.Event(), asyncio.Event(), []

    async def on_call(msg):
        calls.append(now())
        called.set()
        await asyncio.wait_for(release.wait(), 10)
        if lost:
            raise httpx.ReadError("The scripted search lost its reply")

    async def generate(client, messages, *args, **kwargs):
        if client.endpoint.model == "far" or "Echo:" in str(messages):
            return reply(client.endpoint.model)
        return {"text": '{"lookup":"query"}', "model": "near", "usage": {"total_tokens": 2}}

    peer.on_call = on_call
    monkeypatch.setattr(HTTPInference, "generate", generate)
    opening = now() + timedelta(milliseconds=750)
    rows = [simple(key, binding="local", search_tool="find", task_classification="public",
                   tool_egress={"find": {"server": "local", "principal": "test", "max_classification": "public"}},
                   step_preferences={"lookup-0": {"not_before": opening.isoformat()}})
            for key in ("one", "two")]
    async with open_managed_batch(settings, rows, allow_add=1) as batch:
        await asyncio.wait_for(called.wait(), 10)
        batch.submit(simple("urgent", binding="cloud", preferences={"priority": "top"}))
        for _ in range(200):
            if batch.result("urgent").get("answer") == "far":
                break
            await asyncio.sleep(0.025)
        assert batch.result("urgent")["answer"] == "far"
        assert len(calls) == 1 and calls[0] >= opening
        release.set()
        results = await asyncio.wait_for(batch.wait(until_blocked=lost), 8)
        if lost:
            assert sorted(row["status"] for row in results) == ["completed", "failed", "queued"]
            waiting, = [row for row in results if row["status"] == "queued"]
            assert waiting["blocker"] == "reconciliation" and waiting["sent"] is True
            assert len(batch.status()["holds"]) == len(calls) == 1
        else:
            assert [row["answer"] for row in results] == ["near", "near", "far"]
            assert len(calls) == 2


@pytest.mark.parametrize("cancel", [False, True])
async def test_crash_after_handoff_retains_hold_and_requires_verified_recovery(settings, monkeypatch, cancel):
    """Hard exit a scripted provider after the OS records handoff, before the result."""
    from polyinference.scheduler.batch.cli import reconcile

    script = """
import asyncio, os, sys
from polyinference.config import RuntimeConfig
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler.batch import open_managed_batch
async def crash(*args, **kwargs):
    os._exit(77)
async def drive():
    HTTPInference.generate = crash
    async with open_managed_batch(RuntimeConfig.model_validate_json(sys.argv[1]),
                                  [{"id":"held","design":"simple","task":"private held","binding":"local"}]) as batch:
        await batch.wait()
asyncio.run(drive())
"""
    child = subprocess.run([sys.executable, "-c", script, settings.model_dump_json()], timeout=30, check=False)
    assert child.returncode == 77

    async def no_duplicate(*args, **kwargs):
        pytest.fail("Recovery must not create a new send")

    monkeypatch.setattr(HTTPInference, "generate", no_duplicate)
    rows = [simple("held", binding="local")]
    if cancel:
        await command(settings.state_path, {"action": "cancel", "id": "held"})
    async with open_managed_batch(settings, rows) as batch:
        item, = await batch.wait()
        if cancel:
            assert item["status"] == "cancelled"
            row, = batch.status()["objectives"]
            assert row["sent"] is None and row["inference"]["in_flight"] == 1
        else:
            assert item["blocker"] == "reconciliation"
        hold, = batch.status()["holds"]
        operation = hold["operation"]
        assert batch.runtime.uncertain() == [operation]
        assert len(batch.records.scan("scheduler/routing/attempt/")) == 1
        with pytest.raises(RuntimeError, match="coordinator"):
            await reconcile(settings, operation, "still owned")
    with pytest.raises(ValueError, match="bounded evidence"):
        await reconcile(settings, operation, "")
    result = await reconcile(settings, operation, "The local scripted worker exited with code 77")
    assert result["state"] == "confirmed_stopped"
    async with open_managed_batch(settings, rows) as batch:
        assert (await batch.wait())[0]["status"] == ("cancelled" if cancel else "failed")
        assert not batch.status()["holds"]
        assert len(batch.records.scan("scheduler/routing/attempt/")) == 1
