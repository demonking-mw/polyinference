"""A different policy can order work without getting a process or transport capability."""

import asyncio
import sqlite3
from datetime import timedelta
from time import monotonic

import pytest

from polyinference.config import Endpoint, RuntimeConfig
from polyinference.contracts import Feature
from polyinference.ports import RecordConflict
from polyinference.primitives import now
from polyinference.runtime.kernel import KernelRuntime
from polyinference.runtime.processes import Processes
from polyinference.runtime.storage import Records
from polyinference.scheduler.batch import HostProgram, ManualPolicy, open_managed_batch
from polyinference.scheduler.dispatch import Dispatcher, Ticket, open_managed
from polyinference.scheduler.port import FEATURE, HEAD


@pytest.fixture
def settings(tmp_path):
    return RuntimeConfig(repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=Endpoint(model="never", inference_location="local"),
        cloud=Endpoint(model="unused", inference_location="cloud"),
        role_bindings={"general": "local"}, prepare_repository=False, builtin_web_search=False, max_workers=1)


def assignment(key):
    return {"id": key, "design": "host", "task": "private-" + key, "program": "work"}


def authority(s):
    return {"expected_revision": s["revision"], "state_revision": s["state_revision"],
            "owner_generation": s["generation"], "lease_id": s["lease_id"], "state": s["state"]}


async def changes(port, predicate):
    end = monotonic() + 5
    while monotonic() < end:
        snap = port.snapshot()
        if predicate(snap["processes"]):
            return snap
        await port.watch(snap["revision"], end)
    raise AssertionError("Missing policy observation")


async def test_alternate_policy_has_no_direct_start_and_can_wait_or_preempt(settings):
    release, started = asyncio.Event(), asyncio.Event()
    ran = []

    async def compute(task, documents, parents):
        ran.append(task)
        if not started.is_set():
            started.set()
            await release.wait()
        return task.upper()

    options = {"programs": {"work": HostProgram("1", compute)}, "policy": ManualPolicy("demo")}
    async with open_managed_batch(settings, [assignment("a"), assignment("b")], **options) as batch:
        try:
            port = batch.runtime.process_control
            batch.runtime.negotiate([Feature(feature_id=FEATURE, version="1")])
            with pytest.raises(ValueError, match="Unsupported"):
                batch.runtime.negotiate([Feature(feature_id=FEATURE, version="2")])
            first = await changes(port, lambda rows: len(rows) == 2)
            a, b = [p["pid"] for p in first["processes"]]
            assert "private-" not in str(first) and not ran
            with pytest.raises(ValueError, match="activation"):
                batch.runtime.processes.start(a, lambda: compute("bypass", {}, {}))
            old = authority(first)
            assert port.renew(first["generation"], first["lease_id"]) >= first["expires_monotonic"]
            assert port.snapshot()["revision"] == first["revision"]
            with pytest.raises(PermissionError):
                port.decide(a, "run", "fake", **{**old, "lease_id": "fake"})
            with pytest.raises(ValueError, match="64 KiB"):
                port.checkpoint_state(**{**old, "state": b"0" * 65537})
            wake = now() + timedelta(milliseconds=70)
            pause = port.decide(a, "wait", "later", not_before=wake, **old)
            assert pause["state"] == "deferred"
            with pytest.raises(RecordConflict):
                port.decide(b, "run", "stale", **old)
            latest = authority(port.snapshot())
            latest["state"] = b"one"
            first_run = port.decide(b, "run", "first", **latest)
            assert first_run["state"] == "admitted"
            assert port.decide(b, "run", "first", **latest) == first_run
            with pytest.raises(RecordConflict):
                port.decide(a, "run", "first", **latest)
            await asyncio.wait_for(started.wait(), 3)
            snap = await changes(port, lambda rows: any(p["pid"] == a and p["ready"] for p in rows))
            current = authority(snap)
            blocked = port.decide(a, "run", "blocked", **current)
            assert blocked["state"] == "blocked" and port.snapshot()["state_revision"] == 2
            receipt = port.decide(b, "preempt", "yield", contender=a, **authority(port.snapshot()))
            assert receipt["state"] == "pending" and ran == ["private-b"]
            assert any(p["preempt_requested"] for p in port.snapshot()["processes"])
            release.set()
            ready = await changes(port, lambda rows: len(rows) == 1)
            assert ready["state"] == b"one"
            port.decide(a, "run", "second", **authority(ready))
            results = await asyncio.wait_for(batch.wait(), 5)
            assert [r["answer"] for r in results] == ["PRIVATE-A", "PRIVATE-B"]
            assert ran == ["private-b", "private-a"]
        finally:
            release.set()


