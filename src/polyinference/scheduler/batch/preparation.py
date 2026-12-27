"""Bound first-step setup on the coordinator without taking a worker or route."""

from collections import Counter

from ..policy import Candidate, FeedbackPolicy
from ..timing import eligible_seconds
from .workflow import Workflow


def _roots(batch, key):
    item = batch.plans[key].item
    if item.design != "host":
        return (batch.dispatcher.jobs[key].future_role[1],)
    program = batch.options["programs"][item.program]
    if isinstance(program, Workflow):
        return tuple(step.name for step in program.steps if not step.after)
    return ("run",)


def ready_at(batch, key, at):
    """A deferred driver starts earning credit only when a root can start."""
    job = batch.dispatcher.jobs[key]
    return max(at, min(job.window(step)[0] or at for step in _roots(batch, key)))


def _path(batch, key, step):
    # A hint for presenting diverse or pinned requests. The actual ticket
    # still needs today's input, authorization, budget and quota.
    routes = batch.plans[key].routes
    if step not in routes:
        return None
    return tuple(sorted(c["binding"] for c in routes[step] if c["state"] in ("run", "wait")))


def wave(batch, ready, at):
    """Rank unprepared roots alongside competing process tickets."""
    gate = batch.dispatcher
    workers = batch.config.max_workers
    limit = max(4, workers * 2)
    if (not ready or len(ready) + len(batch.tasks) <= limit
            or type(gate.policy) is not FeedbackPolicy):
        # An alternate controller must still see the entire presented set.
        return ready

    # Project the next free seats. An agent occupying a worker has taken
    # its turn even if that step has not published its service record yet.
    turns = dict(gate._agent_turns)
    active = set()
    for ticket in gate.active.values():
        active.add(ticket.job.id)
        turns[ticket.job.agent] = gate._turn + 1
    stalled, competing = set(), set()
    candidates, paths = [], {}
    for ticket in gate.waiting.values():
        job = ticket.job
        if (job.paused or job.cancelled or (ticket.retry_at and ticket.retry_at > at)
                or (ticket.decision and ticket.decision.state == "wait")
                or (job.window(ticket.step)[0] or at) > at):
            stalled.add(job.id)
            continue
        competing.add(job.id)
        candidates.append(ticket.candidate(at, turns))
        # A tool waiter competes for its broker pool. It cannot represent
        # the unrestricted calculation path (None) when a supervised reader
        # lends the batch its worker. Model paths are tuples of bindings.
        paths[ticket.pid] = {ticket.pool or _path(batch, job.id, ticket.step)}

    resumed, future = [], []
    for key in ready:
        if batch.rows[key].get("claimed_at"):
            # Only the journaled graph can tell whether a model or branch
            # has already finished. Restore its next ticket even if the
            # original first step would be unable to run today.
            resumed.append(key)
            continue
        job = gate.jobs[key]
        roots = {step: job.window(step) for step in _roots(batch, key)}
        steps = [step for step, (start, _, _, _) in roots.items() if not start or start <= at]
        if not steps:
            # The process gate owns the timer even for a future first step.
            future.append(key)
            continue
        paths[key] = {_path(batch, key, step) for step in steps}
        target = min((roots[s][1] for s in steps if roots[s][1]), default=None)
        wait = batch.rows[key].get("admission_wait")
        due = (target - at).total_seconds() - job.duration if target else None
        candidates.append(Candidate(key, job.agent, job.sequence, job.level, job.top_order,
                                    eligible_seconds(wait, at) if wait else 0, due,
                                    turns.get(job.agent, 0), job.last_turn, job.eligible))

    drivers = (batch.tasks.keys() & batch.registered) - (stalled - active - competing)
    space = max(0, limit - len(drivers) - len(resumed))
    if not active and not competing and not space:
        # All current callbacks may themselves be waiting on setup.
        space = 1
    selected = []
    represented = Counter()
    extra = workers
    order = gate.policy.order(tuple(candidates))
    # Keep at least one ordinary contender visible at the actual process
    # gate. Otherwise every Top completion just prepares another Top driver
    # and the bypass counter never sees the ordinary request.
    ordinary = {c.process_id for c in candidates if c.level < 4}
    for rank, key in enumerate(order):
        # An already presented request counts only at its own rank. A new
        # winner (including an earlier Top promotion) can displace it here.
        if key in gate.waiting:
            represented.update(paths[key])
            continue
        if space or rank < workers:
            space = max(0, space - 1)
        elif extra and any(represented[path] < workers for path in paths[key]):
            # A blocked pool must not hide another set of destinations.
            # Several older jobs on that path may fill the free workers
            # before a later one on a different path is due a turn.
            extra -= 1
        else:
            continue
        selected.append(key)
        represented.update(paths[key])
    if ordinary and not ordinary.intersection(selected) and not ordinary.intersection(gate.waiting):
        # An extra contender must never hide the first viable Top path.
        selected.append(next(k for k in order if k in ordinary))
        space = max(0, space - 1)
    return resumed + selected + future[:space]
