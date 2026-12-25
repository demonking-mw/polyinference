"""Policy invariants including sustained asynchronous load and synchronous bursts."""

import asyncio
from dataclasses import replace
from datetime import timedelta

import pytest
from test_batch import host
from test_batch import settings as settings

from polyinference.primitives import now
from polyinference.scheduler.batch import HostProgram, Workflow, WorkStep, open_managed_batch
from polyinference.scheduler.dispatch import Dispatcher
from polyinference.scheduler.policy import (
    Candidate,
    FeedbackPolicy,
    after_step,
    feedback_after,
    priority_level,
    shared_slack,
)


def test_auto_and_program_priorities():
    assert [priority_level(p) for p in ("auto", "low", "mid", "high", "top")] == [2, 1, 2, 3, 4]
    assert priority_level("auto", 1000) == 3
    assert priority_level("low", 1) == 1
    assert feedback_after(0, service=0.1, blocked=False) == 0
    assert feedback_after(0, service=1, blocked=True) == 1
    assert feedback_after(1, service=30, blocked=False) == 0
    assert feedback_after(-1, service=11, blocked=True) == -1
    with pytest.raises(ValueError):
        priority_level("root")


def test_fcfs_after_promotion_and_deadline_pressure():
    row = Candidate("ordinary", "a", 1, 3, 1, 0, None, 0, 0)
    ready = (row, replace(row, process_id="due", level=1, slack=-1),
             replace(row, process_id="promoted", level=4, top_order=7),
             replace(row, process_id="first", level=4, top_order=6, sequence=5),
             replace(row, process_id="old", wait=600, level=1))
    assert FeedbackPolicy().order(ready) == ["first", "promoted", "old", "due", "ordinary"]


def test_last_step_gets_a_slot_before_a_long_nonpreemptible_call():
    # A one-slot provider. Five minutes after release is the finish target.
    # At +255s an outstanding summary needs ~24s. The other agent has
    # already waited 2m50s and will occupy its next step for 142s.
    due = Candidate("close", "finance", 1, 3, 1, 22, 45 - 18, 3, 3)
    bulk = Candidate("update", "clinic", 2, 1, 2, 170, None, 2, 2)
    policy = FeedbackPolicy()
    queue = policy.order((bulk, due))
    assert queue == ["close", "update"]
    assert sum({"close": 24, "update": 142}[pid] for pid in queue[:queue.index("close") + 1]) <= 45
    assert policy.order((bulk, replace(due, slack=200))) == ["update", "close"]
    assert policy.order((replace(bulk, level=4), due)) == ["update", "close"]
    # Even a continuous sequence of fresh urgent turns cannot starve the
    # asynchronous thread once its ordinary age exceeds the bounded boost.
    for age in range(0, 360, 10):
        if policy.order((replace(bulk, wait=age), replace(due, wait=0, slack=-1)))[0] == "update":
            break
    assert age <= 270


def test_simultaneous_targets_share_the_constrained_slot_without_double_counting():
    jobs = [Candidate(str(n), str(n), n, 3, n, 4, 278, 0, 0) for n in range(3)]
    old = Candidate("bulk", "bulk", 4, 2, 4, 210, None, 0, 0)
    policy = FeedbackPolicy()
    assert policy.order(jobs + [old])[0] == "bulk"
    demand = {j.process_id: (296, 81, [("cpu", 2), ("pool", 1), ("shared", 1)]) for j in jobs}
    group = shared_slack(jobs + [old], demand)
    assert [c.slack for c in group] == [53, 53, 53, None]
    assert policy.order(group)[0] == "0"
    # Independent accounts and worker concurrency must not be treated as one seat.
    parallel = {j.process_id: (296, 81, [("cpu", 3), (j.agent, 1)]) for j in jobs}
    assert policy.order(shared_slack(jobs + [old], parallel))[0] == "bulk"
    assert policy.order(shared_slack(jobs + [replace(old, level=4)], demand))[0] == "bulk"
    # Another step of the deadline-bound objective can carry some credit
    # across a lookup. Very old asynchronous work still makes progress.
    urgent = replace(jobs[0], slack=1, prior_wait=400)
    assert policy.order([old, urgent])[0] == "0"
    assert policy.order([replace(old, wait=400), urgent])[0] == "bulk"