async def test_expired_lease_restart_and_policy_pin(settings, monkeypatch):
    ticks = 0

    async def compute(task, documents, parents):
        return "ok"

    monkeypatch.setattr("polyinference.scheduler.port.monotonic", lambda: ticks)
    options = {"programs": {"work": HostProgram("1", compute)}, "policy": ManualPolicy("mine", lease_seconds=2)}
    rows = [assignment("a")]
    async with open_managed_batch(settings, rows, **options) as batch:
        old = batch.dispatcher.control
        # The test clock is bounded independently of asyncio's real loop clock.
        for _ in range(100):
            if old.snapshot()["processes"]:
                break
            await asyncio.sleep(0.01)
        snap = old.snapshot()
        assert len(snap["processes"]) == 1
        assert await old.watch(snap["revision"], 0) == "timer"
        saved = old.checkpoint_state(**{**authority(snap), "state": b"trusted"})
        ticks = 3
        with pytest.raises(RuntimeError, match="lease ended"):
            old.renew(snap["generation"], snap["lease_id"])
    with pytest.raises(ValueError, match="pinned scheduling policy"):
        async with open_managed_batch(settings, rows, programs=options["programs"]):
            pytest.fail("Reopened with an incompatible policy")
    async with open_managed_batch(settings, rows, **options) as batch:
        port = batch.dispatcher.control
        assert await port.watch(saved, 4) == "gap"
        resumed = await changes(port, bool)
        assert resumed["state"] == b"trusted" and resumed["generation"] > snap["generation"]
        with pytest.raises(PermissionError):
            port.decide(resumed["processes"][0]["pid"], "run", "stale", **authority(snap))
        port.decide(resumed["processes"][0]["pid"], "run", "new", **authority(resumed))
        result, = await asyncio.wait_for(batch.wait(), 4)
        assert result["answer"] == "ok"


@pytest.mark.parametrize("loss", ["waiting", "admitted", "start", "guard", "publish", "acknowledgement"])
async def test_lost_manual_activation_reopens_unsent_with_original_deadline(settings, monkeypatch, loss):
    ticks = 0
    calls = []

    async def compute(task, documents, parents):
        calls.append(task)
        return "ok"

    monkeypatch.setattr("polyinference.scheduler.port.monotonic", lambda: ticks)
    options = {"programs": {"work": HostProgram("1", compute)}, "policy": ManualPolicy("mine", lease_seconds=2)}
    rows = [assignment("a")]
    async with open_managed_batch(settings, rows, **options) as batch:
        port = batch.runtime.process_control
        snap = await changes(port, bool)
        pid = snap["processes"][0]["pid"]
        cutoff = batch.result("a")["cutoff"]
        if loss in {"publish", "acknowledgement"}:
            publish = batch.records.compare_and_publish

            def fail_activation(expected, updates, immutable=None):
                if HEAD in updates:
                    if loss == "acknowledgement":
                        publish(expected, updates, immutable)
                    raise RuntimeError("activation interrupted")
                return publish(expected, updates, immutable)

            monkeypatch.setattr(batch.records, "compare_and_publish", fail_activation)
            with pytest.raises(RuntimeError, match="activation interrupted"):
                port.decide(pid, "run", "lost", **authority(snap))
        else:
            if loss != "waiting":
                assert port.decide(pid, "run", "lost", **authority(snap))["state"] == "admitted"
            if loss in {"start", "guard"}:
                start = batch.runtime.processes.start

                def expire_at_start(*args):
                    nonlocal ticks
                    ticks = 3
                    if loss == "guard":
                        readings = iter((0,))
                        monkeypatch.setattr("polyinference.scheduler.port.monotonic", lambda: next(readings, ticks))
                    return start(*args)

                monkeypatch.setattr(batch.runtime.processes, "start", expire_at_start)
            else:
                ticks = 3
        result, = await asyncio.wait_for(batch.wait(), 3)
        assert result["status"] == "queued" and result["blocker"] == "scheduler unavailable"
        assert not calls
    async with open_managed_batch(settings, rows, **options) as batch:
        port = batch.runtime.process_control
        restored = await changes(port, bool)
        assert batch.result("a")["cutoff"] == cutoff
        assert restored["state_revision"] == int(loss in {"admitted", "start", "guard", "acknowledgement"})
        port.decide(pid, "run", "fresh", **authority(restored))
        result, = await asyncio.wait_for(batch.wait(), 3)
        assert result["answer"] == "ok" and calls == ["private-a"]


