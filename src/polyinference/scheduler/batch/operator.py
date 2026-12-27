"""Private batch views, live control channel and an offline request path."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import stat
import tempfile
from contextlib import closing
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from ...primitives import canonical, digest, now
from ...runtime.storage import Records
from ..observations import TOP_HOLD
from ..policy import PRIORITIES
from ..routing.ledger import Ledger
from ..timing import eligible_seconds
from .manifest import MAX_ROW_BYTES

BATCH = "scheduler/batch"
OWNER = BATCH + "/owner"
STATE = BATCH + "/state/"
INPUT = BATCH + "/input/"
RESULT = BATCH + "/result/"
TERMINAL = {"failed", "cancelled", "completed", "expired", "dependency_failed", "rejected"}


def owned(root):
    info = root.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise ValueError("Use an owned state directory without shared write access")


def view(row):
    data = {k: v for k, v in row.items() if k not in {
        "clock_domain", "monotonic_cutoff_ns", "original", "digest", "send_clock", "admission_wait"}}
    data.setdefault("control_revision", 1)
    if row["status"] == "running" and (process := row.get("process")) and process.get("status") == "waiting":
        # Older journals can record a start one poll before the process
        # projection catches up. A candidate is not a confirmed selection.
        data["process"] = dict(process, status="running", provider=None, position=None, reason=None,
                               protected_for=None, estimated_start=None, estimated_finish=None, next_event=None)
    if row["status"] not in TERMINAL:
        at = now()
        data["age_seconds"] = max(0, (at - datetime.fromisoformat(row["accepted_at"])).total_seconds())
        data["actions"] = [] if row["cancelled"] else [
            "resume" if row["paused"] else "pause", "cancel", "set_priority"]
        # The control and its receipt commit before the next poll. Reflect
        # that intent without claiming an active effect has stopped.
        if row["cancelled"]:
            data["status"] = "cancelling"
            if data.get("blocker") != "reconciliation":
                data["blocker"] = None
        elif row["paused"] and row["status"] not in {"paused", "queued", "scheduled"}:
            data["status"] = "pausing"
        if not row.get("process"):
            if not row["cancelled"]:
                if row["paused"] and data["status"] != "pausing" and data.get("blocker") != "reconciliation":
                    data.update(status="paused", blocker="paused")
                elif not row["paused"] and row["status"] == "paused":
                    future = row["release_at"] and datetime.fromisoformat(row["release_at"]) > at
                    data.update(status="queued", blocker="scheduled" if future else None)
            if not row.get("last_progress") and (wait := row.get("admission_wait")):
                data["eligible_seconds"] = round(eligible_seconds(wait, at), 3)
            data["next_event"] = None if row["cancelled"] else min(end for end in (
                row["release_at"] if data.get("blocker") == "scheduled" else None,
                row["cutoff"], row["stop_sending_at"] if row["variant"] != "host" else None,
            ) if end)
            data.setdefault("sent", None if row.get("claimed_at") else False)
            data["status_line"] = _status_line(data)
        elif data["status"] in {"cancelling", "pausing"}:
            data["status_line"] = data["status"].capitalize() + " · awaiting a safe checkpoint"
    # Live SDK responses must not share mutable prerequisites, budgets or
    # process state with an accepted objective.
    return deepcopy(data)


def outcome(row, result=None, *, read=None):
    if row["status"] not in TERMINAL:
        return view(row)
    if row["status"] == "dependency_failed" and read:
        # Explain the failed link from the same snapshot. Never open
        # another task's private input or answer to explain the failure.
        failed = {}
        for key in row["depends_on"]:
            parent = read(STATE + key)
            if (isinstance(parent, dict) and parent.get("id") == key
                    and parent.get("status") in TERMINAL - {"completed"}):
                failed[key] = parent
        if failed:
            line = _prerequisites({**row, "depends_on": list(failed)}, failed, False)
            result = {**(result or {}), "status_line": "Dependency failed · " + line}
    return {"id": row["id"], "status": row["status"], "variant": row["variant"],
            "input_revision": row["input_revision"], **(result or {}),
            **({"error": row["error"]} if row.get("error") else {})}


def ordered(meta, rows):
    return [entry if "status" in entry else rows[entry["id"]] for entry in meta["entries"]] + [
        row for key, row in rows.items() if key not in meta["initial_ids"]]


class _Snapshot:
    """Read the same journal revision for budget observations and objective state."""

    def __init__(self, db, focus=None):
        self.db = db
        self.focus = focus

    get = Records.get

    def scan(self, prefix):
        if self.focus is None or prefix != Ledger.PREFIX + "attempt/":
            return Records.scan(self, prefix)
        # A single-task inspection must not follow unrelated effects or
        # checkpoints. Keep the same ordered debit stream for this task.
        return [(key, rev, json.loads(body)) for key, rev, body in self.db.execute(
            "SELECT key,revision,body FROM records WHERE key GLOB ? "
            "AND json_extract(body, '$.objective_id')=? ORDER BY key",
            (prefix + "*", self.focus))]


def _continued_step(records, attempt) -> str | None:
    """Confirm the new decision's parent without reading checkpoint contents."""
    _, marker, turn = attempt.process_id.rpartition("-decide-")
    if not marker or turn not in {"1", "2", "3"}:
        return None
    graph = f"general-agents/invocations/{attempt.objective_id}/graph/"
    intent = records.get(graph + "intent/decide-" + turn)
    if not intent or not isinstance(intent[1], dict) or intent[1].get("pid") != attempt.process_id:
        return None
    if not (parent := intent[1].get("parent")):
        return None
    for action in ("decide", "lookup"):
        step = f"{action}-{int(turn) - 1}"
        receipt = records.get(graph + "consumed/" + step)
        if receipt and isinstance(receipt[1], dict) and receipt[1].get("checkpoint") == parent:
            outcome = receipt[1].get("outcome")
            if isinstance(outcome, dict) and outcome.get("step") == step:
                return "correction" if receipt[1].get("correction") is True else "continuation"
    return None


