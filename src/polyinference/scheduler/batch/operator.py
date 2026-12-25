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
    if row["status"] not in TERMINAL:
        data["age_seconds"] = max(0, (now() - datetime.fromisoformat(row["accepted_at"])).total_seconds())
        data["actions"] = [] if row["cancelled"] else [
            "resume" if row["paused"] else "pause", "cancel", "set_priority"]
        if not row.get("process"):
            if not row.get("last_progress") and (wait := row.get("admission_wait")):
                data["eligible_seconds"] = round(eligible_seconds(wait, now()), 3)
            data["next_event"] = min(end for end in (
                row["release_at"] if row.get("blocker") == "scheduled" else None,
                row["cutoff"], row["stop_sending_at"] if row["variant"] != "host" else None,
            ) if end)
            data.setdefault("sent", None if row.get("claimed_at") else False)
    # Live SDK responses must not share mutable prerequisites, budgets or
    # process state with an accepted objective.
    return deepcopy(data)


def outcome(row, result=None):
    if row["status"] not in TERMINAL:
        return view(row)
    return {"id": row["id"], "status": row["status"], "variant": row["variant"],
            "input_revision": row["input_revision"], **(result or {}),
            **({"error": row["error"]} if row.get("error") else {})}


def ordered(meta, rows):
    return [entry if "status" in entry else rows[entry["id"]] for entry in meta["entries"]] + [
        row for key, row in rows.items() if key not in meta["initial_ids"]]


class _Snapshot:
    """Read the same journal revision for budget observations and objective state."""

    def __init__(self, db):
        self.db = db

    get = Records.get
    scan = Records.scan


def _usage(db, rows):
    attempts = Ledger(_Snapshot(db)).snapshot()
    stats = {}
    for attempt in attempts:
        # A handoff may be newer than the last saved process snapshot.
        # Only a confirmed success establishes submission on its own.
        row = rows.get(attempt.objective_id)
        if row:
            state = row.get("process") or row
            if attempt.success:
                state["sent"] = True
            elif not attempt.unsubmitted and state.get("sent") is False:
                state["sent"] = None
        group = stats.setdefault(attempt.objective_id, {
            "attempts": 0, "retries": 0, "in_flight": 0, "failed": 0, "accounted_tokens": 0,
            "estimated_microusd": 0})
        group["attempts"] += 1
        group["retries"] += int(attempt.retry)
        group["in_flight"] += int(not attempt.finished)
        group["failed"] += int(bool(attempt.finished) and not attempt.success)
        group["accounted_tokens"] += attempt.tokens
        if attempt.cost is None:
            group["estimated_microusd"] = None
        elif group["estimated_microusd"] is not None:
            group["estimated_microusd"] += attempt.cost
    for key, group in stats.items():
        if key in rows:
            rows[key]["inference"] = group


def inspect_batch(state, result=None, *, pin=None, all_results=False, addition=None):
    """Use one committed snapshot, including while a different process owns the kernel."""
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
        if result:
            row = read(STATE + result)
            if row:
                return outcome(row, read(RESULT + result))
            for entry in meta["entries"]:
                if entry.get("id") == result:
                    return entry
            raise ValueError("Unknown invocation ID")
        states = [json.loads(body) for body, in db.execute(
            "SELECT body FROM records WHERE key GLOB ?", (STATE + "*",))]
        rows = {}
        for row in sorted(states, key=lambda r: r["sequence"]):
            key = row["id"]
            rows[key] = outcome(row, read(RESULT + key)) if all_results else view(row)
        if not all_results:
            _usage(db, rows)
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
        from . import inbox

        return {"batch": meta["id"], "cutoff": meta["cutoff"], "objectives": ordered(meta, rows),
                "controls": inbox.status(root, db) if not all_results else None,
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