async def test_lease_loss_drains_started_step_and_keeps_sibling_for_next_owner(settings, monkeypatch):
    ticks = 0
    started, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def compute(task, documents, parents):
        calls.append(task)
        started.set()
        await release.wait()
        return task

    monkeypatch.setattr("polyinference.scheduler.port.monotonic", lambda: ticks)
    options = {"programs": {"work": HostProgram("1", compute)}, "policy": ManualPolicy("mine", lease_seconds=2)}
    rows = [assignment("a"), assignment("b")]
    async with open_managed_batch(settings, rows, **options) as batch:
        try:
            port = batch.runtime.process_control
            snap = await changes(port, lambda items: len(items) == 2)
            a, b = [item["pid"] for item in snap["processes"]]
            port.decide(a, "run", "first", **authority(snap))
            await asyncio.wait_for(started.wait(), 3)
            ticks = 3
            for _ in range(100):
                if not batch.dispatcher.waiting:
                    break
                await asyncio.sleep(0.01)
            assert not batch.dispatcher.waiting and a in batch.dispatcher.active
            assert not batch.done.done() and calls == ["private-a"]
        finally:
            release.set()
        done, queued = await asyncio.wait_for(batch.wait(), 3)
        assert done["answer"] == "private-a" and queued["blocker"] == "scheduler unavailable"
    async with open_managed_batch(settings, rows, **options) as batch:
        port = batch.runtime.process_control
        snap = await changes(port, bool)
        port.decide(b, "run", "second", **authority(snap))
        results = await asyncio.wait_for(batch.wait(), 3)
        assert [item["answer"] for item in results] == calls == ["private-a", "private-b"]


async def test_manual_wait_and_its_replacement_survive_reopen(settings):
    calls = []

    async def compute(task, documents, parents):
        calls.append(task)
        return "ok"

    options = {"programs": {"work": HostProgram("1", compute)}, "policy": ManualPolicy("mine")}
    rows = [assignment("a")]
    until = now() + timedelta(minutes=10)
    async with open_managed_batch(settings, rows, **options) as batch:
        port = batch.runtime.process_control
        snap = await changes(port, bool)
        pid = snap["processes"][0]["pid"]
        port.decide(pid, "wait", "later", not_before=until, **{**authority(snap), "state": b"hold"})
    async with open_managed_batch(settings, rows, **options) as batch:
        port = batch.runtime.process_control
        snap = await changes(port, bool)
        item, = snap["processes"]
        assert snap["state"] == b"hold" and not item["ready"] and item["not_before"] == until.isoformat()
        assert port.decide(pid, "run", "early", **authority(snap))["state"] == "blocked"
        assert not calls and port.snapshot()["state_revision"] == 1
        port.decide(pid, "wait", "clear", **authority(port.snapshot()))
    async with open_managed_batch(settings, rows, **options) as batch:
        port = batch.runtime.process_control
        snap = await changes(port, bool)
        assert snap["state_revision"] == 2 and snap["processes"][0]["ready"]
        port.decide(pid, "run", "go", **authority(snap))
        await asyncio.wait_for(batch.wait(), 3)
        assert calls == ["private-a"]