def _pending_actions(pending):
    """Keep the inbox order. A request is not a committed change."""
    actions = {}
    for request in pending:
        name = request["action"]
        if name == "set_priority" and request.get("priority") in PRIORITIES:
            name = "priority change to " + request["priority"]
        elif name not in {"pause", "resume", "cancel"}:
            name = "change"
        actions.setdefault(request["id"], []).append(name)
    return actions


def _usage(db, rows, pending, *, focus=None):
    records = _Snapshot(db, focus)
    attempts = Ledger(records).snapshot()
    stats = {}
    for attempt in attempts:
        # A handoff may be newer than the last saved process snapshot.
        # A confirmed cutoff can establish a prior submission even while
        # its recovery is still waiting for an acknowledgement.
        row = rows.get(attempt.objective_id)
        if row:
            state = row.get("process") or row
            if attempt.success or (attempt.submission_confirmed and not attempt.unsubmitted):
                state["sent"] = True
            elif not attempt.unsubmitted and state.get("sent") is False:
                state["sent"] = None
        group = stats.setdefault(attempt.objective_id, {
            "attempts": 0, "retries": 0, "in_flight": 0, "failed": 0, "accounted_tokens": 0,
            "reported_tokens": 0, "reserved_tokens": 0, "unreported_token_estimate": 0,
            "estimated_microusd": 0})
        group["attempts"] += 1
        group["retries"] += int(attempt.retry)
        if attempt.retry and not attempt.unsubmitted:
            retained = records.get("effect/" + attempt.operation_id)
            links = retained[1]["request"].get("extensions", {}) if retained else {}
            if links.get("runtime/output-retry") and not links.get("runtime/model-retry"):
                group["output_recoveries"] = group.get("output_recoveries", 0) + 1
                if attempt.output_limit:
                    group["last_recovery_limit"] = attempt.output_limit
        group["in_flight"] += int(not attempt.finished)
        if (row and row.get("variant") == "simple" and not attempt.retry
                and not attempt.unsubmitted and (step := _continued_step(records, attempt))):
            if step == "correction":
                group["reply_corrections"] = group.get("reply_corrections", 0) + 1
                if not attempt.finished:
                    group["correcting_reply"] = True
            elif not attempt.finished:
                group["continuing_from_checkpoint"] = True
            elif attempt.success:
                group["continued_from_checkpoint"] = True
        if not attempt.finished:
            group["in_flight_retries"] = group.get("in_flight_retries", 0) + int(attempt.retry)
        group["failed"] += int(bool(attempt.finished) and not attempt.success)
        group["accounted_tokens"] += attempt.tokens
        if not attempt.finished:
            group["reserved_tokens"] += attempt.tokens
        elif attempt.reported_tokens:
            group["reported_tokens"] += attempt.tokens
        elif not attempt.unsubmitted:
            group["unreported_token_estimate"] += attempt.tokens
        if attempt.output_cutoff:
            group["output_cutoffs"] = group.get("output_cutoffs", 0) + 1
        if attempt.cost is None:
            group["estimated_microusd"] = None
        elif group["estimated_microusd"] is not None:
            group["estimated_microusd"] += attempt.cost
    for key, group in stats.items():
        if key in rows:
            rows[key]["inference"] = group
            rows[key]["token_accounting"] = (
                "Task total includes inputs and outputs across all attempts, including reservations. "
                "The output limit applies to each reply."
            )
    for row in (rows.values() if focus is None else (rows[focus],)):
        if process := row.get("process"):
            # A claim alone has no submission evidence. Reconcile the last
            # process update with the ledger before projecting either flag.
            if row.get("sent") is True:
                process["sent"] = True
            row["sent"] = process.get("sent")
        row["status_line"] = _status_line(row, rows, pending.get(row["id"]))


