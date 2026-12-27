"""Content-free observations for interactive monitoring and offline previews."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import timedelta
from heapq import heapify, heapreplace

from ..contracts import OperationResult
from ..primitives import canonical, digest
from .routing.ledger import reset
from .timing import parse_time, wait_end

TOP_HOLD = "Waiting for scheduled Top work to start"
PROJECTED_WAITS = frozenset({"account window", "scheduled quota reserve", "provider cooldown",
                             "provider retry delay", "account observation in future"})


def _slot_time(dispatcher, job, at):
    """Simulate just the contested pool/account in the last admission order."""
    kind = "account" if job.reason == "account concurrency" else "pool"
    nodes = getattr(dispatcher.router, "nodes", {})
    route = nodes.get(job.decision.binding)
    if not route:
        return None
    capacity = route.limits.max_inflight if kind == "account" else route.endpoint.max_inflight

    def shares(ticket):
        choice = ticket.decision if ticket.admitted else ticket.job.decision
        node = nodes.get(choice.binding) if choice else None
        return node and getattr(node, kind) == getattr(route, kind)

    free = [ticket.admitted + timedelta(seconds=ticket.job.duration)
            for ticket in dispatcher.active.values() if shares(ticket)]
    # A missing owner can be an unresolved physical hold. An overdue owner
    # has no credible release time. Neither can be replaced by a hard expiry.
    if not free or len(free) != capacity or min(free) <= at:
        return None
    heapify(free)
    ahead = [ticket.job for ticket in dispatcher.waiting.values()
             if ticket.job.position and ticket.job.position < job.position
             and ticket.job.reason in {"account concurrency", "physical pool busy"} and shares(ticket)]
    for other in sorted(ahead, key=lambda entry: entry.position):
        heapreplace(free, free[0] + timedelta(seconds=other.duration))
    return free[0]


def step_estimates(dispatcher, job, active, waiting, at):
    """Best effort for one step. Never publish a start past a send or expiry gate."""
    if job.paused or job.cancelled or dispatcher.unavailable:
        return None, None
    ticket = active or waiting
    if not ticket:
        release = job.release_at
        return (release.isoformat() if release and at < release < job.cutoff else None), None
    if active:
        start = active.admitted
    elif job.position and (job.reason in PROJECTED_WAITS or job.reason == TOP_HOLD):
        # A check may only make room for an earlier contender.
        if not waiting.wait_estimate:
            return None, None
        start, finish = waiting.wait_estimate
        if start <= at or start >= ticket.deadline or finish > job.window(ticket.step)[3]:
            return None, None
        return start.isoformat(), finish.isoformat()
    elif job.next_event and job.next_event > at:
        start = job.next_event
    elif job.position and job.reason in {"account concurrency", "physical pool busy"} and job.decision:
        start = _slot_time(dispatcher, job, at)
    else:
        start = None
    if not start or start >= ticket.deadline:
        return None, None
    expiry = job.window(ticket.step)[3]
    finish = start + timedelta(seconds=job.duration)
    return start.isoformat(), finish.isoformat() if at < finish <= expiry else None


def _window(candidate, limits, i, window):
    at = candidate.evaluated_at
    known = candidate.quota_known and limits.verified and at and (
        not window.observed_at or window.observed_at <= at)
    evidence = candidate.window_evidence[i] if known and i < len(candidate.window_evidence) else None
    result = {
        "unit": window.unit, "seconds": window.seconds, "limit": window.limit,
        "calendar": window.calendar,
        "kind": "calendar" if window.calendar else "fixed" if window.anchor else "rolling",
        "next_reset": reset(window, at).isoformat() if window.anchor and at else None,
        "remaining": candidate.remaining[i] if known and i < len(candidate.remaining) else None,
        "protected": evidence.protected if evidence else None,
    }
    if (evidence and evidence.next_expiry
            and (not limits.known_until or evidence.next_expiry < limits.known_until)):
        result.update(next_expiry=evidence.next_expiry.isoformat(), expiring=evidence.expiring,
                      estimated=evidence.estimated)
    return result


def routes(router, decision):
    """Record the evidence for a choice, including which limits were unknown."""
    if not decision:
        return []
    result = []
    for candidate in decision.candidates:
        limits = candidate.limits or router.nodes[candidate.binding].limits
        windows = [_window(candidate, limits, i, window) for i, window in enumerate(limits.windows)]
        known = candidate.quota_known and limits.verified and all(w["remaining"] is not None for w in windows)
        result.append({**candidate.model_dump(mode="json"), "id": candidate.binding, "windows": windows,
                       "evaluated_at": candidate.evaluated_at.isoformat() if candidate.evaluated_at else None,
                       "quota_known": known, "remaining": [w["remaining"] for w in windows] if known else [],
                       "selected": decision.state == "run" and decision.binding == candidate.binding})
    return result


def attempts_by_objective(dispatcher):
    """Only the durable handoff ledger counts. A provisional grant costs nothing."""
    groups = defaultdict(list)
    if dispatcher:
        dispatcher.router.ledger.refresh()
        for attempt in dispatcher.router.ledger.attempts.values():
            groups[attempt.objective_id].append(attempt)
    return groups


def document_matches(runtime, row):
    """Count excerpts per consumed local lookup. Keep the queries and text private."""
    key, agent = row["id"], row["agent"]
    prefix = f"general-agents/invocations/{key}/graph/consumed/"
    kind = "lookup" if agent == "simple" else "evidence"
    counts = []
    for i in range(3):
        step = f"{kind}-{i}"
        saved = runtime.records.get(prefix + step)
        if not saved:
            # A rejected Simple decision consumes a turn without opening
            # a lookup. Its repair can still read on a later turn.
            continue
        pid = f"ga-{key}.{agent}-tool-{step}"
        op = "ga-effect-" + pid
        try:
            receipt = saved[1]["outcome"]
            effect = runtime.records.get("effect/" + op)[1]
            payload = effect["request"]["payload"]
            result = OperationResult.model_validate(effect.get("delivery_result") or effect["result"])
            if (receipt["pid"] != pid or receipt["step"] != step or receipt["operation_id"] != op
                    or payload.get("capability_id") != "sources.lookup." + key
                    or effect["state"] != "succeeded" or result.state != "succeeded"
                    or result.operation_id != op or result.scope != runtime.scope.model_copy(update={"process_id": pid})
                    or digest(canonical(result)) != receipt["digest"]):
                raise ValueError("Unverified lookup")
            hits = json.loads(runtime.artifacts.read(result.output_refs[0]))["hits"]
            counts.append(len(hits) if isinstance(hits, list) else None)
        except (KeyError, IndexError, ValueError, TypeError, OSError, AttributeError):
            counts.append(None)
    return tuple(counts)


def after_reply(row, previous):
    """Elapsed wall time for a follow-up that actually awaited its input."""
    if row["status"] != "completed" or not previous or previous["status"] != "completed":
        return {}
    ready = parse_time(previous.get("finished_at"))
    end = parse_time(row.get("finished_at"))
    release = parse_time((row.get("scheduling") or {}).get("release_at"))
    start = parse_time(row["created_at"])
    if ready and end and max(start, release or start) < ready <= end:
        return {"after_reply_seconds": round((end - ready).total_seconds(), 3)}
    return {}


def details(row, item, attempts, at, *, previous=None):
    finished = parse_time(row.get("finished_at")) or at
    created = parse_time(row["created_at"])
    age = max(0, (finished - created).total_seconds())
    release = parse_time(item.get("release_at"))
    elapsed = (finished - release).total_seconds() if release and finished >= release else None
    if row.get("included_run"):
        item = {**item, "included_run": row["included_run"]}
    if previous:
        # Show only the overlap with this turn's own release window.
        # The predecessor may finish, fail or be withdrawn before us.
        until = min(wait_end(row, finished), parse_time(previous.get("finished_at")) or at)
        start = max(created, release or created)
        item = {**item, "previous_reply_seconds": round(max(0, (until - start).total_seconds()), 3)}
    total_cost = sum(a.cost for a in attempts) if all(a.cost is not None for a in attempts) else None
    confirmed = [a for a in attempts if a.finished and not a.unsubmitted]
    outstanding = [a for a in attempts if not a.finished]
    # Sum per-call intervals, including time until a recovered result.
    # An open reservation has no receipt and a refused send used no model.
    if confirmed:
        elapsed_calls = sum(max(0, (a.finished - a.at).total_seconds()) for a in confirmed)
        item = {**item, "model_receipt_seconds": round(elapsed_calls, 3)}
    if outstanding:
        item = {**item, "oldest_handoff_at": min(a.at for a in outstanding).isoformat()}
    # A reservation is a conservative bound, not evidence of usage. Keep
    # estimates separate even when some attempts already have provider data.
    reported = [a.tokens for a in confirmed if a.reported_tokens]
    unreported = [a.tokens for a in confirmed if not a.reported_tokens]
    submitted = item["sent"]
    if outstanding:
        evidence = "A provider handoff is recorded. Final settlement is pending."
        if submitted is False:
            submitted = None
    elif confirmed:
        evidence = "The provider attempt has a recorded outcome."
    elif attempts:
        evidence = "The transport confirmed that no model request was submitted."
        submitted = False
    elif submitted is None:
        evidence = "No confirmed provider submission is available."
    else:
        evidence = "No provider handoff recorded."
    if any(a.success or a.submission_confirmed for a in confirmed):
        submitted = True
    return {**item, "age_seconds": round(age, 3), "sent": submitted, "evidence": evidence,
            "finished_at": row.get("finished_at"),
            "seconds_since_release": round(elapsed, 3) if elapsed is not None else None,
            "attempts": len(attempts), "failures": sum(bool(a.finished) and not a.success for a in attempts),
            "retries": sum(a.retry for a in attempts), "tokens": sum(a.tokens for a in attempts),
            "reported_tokens": sum(reported) if reported or not (unreported or outstanding) else None,
            "reserved_tokens": sum(a.tokens for a in outstanding),
            "unreported_token_estimate": sum(unreported) if unreported else None,
            "estimated_microusd": total_cost, "unsettled_attempts": len(outstanding)}