def test_slow_slot_risk_and_continuation_credit_stay_bounded():
    policy = FeedbackPolicy()
    timed = Candidate("scheduled", "a", 1, 2, 0, 0, 195, 0, 0)
    bulk = Candidate("routine", "b", 2, 2, 0, 130, None, 0, 0)
    assert policy.order((bulk, timed))[0] == "routine"
    observed = replace(timed, recent_p75=110)
    assert policy.order((bulk, observed))[0] == "scheduled"
    final = replace(timed, process_id="done", slack=None, continuation=True, last_thread_turn=1)
    assert policy.order((replace(bulk, wait=0), final))[0] == "done"
    assert policy.order((bulk, final))[0] == "routine"
    assert policy.order((replace(bulk, level=4), observed))[0] == "routine"
    assert policy.order((replace(bulk, level=1, wait=500),
                         replace(observed, level=3, prior_wait=500, continuation=True)))[0] == "routine"


def test_round_robin_agents_then_threads_with_fanout():
    policy = FeedbackPolicy()
    entries = {str(i): "A" if i < 30 else "B" for i in range(31)}
    turns, agents, threads = [], {}, {}
    for tick in range(1, 61):
        ready = tuple(Candidate(pid, agent, int(pid), 2, 0, 0, None, agents.get(agent, 0),
                                threads.get(pid, 0)) for pid, agent in entries.items())
        pid = policy.order(ready)[0]
        turns.append(pid)
        agents[entries[pid]] = threads[pid] = tick
    assert turns[1::2] == ["30"] * 30
    assert turns[::2] == [str(i) for i in range(30)]


def test_many_workers_do_not_favor_an_agent_with_more_ready_children():
    ready = tuple(Candidate(str(i), name, i, 2, 0, 0, None, 0, 0)
                  for i, name in enumerate("A" * 14 + "BBCC"))
    slots = FeedbackPolicy().order(ready)
    assert slots[:6] == ["0", "14", "16", "1", "15", "17"]
    assert len(set(slots)) == len(ready)


def test_one_offer_per_thread_inside_each_agent_before_more_parallel_children():
    # Both 'desk' and 'lab' have multiple independent objectives, each
    # identified by its original submission sequence. Their children must
    # not displace another thread of the same agent from the first pass.
    ready = tuple(Candidate(pid, name, sequence, 2, 0, 0, None, 0, 0)
                  for name, sequence, pids in (("desk", 1, "abc"), ("desk", 2, "de"),
                                                ("lab", 3, "fg"), ("lab", 4, "h"))
                  for pid in pids)
    assert FeedbackPolicy().order(ready) == list("afdhbgec")
    # Synchronous demand always retains its arrival order.
    top = tuple(replace(item, level=4, top_order=item.sequence) for item in ready)
    assert FeedbackPolicy().order(top[::-1]) == list("abcdefgh")


def test_fork_cannot_multiply_a_continuation_bonus():
    policy = FeedbackPolicy()
    branch = Candidate("a", "desk", 1, 2, 1, 0, None, 2, 2, continuation=True)
    sibling = replace(branch, process_id="b")
    peer = Candidate("peer", "desk", 2, 2, 2, 0, None, 2, 1)
    assert policy.order((branch, sibling, peer)) == ["peer", "a", "b"]
    assert policy.order((branch, peer)) == ["a", "peer"]
    assert policy.order((branch, replace(sibling, continuation=False), peer))[0] == "peer"
    assert policy.order(tuple(replace(c, level=4) for c in (branch, sibling, peer))) == ["a", "b", "peer"]