def _display_time(value):
    stamp = datetime.fromisoformat(value).astimezone()
    pattern = "%H:%M:%S %Z" if stamp.date() == now().astimezone().date() else "%Y-%m-%d %H:%M:%S %Z"
    return stamp.strftime(pattern)


def _task_limits(finish, send):
    labels = ["Task cutoff " + _display_time(finish)]
    if send and send != finish:
        labels.append("New model requests stop at " + _display_time(send))
        labels.append("The remaining time allows in-flight replies to arrive")
    return " · ".join(labels)


def _clock(value):
    """Omit unverified optional timing hints without changing the recorded state."""
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(value)
        return stamp if stamp.tzinfo is not None else None
    except (ValueError, TypeError, OverflowError):
        return None


def _prerequisites(row, rows, waiting):
    """Use only public IDs, pinned revisions and states from this snapshot."""
    parents = row["depends_on"]
    pins = row.get("dependency_revisions", {})

    def completed(key):
        parent = rows.get(key, {})
        return parent.get("status") == "completed" and pins.get(key, 1) == parent.get("input_revision", 1)

    # If a join has many inputs, show the ones still holding it up.
    visible = sorted(parents, key=completed)[:2] if len(parents) > 2 else parents
    labels = []
    for key in visible:
        revision = pins.get(key)
        detail = [f"revision {revision}"] if revision else []
        start = None
        if parent := rows.get(key):
            if revision and revision != parent.get("input_revision", 1):
                detail.append("revision mismatch")
            else:
                detail.append(parent["status"].replace("_", " "))
                if parent["status"] in {"queued", "scheduled"}:
                    start = _clock(parent.get("release_at"))
        labels.append(key + (" (" + ", ".join(detail) + ")" if detail else ""))
        if start and start > now():
            labels[-1] += " earliest start " + _display_time(start.isoformat())
    if len(parents) > len(labels):
        labels.append(f"{len(parents) - len(labels)} more")
    prefix = "Prerequisite " if len(parents) == 1 else "Prerequisites "
    if waiting and not all(map(completed, visible)):
        prefix = "waiting for " if len(parents) == 1 else "waiting for earlier results · " + prefix
    return prefix + ", ".join(labels)