async def test_offline_collector_and_preexisting_operator_handle_have_no_dispatch(settings):
    runtime = KernelRuntime(settings)
    operator = Records(settings.state_path / "records.sqlite")
    try:
        await open_managed(runtime)
        with pytest.raises(ValueError, match="Unsupported"):
            runtime.negotiate([Feature(feature_id=FEATURE, version="1")])
        with pytest.raises(ValueError, match="activation"):
            runtime.processes.start("missing", lambda: None)
        with pytest.raises(ValueError, match="managed host"):
            operator.put_once("stray", {"effect": "none"})
        assert not runtime.records.get("stray")
    finally:
        operator.db.close()
        await runtime.close()


def test_failed_outer_commit_cannot_absorb_later_scheduler_writes(tmp_path):
    path = tmp_path / "journal.sqlite"
    records = Records(path, coordinator=True)
    observer = Records(path, observer=True)
    try:
        def reject_commit(action, arg, *_):
            return (sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_TRANSACTION and arg == "COMMIT"
                    else sqlite3.SQLITE_OK)

        records.db.set_authorizer(reject_commit)
        with pytest.raises(sqlite3.DatabaseError):
            with records.transaction():
                records.put_once("scheduler/intent", {"value": "uncommitted"})
        records.db.set_authorizer(None)
        # Another in-flight process may settle on this same connection.
        # Its successful publication must be visible to the next owner.
        records.put_once("scheduler/settled", {"value": "confirmed"})
        assert observer.get("scheduler/settled") == (1, {"value": "confirmed"})
        assert not records.db.in_transaction
        assert not records.get("scheduler/intent") and not observer.get("scheduler/intent")
    finally:
        records.db.close()
        observer.db.close()


def test_nested_journal_bootstrap_never_partially_commits(tmp_path):
    path = tmp_path / "journal.sqlite"
    records = Records(path)
    observer = Records(path, observer=True)
    try:
        with records.transaction():
            records.put_once("pin", {"value": 1})
            assert not observer.get("pin")
            with pytest.raises(RecordConflict):
                records.compare_and_publish({}, {}, {"orphan": {}, "pin": {"value": 2}})
            assert not records.get("orphan")
            with records.transaction():
                records.put_once("intent", {"value": 1})
            assert not observer.get("intent")
        assert observer.get("intent") == observer.get("pin")
        before = observer.events()
        with pytest.raises(RuntimeError):
            with records.transaction():
                records.put_once("late", {})
                with records.transaction():
                    records.compare_and_publish({"count": 0}, {"count": {"value": 2}})
                raise RuntimeError("before first send")
        assert not observer.get("late") and not observer.get("count")
        assert observer.events() == before
    finally:
        records.db.close()
        observer.db.close()


