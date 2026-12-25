"""Offline controls for a managed batch. Only the coordinator mutates the OS journal."""

import fcntl
import json
import os
import re
import sqlite3
import stat
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from ...primitives import canonical, now
from ..timing import eligible_seconds, parse_time
from .manifest import priority
from .operator import BATCH, STATE, TERMINAL, OperatorError, owned, view

ACTIONS = {"pause", "resume", "cancel", "set_priority"}
LIMIT = 256
CURSOR = BATCH + "/inbox-cursor"
RECEIPT = BATCH + "/control/"
FILE = "batch-controls.sqlite"


class CoordinatorUnavailable(OperatorError):
    """The live coordinator owns this batch but its channel cannot be reached."""


def normalize(request):
    data = {name: value for name, value in request.items() if value is not None}
    if (set(data) - {"action", "id", "priority", "request_id", "revision", "batch"}
            or not isinstance(data.get("action"), str) or data["action"] not in ACTIONS
            or not isinstance(data.get("batch"), str) or not isinstance(data.get("id"), str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", data["id"])):
        raise OperatorError("Invalid objective control")
    data.setdefault("request_id", uuid.uuid4().hex)
    if not isinstance(data["request_id"], str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", data["request_id"]):
        raise OperatorError("Invalid request ID")
    if "revision" in data and (type(data["revision"]) is not int or data["revision"] < 1):
        raise OperatorError("Invalid control revision")
    if data["action"] == "set_priority":
        data["priority"] = priority(data.get("priority"))
    elif "priority" in data:
        raise OperatorError("Only set_priority accepts a priority")
    return data


def _validate(row, request):
    if not row or row["status"] in TERMINAL or row["cancelled"]:
        raise OperatorError("No matching open objective")
    rev = row.get("control_revision", 1)
    if request.get("revision", rev) != rev:
        raise OperatorError(f"Control revision changed to {rev}. Inspect the objective before retrying.")
    return rev


def _response(receipt):
    snapshot = receipt.get("snapshot")
    if snapshot:
        return {"requested": receipt["action"], **snapshot,
                **{k: v for k, v in receipt.items() if k != "snapshot"}}
    return receipt


def _replay(saved, request):
    if any(saved.get(name) != request.get(name) for name in ("batch", "id", "action", "priority", "request_id")) or (
            "revision" in request and request["revision"] != saved["revision"]):
        raise OperatorError("Request ID reused with different control")
    return _response(saved)


def _read(db, key):
    saved = db.execute("SELECT body FROM records WHERE key=?", (key,)).fetchone()
    return json.loads(saved[0]) if saved else None


@contextmanager
def _mail(root, *, write=False):
    path = root / FILE
    if write:
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        os.close(fd)
    statinfo = path.lstat()
    if (not stat.S_ISREG(statinfo.st_mode) or statinfo.st_uid != os.getuid()
            or stat.S_IMODE(statinfo.st_mode) != 0o600 or statinfo.st_nlink != 1):
        raise OperatorError("Unsafe batch inbox")
    with closing(sqlite3.connect(path.as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True, timeout=2)) as db:
        if write:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS requests (seq INTEGER PRIMARY KEY, id TEXT UNIQUE, body TEXT)")
        yield db


def _pending(root, cursor):
    if not (root / FILE).exists() and not (root / FILE).is_symlink():
        if cursor:
            raise OperatorError("Batch inbox history missing")
        return []
    with _mail(root) as db:
        if not cursor and not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='requests'").fetchone():
            return []
        if cursor and not db.execute("SELECT 1 FROM requests WHERE seq=?", (cursor,)).fetchone():
            raise OperatorError("Batch inbox history missing")
        items = [json.loads(body) for body, in db.execute(
            "SELECT body FROM requests WHERE seq>? ORDER BY seq LIMIT ?", (cursor, LIMIT + 1))]
    if len(items) > LIMIT or any(item.get("sequence") != i for i, item in enumerate(items, cursor + 1)):
        raise OperatorError("Invalid batch inbox sequence")
    return items


def status(root, db):
    cursor = (_read(db, CURSOR) or {}).get("sequence", 0)
    recent = [json.loads(body) for body, in db.execute(
        "SELECT body FROM records WHERE key GLOB ? ORDER BY rowid DESC LIMIT ?", (RECEIPT + "*", LIMIT))]
    for item in recent:
        item.pop("snapshot", None)
    return {"pending": _pending(root, cursor), "recent": recent}


def enqueue(root, request):
    """A shared lock can coexist with offline writers but never with the exclusive driver."""
    request = normalize(request)
    owned(root)
    descriptor = os.open(root / "coordinator.lock", os.O_RDONLY | os.O_NOFOLLOW)
    try:
        lock = os.fstat(descriptor)
        if not stat.S_ISREG(lock.st_mode) or lock.st_uid != os.getuid() or lock.st_nlink != 1:
            raise OperatorError("Unsafe coordinator lock")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            raise CoordinatorUnavailable("Coordinator owns this journal. No offline request recorded.") from None
        with closing(sqlite3.connect((root / "records.sqlite").as_uri() + "?mode=ro", uri=True)) as journal:
            meta = _read(journal, BATCH)
            if (_read(journal, "runtime/managed") != {"host": "batch", "version": 1} or not meta
                    or meta["root"] != str(root) or meta["owner"] != os.getuid() or meta["id"] != request["batch"]):
                raise OperatorError("Managed batch identity changed")
            prior = _read(journal, RECEIPT + request["request_id"])
            if prior:
                return _replay(prior, request)
            cursor = (_read(journal, CURSOR) or {}).get("sequence", 0)
            row = _read(journal, STATE + request["id"])
        with _mail(root, write=True) as db, db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT body FROM requests WHERE id=?", (request["request_id"],)).fetchone()
            if prior:
                return _replay(json.loads(prior[0]), request)
            rev = _validate(row, request)
            tail = db.execute("SELECT COALESCE(MAX(seq), 0) FROM requests").fetchone()[0]
            if tail < cursor or tail - cursor >= LIMIT:
                raise OperatorError("Batch inbox unavailable or full")
            receipt = {**request, "revision": rev, "sequence": tail + 1, "disposition": "requested",
                       "requested_at": now().isoformat()}
            db.execute("INSERT INTO requests VALUES (?,?,?)",
                       (tail + 1, request["request_id"], canonical(receipt).decode()))
            return receipt
    finally:
        os.close(descriptor)


def apply(batch, request, *, queued=None):
    """Check the revision and commit one control, immutable decision and optional cursor together."""
    request = normalize(request)
    if request["batch"] != batch.meta["id"]:
        raise OperatorError("Batch identity changed")
    records, key = batch.records, request["id"]
    receipt_key = RECEIPT + request["request_id"]
    if prior := records.get(receipt_key):
        if queued:
            raise OperatorError("Inconsistent batch inbox cursor")
        return _replay(prior[1], request)
    record = STATE + key
    row = batch.rows.get(key)
    expected, writes = {receipt_key: 0}, {}
    receipt = dict(queued or {**request, "requested_at": now().isoformat()})
    if queued:
        current = records.get(CURSOR)
        expected[CURSOR] = current[0] if current else 0
        writes[CURSOR] = {"sequence": queued["sequence"]}
    try:
        revision = _validate(row, request)
        if batch.closed:
            raise OperatorError("Batch closed")
    except OperatorError as exc:
        if not queued:
            raise
        receipt.update(disposition="rejected", reason=str(exc))
    else:
        changes = batch.control_changes(row, request["action"], request.get("priority"))
        updated = {**row, **changes, "control_revision": revision + 1}
        if updated["paused"] != row["paused"]:
            if not row.get("last_progress") and (wait := row.get("admission_wait")):
                at = batch.dispatcher.clock()
                since = None if updated["paused"] else max(at, parse_time(wait["ready_at"])).isoformat()
                updated["admission_wait"] = dict(wait, credit=eligible_seconds(wait, at), since=since)
            for pid, version, wait in batch.dispatcher.pause_clocks(key, updated["paused"]):
                clock = "scheduler/eligibility/" + pid
                expected[clock], writes[clock] = version, wait
        expected[record] = records.get(record)[0]
        writes[record] = updated
        receipt.update(disposition="applied", revision=revision, control_revision=revision + 1)
        if not queued:
            receipt["snapshot"] = view(updated)
    with batch._publication(key):
        records.compare_and_publish(expected, writes, {receipt_key: receipt})
        if record in writes:
            batch.rows[key] = updated
            if not queued:
                job = batch.dispatcher.jobs[key]
                if job.admission_wait:
                    job.admission_wait = updated.get("admission_wait")
                batch.dispatcher.update(key, **changes)
                batch._arrival(key)
    return _response(receipt)


def drain(batch):
    cursor = batch.records.get(CURSOR)
    for item in _pending(Path(batch.meta["root"]), cursor[1]["sequence"] if cursor else 0):
        request = {k: v for k, v in item.items() if k not in {"sequence", "disposition", "requested_at"}}
        apply(batch, request, queued=item)