def _status_line(row, rows=None, pending=None):
    """Content-free explanation of the latest committed scheduler evidence."""
    status = row["status"]
    process = row.get("process") or {}
    inference = row.get("inference") or {}
    parts = ["Model request" if status == "running" and (process.get("provider") or inference.get("in_flight"))
             else "Preparing task" if status == "claimed" else status.replace("_", " ").capitalize()]
    if row.get("input_revision", 1) > 1:
        parts.append(f"input revision {row['input_revision']}")
    if pending:
        label = ", ".join(pending[:2])
        if len(pending) > 2:
            label += f" and {len(pending) - 2} more"
        parts.append(label + " requested, awaiting host confirmation")
    if provider := process.get("provider"):
        label = "" if provider["selected"] else "candidate "
        parts.append(f"{label}{provider['binding']} ({provider['model']})")
    elif status in TERMINAL and (last := row.get("last_selected_provider")):
        parts.append(f"last model selected {last['binding']} ({last['model']})")
    if status == "completed" and row.get("variant") == "simple":
        if inference.get("continued_from_checkpoint"):
            parts.append("Continued from a saved checkpoint")
        parts.append("Response generated, content unverified")
    reason = process.get("reason") or row.get("blocker")
    if reason and reason not in {"available", "paused"}:
        if reason == "scheduled" and row.get("release_at"):
            parts.append("waiting until " + _display_time(row["release_at"]) + " (earliest start)")
        elif reason == TOP_HOLD:
            key = process.get("protected_for")
            subject = f"task {key}" if key and rows and key in rows else "work"
            start = process.get("next_event")
            when = " at " + _display_time(start) if start else ""
            parts.append(f"Waiting for scheduled Top {subject} to start{when}")
        elif reason == "dependency" and rows is None:
            parents = row.get("depends_on", ())
            parts.append("waiting for " + (parents[0] if len(parents) == 1 else "earlier results"))
        elif reason != "dependency":
            parts.append({"physical pool busy": "all provider slots in use",
                          "account concurrency": "all account slots in use"}.get(reason, reason))
    if rows is not None and row.get("depends_on"):
        parts.append(_prerequisites(row, rows, reason == "dependency"))
    if row.get("priority") == "top" and status in {"queued", "waiting"} and not row.get("paused"):
        parts.append("Top priority when current work can pause safely. Displaced work resumes automatically when eligible")
    if position := process.get("position"):
        parts.append(f"position {position} among waiting steps")
    # Expiry can also serve as the internal planning target. A distinct
    # earlier target is advisory and never shortens the task's grant.
    if status not in TERMINAL and (target := _clock(row.get("target_at"))):
        if (cutoff := _clock(row.get("cutoff"))) and target < cutoff:
            label = "Soft target passed" if target < now() else "Soft target"
            parts.append(label + " " + _display_time(row["target_at"]))
    if process.get("provider") or inference:
        sent = row.get("sent")
        # sent describes the whole objective. A later step may be waiting
        # even after one or more successful provider calls.
        if inference.get("in_flight"):
            pending = "Waiting for a result" if status == "running" else "Outcome unresolved"
            # A prior success does not establish receipt for this attempt.
            if sent:
                parts.append("Earlier submission confirmed for this task")
                if inference["in_flight"] == 1 and "in_flight_retries" in inference:
                    if inference["in_flight_retries"]:
                        parts.append("Current request is a retry")
                    elif inference.get("correcting_reply"):
                        parts.append("Correcting an invalid or repeated model reply")
                    elif inference.get("continuing_from_checkpoint"):
                        parts.append("Continuing from a saved checkpoint with a new model step")
                    else:
                        parts.append("Current request is a new model step")
            parts.append(pending + ". We can't confirm yet that the model received this request")
            if status == "running" and row.get("blocker") != "reconciliation":
                parts.append("No need to resend while this request is running")
        elif sent and status not in TERMINAL:
            parts.append("Earlier submission confirmed for this task, no model call currently recorded in flight")
        else:
            parts.append("Model submission confirmed" if sent else
                         "Not sent" if sent is False else "Submission confirmation pending")
    elif status == "claimed":
        parts.append("No model call recorded yet")
    elif status in {"cancelling", "cancelled"} and row.get("sent") is False and row.get("variant") != "host":
        parts.append("Not sent to a model")
    if (count := inference.get("reply_corrections")) and not inference.get("correcting_reply"):
        parts.append("1 reply correction" if count == 1 else f"{count} reply corrections")
    if cutoffs := inference.get("output_cutoffs"):
        parts.append("1 output cutoff" if cutoffs == 1 else f"{cutoffs} output cutoffs")
    if retries := inference.get("retries"):
        parts.append("1 retry" if retries == 1 else f"{retries} retries")
        if inference.get("output_recoveries"):
            limit = inference.get("last_recovery_limit")
            bound = f"the same {limit}-token limit" if limit else "the same limit"
            parts.append("shorter response requested under " + bound + " per reply")
    if "document_matches" in row:
        counts = row["document_matches"]
        parts.append("Document matches by lookup " + " → ".join(
            "unknown" if count is None else str(count) for count in counts
        ) if counts else "No document lookup recorded")
    if finish := process.get("estimated_finish"):
        if datetime.fromisoformat(finish) > now():
            parts.append("estimated step finish " + _display_time(finish) + " (final answer time unknown)")
        elif status == "running":
            parts.append("taking longer than estimated")
    if (row.get("blocker") == "reconciliation" or reason and "reconciliation" in reason):
        parts.append("check unresolved operations")
    elif status == "pausing":
        parts.append("awaiting a safe checkpoint")
    elif not pending and row.get("paused") and not row.get("cancelled") and status not in TERMINAL:
        at = now()
        start = row.get("release_at")
        send_end = row.get("stop_sending_at")
        if row.get("cutoff") and datetime.fromisoformat(row["cutoff"]) <= at:
            parts.append("time limit reached")
        elif (send_end and row.get("variant") != "host" and row.get("sent") is False
              and datetime.fromisoformat(send_end) <= at):
            parts.append("send window closed")
        elif start and datetime.fromisoformat(start) > at:
            parts.append("resume to allow work from " + _display_time(start) + " (earliest start)")
        elif start and not row.get("claimed_at"):
            parts.append("scheduled start reached, resume to rejoin the queue now")
        else:
            parts.append("resume to continue")
    elif not pending and not row.get("cancelled") and status in {"queued", "waiting"} and reason in {
            "physical pool busy", "account concurrency", "dependency", "scheduled",
            "Waiting for a worker checkpoint", TOP_HOLD}:
        parts.append("continues automatically while the host is running")
    return " · ".join(parts)