async def test_monitor_adds_each_workflow_wait_until_its_own_grant(settings):
    runtime = KernelRuntime(settings)
    await open_managed(runtime)
    clock = now()
    try:
        gate = Dispatcher(runtime, clock=lambda: clock)
        job = gate.register("work", agent="group", sequence=1, cutoff=clock + timedelta(minutes=5))

        def step(pid, *, delay=0, granted=None):
            ready = clock + timedelta(seconds=delay)
            t = Ticket(job, pid, "step", asyncio.get_running_loop().create_future(), ready, since=ready)
            if granted is None:
                gate.waiting[pid] = t
            else:
                t.admitted = clock + timedelta(seconds=granted)
                t.started = True
                gate.active[pid] = t
            return t

        first = step("first", granted=2)
        step("second", delay=1, granted=4)
        step("third", delay=3)
        step("future", delay=60)
        clock += timedelta(seconds=9)
        snap = gate.snapshot("work")
        assert snap["status"] == "running"
        assert snap["wait_seconds"] == snap["eligible_seconds"] == 2 + 3 + 6
        runtime.records.put_once("process/first", {"state": "completed"})
        del gate.active["first"]
        gate._complete(first)
        assert gate.snapshot("work")["eligible_seconds"] == 11
        gate.update("work", paused=True)
        clock += timedelta(seconds=5)
        paused = gate.snapshot("work")
        assert paused["wait_seconds"] == 16 and paused["eligible_seconds"] == 11
        gate.waiting.clear()
        gate.active.clear()
        # A re-presented settled ticket already contributed to the total.
        runtime.records.put_once("scheduler/ready/first", {"at": first.ready_at.isoformat()})
        gate.update("work", paused=False)
        async with gate.admit("work", "first", "step"):
            snap = gate.snapshot("work")
            assert snap["wait_seconds"] == snap["eligible_seconds"] == 2
    finally:
        await runtime.close()


async def test_auto_burst_and_paused_wait_survive_a_new_dispatcher(settings):
    runtime = KernelRuntime(settings)
    await open_managed(runtime)
    clock = now()
    args = dict(agent="agent", sequence=1, cutoff=clock + timedelta(hours=1))

    def owner():
        gate = Dispatcher(runtime, clock=lambda: clock, router=runtime.inference_guard)
        job = gate.register("ticket", **args)
        return gate, job

    try:
        gate, job = owner()
        for i in range(3):
            pid = f"pid-{i}"
            t = Ticket(job, pid, "step", asyncio.get_running_loop().create_future(), clock)
            t.admitted = t.since = clock
            runtime.records.put_once("process/" + pid, {"state": "completed"})
            clock += timedelta(seconds=4)
            gate._complete(t)
            gate._complete(t)
            gate, job = owner()
            assert job.burst == (i + 1) * 4
        assert job.feedback == -1 and job.last_turn == 3
        ready = clock

        def restore(gate, job):
            t = Ticket(job, "wait", "step", asyncio.get_running_loop().create_future(), ready)
            gate.waiting[t.pid] = t
            gate._eligibility(t, restore=True)
            return t

        t = restore(gate, job)
        clock += timedelta(seconds=12)
        gate.update("ticket", paused=True)
        gate.waiting.clear()
        clock += timedelta(seconds=123)
        gate, job = owner()
        job.paused = True
        t = restore(gate, job)
        assert t.earned(clock) == 12
        gate.update("ticket", paused=False)
        clock += timedelta(seconds=9)
        assert t.earned(clock) == 21
        assert gate.snapshot("ticket")["wait_seconds"] == 144
        gate.waiting.clear()
    finally:
        await runtime.close()


async def test_empty_custom_policy_remains_authoritative_and_pinned(settings):
    calls = []

    async def compute(task, documents, parents):
        calls.append(task)
        return "ok"

    class Policy:
        name = "custom"
        version = "2"

        def __len__(self):
            return 0

        def order(self, ready):
            raise RuntimeError("No grants available")

    policy = Policy()
    programs = {"work": HostProgram("1", compute)}
    rows = [assignment("a")]
    async with open_managed_batch(settings, rows, programs=programs, policy=policy) as batch:
        result, = await asyncio.wait_for(batch.wait(), 3)
        assert result["status"] == "queued" and result["blocker"] == "scheduler unavailable"
        contract = batch.runtime.process_control.snapshot()["contract"]
        assert contract["name"] == policy.name and contract["policy_version"] == policy.version
        assert not calls
    with pytest.raises(ValueError, match="pinned scheduling policy"):
        async with open_managed_batch(settings, rows, programs=programs):
            pytest.fail("Default policy silently replaced the pinned policy")


