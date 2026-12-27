"""Process eligibility policy. No storage, event loop, provider or kernel dependencies."""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, replace
from itertools import groupby
from typing import Protocol

PRIORITIES = ("auto", "low", "mid", "high", "top")
AGE_SECONDS = 30.0
SERVICE_QUANTUM = 10.0
TOP_BURST = 8
AGING_LIMIT = 120


def relief_order(ready, order, grants, last_relief, entered):
    """At most one service opportunity between Top bursts. Never grant a resource here."""
    if grants == last_relief:
        return order, set()
    aged = []
    for c in ready:
        if c.level == 4:
            continue
        skipped = grants - max(last_relief, entered(c.process_id))
        if skipped >= TOP_BURST or skipped > 0 and c.wait >= AGING_LIMIT:
            aged.append(c)
    if not aged:
        return order, set()
    aged.sort(key=lambda c: (-c.wait, c.last_agent_turn, c.last_thread_turn, c.sequence, c.process_id))
    rescue = {c.process_id for c in aged}
    return [c.process_id for c in aged] + [pid for pid in order if pid not in rescue], rescue


def priority_level(priority: str, feedback: int = 0) -> int:
    if priority == "auto":
        return 2 + max(-1, min(1, feedback))
    if priority not in PRIORITIES:
        raise ValueError("Choose Auto, Low, Mid, High or Top priority")
    return PRIORITIES.index(priority)


def feedback_after(feedback: int, *, service: float, blocked: bool) -> int:
    """Reward yielding after a short burst. Polls and admission delays never count."""
    if blocked and service <= 2:
        return min(1, feedback + 1)
    if service >= SERVICE_QUANTUM:
        return max(-1, feedback - 1)
    return feedback


def after_step(feedback: int, burst: float, *, service: float, blocked: bool) -> tuple[int, float]:
    """Measure occupied service between genuine waits across as many steps as needed."""
    if blocked:
        # An external read taking a long time is not sustained compute. Only a
        # short preceding burst qualifies. Back-to-back waits do not earn points.
        if 0 < burst <= 2:
            feedback = feedback_after(feedback, service=burst, blocked=True)
        return feedback, 0.0
    total = burst + max(0, service)
    quanta = int(total // SERVICE_QUANTUM) - int(burst // SERVICE_QUANTUM)
    return max(-1, feedback - quanta), total


@dataclass(frozen=True)
class Candidate:
    process_id: str
    agent: str
    sequence: int
    level: int
    top_order: int
    wait: float
    slack: float | None
    last_agent_turn: int
    last_thread_turn: int
    prior_wait: float = 0
    recent_p75: float = 0
    continuation: bool = False


def shared_slack(ready, demand):
    """Account for work due at or before each target on a contested resource.

    Work sharing two bottlenecks is counted once, against the tighter
    constraint. Only ready steps contribute. Future work never idles a slot.
    """
    loads = defaultdict(list)
    for pid, (due, seconds, resources) in demand.items():
        for key, slots in resources:
            loads[key].append((due, pid, seconds / slots))
    slack = {}
    for entries in loads.values():
        total = 0
        for due, group in groupby(sorted(entries), key=lambda entry: entry[0]):
            same_time = list(group)
            total += sum(seconds for _, _, seconds in same_time)
            for _, pid, _ in same_time:
                slack[pid] = min(slack.get(pid, due), due - total)
    return tuple(replace(item, slack=min(item.slack, slack[item.process_id]))
                 if item.process_id in slack else item for item in ready)


class Policy(Protocol):
    """Return an ordered permutation of ready process IDs. No dispatch authority."""

    def order(self, ready: tuple[Candidate, ...]) -> list[str]: ...


def _rotate(groups):
    """Offer one child from each group in turn, dropping exhausted groups."""
    active = deque(map(iter, groups))
    while active:
        children = active.popleft()
        child = next(children, None)
        if child is not None:
            active.append(children)
            yield child


class FeedbackPolicy:
    """FCFS for synchronous demand, aging and agent/thread rotation otherwise."""

    @staticmethod
    def key(item: Candidate, *, parallel: bool = False) -> tuple:
        if item.level == 4:
            return (0, item.top_order, item.sequence, item.process_id)
        # An issued model call cannot yield until its next checkpoint. Leave
        # room for a model, lookup and follow-up, plus part of a recent slow
        # call. Age remains unbounded even during an urgent stream.
        slack = item.slack
        if slack is not None:
            slack -= 3 * AGE_SECONDS + min(4 * AGE_SECONDS, item.recent_p75 / 2)
        urgent = slack is not None and slack <= 2 * AGE_SECONDS
        boost = 0
        if slack is not None:
            if urgent:
                boost = 6 + (item.level == 2)
            elif slack <= 4 * AGE_SECONDS:
                boost = 3
            elif slack <= 6 * AGE_SECONDS:
                boost = 1
        # An intermediate tool read should not erase the urgency earned
        # waiting for earlier steps. Keep this carry bounded for fairness.
        carry = min(4 * AGE_SECONDS, item.prior_wait) if urgent else 0
        # Prefer finishing a turn already in progress. Never stack credit
        # across steps or reward a wave of parallel siblings for one result.
        progress = 2 if item.continuation and not parallel else 0
        score = item.level + boost + progress + int((max(0, item.wait) + carry) // AGE_SECONDS)
        return (1, -score, not urgent, slack if urgent else 0, item.last_agent_turn,
                item.last_thread_turn, item.sequence, item.process_id)

    def order(self, ready: tuple[Candidate, ...]) -> list[str]:
        # Every child released by a completed step can look like its
        # sequential continuation. Withhold the bonus for a ready fork
        # before grouping by score so its children share turns with peers.
        widths = Counter((c.agent, c.sequence) for c in ready)
        ranked = [(self.key(c, parallel=widths[c.agent, c.sequence] > 1), c) for c in ready]
        ranked.sort(key=lambda pair: pair[0])
        # A single pass may fill several workers before a completion updates
        # the turn counters. Offer every agent one slot in a tier before its
        # next child, and rotate that agent's original submission sequences
        # so a wide workflow cannot crowd out its other ready objectives.
        result = []
        for tier, group in groupby(ranked, key=lambda pair: pair[0][:2]):
            if tier[0] == 0:
                result.extend(c.process_id for _, c in group)
                continue
            agents = {}
            for _, item in group:
                threads = agents.setdefault(item.agent, {})
                threads.setdefault(item.sequence, []).append(item.process_id)
            result.extend(_rotate(_rotate(threads.values()) for threads in agents.values()))
        return result