def _loaded_results(row, read):
    """Check the host's input receipts, without exposing the referenced answer."""
    receipts = read(BATCH + "/dependencies/" + row["id"])
    consistent = isinstance(receipts, dict) and set(receipts) == set(row["depends_on"])
    items = []
    for key in row["depends_on"]:
        expected = row["dependency_revisions"][key]
        status = "not recorded" if receipts is None else "unconfirmed"
        if consistent:
            parent = read(STATE + key)
            source = read(RESULT + key)
            artifact = source.get("artifact") if isinstance(source, dict) else None
            result = artifact.get("digest") if isinstance(artifact, dict) else None
            if (isinstance(result, str) and result and isinstance(parent, dict)
                    and parent.get("input_revision") == expected and parent.get("digest")
                    and receipts[key] == {"input": parent["digest"], "output": result}):
                status = "loaded"
        items.append({"id": key, "input_revision": expected, "result_receipt": status})
    return items


def _dependents(db, key):
    """Do not certify an empty or partial list from damaged dependency evidence."""
    accepted = {name[len(INPUT):-2] for name, in db.execute(
        "SELECT key FROM records WHERE key GLOB ?", (INPUT + "*/1",))}
    consumers = []
    for name, body in db.execute("SELECT key, body FROM records WHERE key GLOB ?", (STATE + "*",)):
        try:
            row = json.loads(body)
        except (TypeError, ValueError):
            return None
        if (not isinstance(row, dict) or row.get("id") != name[len(STATE):]
                or row["id"] not in accepted or type(row.get("sequence")) is not int
                or not isinstance(row.get("depends_on"), list)
                or not all(isinstance(dep, str) for dep in row["depends_on"])
                or not isinstance(row.get("dependency_revisions"), dict)
                or sorted(row["dependency_revisions"]) != sorted(row["depends_on"])):
            return None
        accepted.remove(row["id"])
        if key in row["depends_on"]:
            consumers.append((row["sequence"], row["id"]))
    return None if accepted else [task for _, task in sorted(consumers)]


def _linked_states(row, read):
    """Only project confirmed neighbors. Unreadable context cannot decide the selected task's status."""
    pins = row.get("dependency_revisions", {})
    linked = set(row.get("depends_on", ()))
    if reserved := (row.get("process") or {}).get("protected_for"):
        linked.add(reserved)
    rows = {}
    for key in linked:
        try:
            parent = read(STATE + key)
            if (isinstance(parent, dict) and parent.get("id") == key
                    and isinstance(parent.get("status"), str) and type(parent.get("input_revision")) is int):
                rows[key] = view(parent)
                continue
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            pass
        if key in pins:
            rows[key] = {"input_revision": pins[key], "status": "unconfirmed"}
    return rows