@pytest.mark.parametrize("fault", ["exception", "permutation"])
async def test_failed_policy_settles_the_active_grant_and_reopens_unsent_work(settings, fault):
    entered, release = asyncio.Event(), asyncio.Event()
    ran = []

    async def compute(task, documents, parents):
        ran.append(task)
        entered.set()
        await release.wait()
        return task.upper()

    class Pinned:
        broken = False

        def order(self, ready):
            if not self.broken:
                return [p.process_id for p in ready]
            if fault == "exception":
                raise ValueError("untrusted secret")
            return []

    policy = Pinned()
    opts = {"policy": policy, "programs": {"work": HostProgram("1", compute)}, "allow_add": 1}
    async with open_managed_batch(settings, [assignment("a")], **opts) as batch:
        try:
            await asyncio.wait_for(entered.wait(), 5)
            policy.broken = True
            batch.submit(assignment("b"))
            for _ in range(200):
                if batch.dispatcher.unavailable:
                    break
                await asyncio.sleep(0.01)
            assert batch.dispatcher.control.snapshot()["unavailable"]
            assert "untrusted secret" not in str(batch.status())
        finally:
            release.set()
        a, b = await asyncio.wait_for(batch.wait(), 5)
        assert a["status"] == "completed" and b["status"] == "queued"
        assert b["blocker"] == "scheduler unavailable"
        assert ran == ["private-a"]
        cutoff = b["cutoff"]
    policy.broken = False
    async with open_managed_batch(settings, [assignment("a")], **opts) as batch:
        assert batch.result("b")["cutoff"] == cutoff
        a, b = await asyncio.wait_for(batch.wait(), 5)
        assert [a["answer"], b["answer"]] == ["PRIVATE-A", "PRIVATE-B"]
        assert ran == ["private-a", "private-b"]


@pytest.mark.parametrize("hold", [
    "local_admission", "driver", "management", "control", "parked", "pending", "cleanup", "generation",
    "mcp_control", "pool", "effect", "permit", "held", "waiting", "settled",
])
def test_orphan_release_requires_loss_of_local_ownership_and_settlement(tmp_path, hold):
    records = Records(tmp_path / "journal.sqlite", coordinator=True)
    processes = Processes(records, 1)
    key = "process-residency/p"
    values = {
        key: {"state": "resident", "generation": 1},
        "process/p": {"management": hold == "management", "state": "running", "owner_generation": 7},
        "process-status/p": {
            "state": "ready", "owner_generation": 8 if hold == "generation" else 7,
            "pending_operations": ["op"] if hold == "pending" else [],
            "permit_refs": [], "reservation_refs": [], "cleanup_state": "uncertain" if hold == "cleanup" else None,
        },
    }
    values.update({
        "control": {"process-control/p": {}}, "parked": {"process-parked/p": {}},
        "mcp_control": {"mcp/control/c": {"state": "dispatch_intent", "process_id": "p"}},
        "pool": {"mcp/pool/x": {"holds": {"mcp/call/op": "tool"}}, "mcp/call/op": {"process_id": "p"}},
        "effect": {"effect/op": {"state": "uncertain", "request": {"scope": {"process_id": "p"}}}},
        "permit": {"permit/op": {"process_id": "p"}},
        "held": {"reservation/op": {"process_id": "p", "state": "held"}},
        "waiting": {"reservation/op": {"process_id": "p", "state": "waiting"}},
    }.get(hold, {}))
    try:
        records.compare_and_publish(dict.fromkeys(values, 0), values)
        if hold == "driver":
            processes.drivers["p"] = object()
        if hold == "local_admission":
            processes.admit("p")
        before = records.events()
        released = hold == "settled"
        assert processes.release_orphan("p") is released
        assert records.get("process/p") == (1, values["process/p"])
        assert records.get("process-status/p") == (1, values["process-status/p"])
        assert not processes.release_orphan("p")
        if released:
            assert records.get(key)[1] == {"state": "released", "generation": 1}
            processes.admit("p")
            assert records.get(key)[1] == {"state": "resident", "generation": 2}
        else:
            assert records.get(key) == (1, values[key])
            assert records.events() == before
    finally:
        records.db.close()