@pytest.mark.parametrize("elapsed", [None, 0.02, 0.15])
async def test_newly_ready_top_continuation_keeps_its_place_and_bounded_wait(settings, monkeypatch, elapsed):
    from polyinference.scheduler import dispatch

    async def run(task, *_):
        return task

    tick = 10.0
    rows = [host(k, preferences={"priority": "top" if k != "other" else "low"})
            for k in ("first", "chain", "peer", "other")]
    async with open_managed_batch(settings, rows, programs={"copy": HostProgram("1", run)}) as batch:
        monkeypatch.setattr(dispatch, "perf_counter", lambda: tick)
        gate = batch.dispatcher
        gate.top_callback("chain", returning=True)
        assert gate._callback_delay(gate.jobs["peer"]) == 0
        budget = dispatch.TOP_CALLBACK_SECONDS
        if elapsed is not None:
            assert gate._callback_delay(gate.jobs["other"]) == pytest.approx(dispatch.TOP_RETURN_SECONDS)
            tick += elapsed
            budget = min(budget, dispatch.TOP_RETURN_SECONDS - elapsed)
        gate.top_callback("chain")
        assert gate._callback_delay(gate.jobs["first"]) == 0
        assert gate._callback_delay(gate.jobs["peer"]) == pytest.approx(budget)
        tick += budget / 2
        gate.top_callback("chain")
        gate.top_callback("chain", returning=True)
        assert gate._callback_delay(gate.jobs["peer"]) == pytest.approx(budget / 2)
        tick += budget
        assert gate._callback_delay(gate.jobs["other"]) == 0


@pytest.mark.parametrize("peer", ["team", "desk"])
async def test_fork_after_a_completed_step_shares_the_first_two_worker_grants(settings, peer):
    clock = now()
    start = {"not_before": (clock + timedelta(seconds=3)).isoformat()}
    calls = []

    async def run(task, documents, dependencies):
        calls.append(task)
        return task

    def controller(runtime):
        return Dispatcher(runtime, clock=lambda: clock)

    seed = WorkStep("seed", compute=run)
    children = tuple(WorkStep(f"child-{i}", ("seed",), compute=run) for i in range(6))
    join = WorkStep("join", tuple(step.name for step in children), compute=run)
    programs = {"fork": Workflow("1", (seed, *children, join), "join"), "copy": HostProgram("1", run)}
    rows = [host("first", program="fork", agent_id="team", step_preferences={s.name: start for s in children}),
            host("other", agent_id=peer, step_preferences={"run": start})]

    async with open_managed_batch(settings, rows, programs=programs, controller_factory=controller) as batch:
        # Release the whole fork and its peer at the same instant, after seed has committed.
        async def presented():
            while len(batch.dispatcher.waiting) < len(children) + 1:
                await asyncio.sleep(0)

        await asyncio.wait_for(presented(), 5)
        assert calls == ["first"]
        clock += timedelta(seconds=3)
        batch.dispatcher.wake()
        results = await asyncio.wait_for(batch.wait(), 10)
    assert sorted(calls[1:3]) == ["first", "other"]
    assert calls.count("first") == len(children) + 2 and calls.count("other") == 1
    assert [r["answer"] for r in results] == ["first", "other"]


def test_auto_counts_service_between_genuine_handoffs():
    state = (0, 0.0)
    for _ in range(4):
        state = after_step(*state, service=2.5, blocked=False)
    assert state == (-1, 10)
    # A single fast request to a tool does not erase a sustained burst.
    state = after_step(*state, service=0.01, blocked=True)
    assert state == (-1, 0)
    state = after_step(*state, service=0.7, blocked=False)
    state = after_step(*state, service=90, blocked=True)
    assert state == (0, 0)
    assert after_step(*state, service=0.01, blocked=True) == state
    assert after_step(1, 2, service=8, blocked=False) == (0, 10)
    assert after_step(0, 10, service=0.2, blocked=False) == (0, 10.2)
    assert after_step(0, 1.5, service=5, blocked=True) == (1, 0)