def inspect_batch(state, result=None, *, input_id=None, pin=None, all_results=False, addition=None):
    """Use one committed snapshot, including while a different process owns the kernel."""
    if input_id is not None and (result is not None or all_results or addition is not None):
        raise ValueError("Inspect one accepted input separately")
    root = Path(state).resolve()
    owned(root)
    path = root / "records.sqlite"
    if not path.is_file() or path.is_symlink() or path.stat().st_uid != os.getuid():
        raise ValueError("No owned managed batch journal")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")

        def read(key):
            saved = db.execute("SELECT body FROM records WHERE key=?", (key,)).fetchone()
            return json.loads(saved[0]) if saved else None

        meta = read(BATCH)
        if (not meta or meta["root"] != str(root) or meta["owner"] != os.getuid()
                or read("runtime/managed") != {"host": "batch", "version": 1}):
            raise ValueError("No managed batch at this location")
        if pin is not None and pin != meta["pin"]:
            raise ValueError("Saved batch changed. Use the original inputs and configuration or fresh state.")
        if input_id is not None:
            row = read(STATE + input_id)
            if not isinstance(row, dict) or row.get("id") != input_id:
                raise ValueError("Unknown invocation ID")
            revision = row["input_revision"]
            raw = read(f"{INPUT}{input_id}/{revision}")
            if not raw or digest(canonical(raw)) != row["digest"]:
                raise ValueError("Accepted task is unavailable")
            # Deliberate, owner-only read. Never copy documents, credentials,
            # old drafts or the task itself to a status stream or control log.
            data = {"id": input_id, "input_revision": revision,
                    "control_revision": row.get("control_revision", 1), "task": raw["task"]}
            if row.get("depends_on"):
                receipts = _loaded_results(row, read)
                if (row["status"] in {"queued", "paused", "scheduled"} and not row.get("claimed_at")
                        and not row.get("cancelled") and all(r["result_receipt"] == "not recorded" for r in receipts)):
                    parents = {name: read(STATE + name) for name in row["depends_on"]}
                    if all(isinstance(p, dict) and p.get("id") == name and not p.get("cancelled")
                           and p.get("input_revision") == row["dependency_revisions"][name]
                           and p.get("status") in ("queued", "scheduled", "paused", "claimed", "running",
                                                   "waiting", "blocked", "completed")
                           for name, p in parents.items()):
                        data["dependency_status"] = ("Waiting to load results when this task starts. "
                                                     + _prerequisites(row, parents, False))
                data["prerequisites"] = receipts
            consumers = _dependents(db, input_id)
            if consumers is None:
                data["dependency_warning"] = "Unable to verify which tasks depend on this input."
            elif consumers:
                data["used_by"] = consumers
            return data
        if addition is not None:
            if meta["id"] != addition["batch"] or meta["config"] != addition["config"]:
                raise ValueError("Batch identity or launch configuration changed")
            row = addition["row"]
            prior = read(STATE + row["id"])
            if prior:
                if prior["original"] != digest(canonical(row)):
                    raise ValueError("Invocation ID reused with different input")
                return view(prior)
            return None
        from . import inbox

        if result:
            row = read(STATE + result)
            if row:
                answer = outcome(row, read(RESULT + result), read=read)
                if row["status"] not in TERMINAL:
                    pending = _pending_actions(inbox.status(root, db)["pending"])
                    # Explain live work exactly as the overview does. Only
                    # look up linked states, never their inputs or results.
                    rows = _linked_states(answer, read)
                    rows[result] = answer
                    _usage(db, rows, pending, focus=result)
                    timing = _task_limits(answer["cutoff"], answer.get("stop_sending_at"))
                    return {"status_line": answer["status_line"], "timing": timing, **answer}
                return answer
            for entry in meta["entries"]:
                if entry.get("id") == result:
                    return entry
            raise ValueError("Unknown invocation ID")
        states = [json.loads(body) for body, in db.execute(
            "SELECT body FROM records WHERE key GLOB ?", (STATE + "*",))]
        rows = {}
        for row in sorted(states, key=lambda r: r["sequence"]):
            key = row["id"]
            rows[key] = outcome(row, read(RESULT + key), read=read) if all_results else view(row)
        controls = None if all_results else inbox.status(root, db)
        if controls is not None:
            _usage(db, rows, _pending_actions(controls["pending"]))
        holds = []
        for key, body in db.execute(
                "SELECT key, body FROM records WHERE (key GLOB 'effect/*' OR key GLOB 'mcp/control/*') "
                "AND json_extract(body, '$.state')='uncertain'"):
            value = json.loads(body)
            request = value.get("request") or {}
            kind = request.get("payload", {}).get("kind")
            operation = request.get("operation_id")
            if kind in {"model_query", "agent_job"}:
                action = "Confirm actual termination offline with reconcile CONFIG OP --confirm-stopped --evidence FILE"
            elif operation and (read("mcp/call/" + operation) or {}).get("alias") == "web.search.chatgpt":
                action = "Verify the saved receipt offline with search reconcile CONFIG OP"
            else:
                action = "Requires verified evidence from the original tool"
            process = request.get("scope", {}).get("process_id") or value.get("process_id")
            holds.append({"operation": operation or key, "process": process, "recovery": action})
        return {"batch": meta["id"], "cutoff": meta["cutoff"], "objectives": ordered(meta, rows),
                "controls": controls,
                "holds": holds,
                "queued": sum(row["status"] in {"queued", "waiting", "scheduled"} for row in rows.values()),
                "finished": all(row["status"] in TERMINAL for row in rows.values())}


class Channel:
    """Only this local account can reach the socket in its mode-0700 directory."""

    def __init__(self, records, handle):
        self.records, self.handle = records, handle

    async def __aenter__(self):
        self.directory = tempfile.TemporaryDirectory(prefix="pi-", dir="/tmp")
        try:
            path = Path(self.directory.name) / "control"
            self.server = await asyncio.start_unix_server(self._receive, path, limit=MAX_ROW_BYTES + 4096)
            current = self.records.get(OWNER)
            self.records.compare_and_publish({OWNER: current[0] if current else 0}, {OWNER: {"path": str(path)}})
            return self
        except BaseException:
            self.directory.cleanup()
            raise

    async def __aexit__(self, *_):
        self.server.close()
        await self.server.wait_closed()
        self.directory.cleanup()

    async def _receive(self, reader, writer):
        try:
            request = json.loads(await asyncio.wait_for(reader.readline(), timeout=5))
            result = self.handle(request)
            writer.write(canonical({"result": result}) + b"\n")
        except (OSError, sqlite3.Error):
            writer.write(canonical({"unverified": True}) + b"\n")
        except (KeyError, TypeError, ValueError, RuntimeError) as error:
            writer.write(canonical({"error": str(error) if isinstance(error, OperatorError)
                                    else "Invalid or unavailable batch request"}) + b"\n")
        finally:
            writer.close()


class OperatorError(ValueError):
    """A safe, input-free reason to return to an operator."""


async def command(state, request):
    """Never construct a second coordinator or fall back to an independent launch."""
    from . import inbox

    root = Path(state).resolve()
    addition = request if request.get("action") == "submit" else None
    info = inspect_batch(root, addition=addition)
    if addition and info:
        return info
    if not addition:
        if request.get("batch", info["batch"]) != info["batch"]:
            raise OperatorError("Batch identity changed")
        request = {**request, "batch": info["batch"]}
    control = isinstance(request.get("action"), str) and request["action"] in inbox.ACTIONS
    if control:
        request = inbox.normalize(request)
    connected = False
    try:
        with closing(sqlite3.connect((root / "records.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
            record = db.execute("SELECT body FROM records WHERE key=?", (OWNER,)).fetchone()
            if not record:
                raise FileNotFoundError("No control channel")
            path = Path(json.loads(record[0])["path"])
        owned(path.parent)
        if path.parent.stat().st_mode & 0o077 or not stat.S_ISSOCK(path.lstat().st_mode):
            raise ValueError("Unsafe control channel")
        reader, writer = await asyncio.open_unix_connection(path)
        connected = True
        try:
            writer.write(canonical(request) + b"\n")
            reply = json.loads(await asyncio.wait_for(reader.readline(), timeout=10))
        finally:
            writer.close()
            await writer.wait_closed()
    except (OSError, asyncio.TimeoutError, json.JSONDecodeError) as exc:
        if control and not connected and isinstance(exc, (FileNotFoundError, ConnectionRefusedError)):
            return inbox.enqueue(root, request)
        if control:
            raise inbox.CoordinatorUnavailable(
                "Coordinator unavailable. Inspect control status before retrying with the same request ID."
            ) from None
        raise ValueError("Coordinator unavailable. Inspect the original batch before retrying.") from None
    if "unverified" in reply:
        raise inbox.CoordinatorUnavailable(
            "Could not verify this change. Inspect the original batch before retrying with the same ID."
        )
    if "error" in reply:
        raise OperatorError(reply["error"])
    return reply["result"]
