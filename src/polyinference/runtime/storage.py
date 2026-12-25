from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from ..contracts import ArtifactRef
from ..os_config import DEFAULT_TUNING, STORAGE_POLICY
from ..ports import RecordConflict
from ..primitives import canonical, digest


class Conflict(RecordConflict):
    pass


class Records:
    """Short transactions; immutable objects and CAS pointers share a commit."""

    def __init__(self, path: Path, *, tuning=None, coordinator=False, observer=False):
        self.coordinator = coordinator
        self.tuning = tuning or DEFAULT_TUNING
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, isolation_level=None, timeout=self.tuning.sqlite_timeout_seconds)
        self.db.execute("PRAGMA journal_mode=" + STORAGE_POLICY["journal_mode"])
        self.db.execute("PRAGMA synchronous=" + STORAGE_POLICY["synchronous"])
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS records (key TEXT PRIMARY KEY, revision INTEGER, body TEXT)"
        )
        self.pending_owner = coordinator and bool(self.get("runtime/managed"))
        # Legacy operator commands open the store directly, without a kernel.
        if observer:
            self.db.execute("PRAGMA query_only=ON")
        elif not coordinator and self.get("runtime/managed"):
            self.db.close()
            raise ValueError("Use the managed host for this journal")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS events (sequence INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT)"
        )
        retained = self.get("runtime/os-tuning")
        if tuning is None and retained:
            from ..os_config import OSTuning
            self.tuning = OSTuning.model_validate(retained[1])
            self.db.execute("PRAGMA busy_timeout=" + str(int(self.tuning.sqlite_timeout_seconds * 1000)))
        self.changed = asyncio.Event()

    @contextmanager
    def transaction(self):
        if self.db.in_transaction:
            # Synchronous bootstrap operations can share one durable commit.
            # Preserve the all-or-nothing guarantee of each nested CAS as well.
            self.db.execute("SAVEPOINT record_update")
            try:
                yield
            except BaseException:
                self.db.execute("ROLLBACK TO record_update")
                raise
            finally:
                self.db.execute("RELEASE record_update")
            return
        self.db.execute("BEGIN IMMEDIATE")
        try:
            # A legacy operator may have opened the handle just before a
            # coordinator acquired this fresh journal. Recheck under writer lock.
            if self.pending_owner or (not self.coordinator and self.get("runtime/managed")):
                raise ValueError("Use the managed host for this journal")
            yield
            self.db.execute("COMMIT")
        except BaseException:
            # A failed COMMIT may leave the transaction open. Otherwise a
            # later settlement can succeed as a savepoint and never commit.
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def get(self, key):
        row = self.db.execute("SELECT revision,body FROM records WHERE key=?", (key,)).fetchone()
        return (row[0], json.loads(row[1])) if row else None

    def scan(self, prefix):
        return [
            (key, rev, json.loads(body))
            for key, rev, body in self.db.execute(
                "SELECT key,revision,body FROM records WHERE key>=? AND key<? ORDER BY key",
                (prefix, prefix + chr(0x10FFFF)),
            )
        ]

    def compare_and_publish(self, expected, updates, immutable=None):
        if set(updates) - set(expected):
            raise ValueError("Mutable pointers require expected versions")
        with self.transaction():
            for key, version in expected.items():
                current = self.get(key)
                if (current[0] if current else 0) != version:
                    raise Conflict(f"Version conflict: {key}")
            for key, body in (immutable or {}).items():
                current = self.get(key)
                if current and canonical(current[1]) != canonical(body):
                    raise Conflict(f"Immutable identity reused: {key}")
                if not current:
                    self.db.execute("INSERT INTO records VALUES (?,1,?)", (key, canonical(body).decode()))
            for key, body in updates.items():
                self.db.execute(
                    "INSERT OR REPLACE INTO records VALUES (?,?,?)",
                    (key, expected[key] + 1, canonical(body).decode()),
                )
            changes = {
                key: {"revision": expected[key] + 1, "state": body.get("state", body.get("status")), "value": body}
                for key, body in updates.items()
            }
            if changes or immutable:
                self.db.execute(
                    "INSERT INTO events(body) VALUES (?)",
                    (canonical({
                        "at": datetime.now(timezone.utc).isoformat(),
                        "changes": changes,
                        "immutable": list(immutable or {}),
                        "immutable_values": immutable or {},
                    }).decode(),),
                )
                if self.tuning.journal_retention_events is not None:
                    self.db.execute(
                        "DELETE FROM events WHERE sequence <= (SELECT MAX(sequence)-? FROM events)",
                        (self.tuning.journal_retention_events,),
                    )
        self.changed.set()

    def events(self, after=0, limit=None):
        limit = self.tuning.events_page_size if limit is None else limit
        return [
            {"sequence": seq, **json.loads(body)}
            for seq, body in self.db.execute(
                "SELECT sequence,body FROM events WHERE sequence>? ORDER BY sequence LIMIT ?",
                (after, min(max(limit, 1), self.tuning.events_page_max)),
            )
        ]

    def put_once(self, key, body):
        if self.pending_owner or (self.coordinator and key.startswith("runtime/capability/")):
            # Bootstrap may validate an already pinned capability before it
            # knows the caller's journal mode. It must not advance the stream.
            retained = self.get(key)
            if retained and canonical(retained[1]) == canonical(body):
                return
        self.compare_and_publish({}, {}, {key: body})


class Artifacts:
    def __init__(self, root: Path, max_bytes: int):
        self.root, self.max_bytes = root, max_bytes
        root.mkdir(parents=True, exist_ok=True)

    def put(self, data, scope, media_type="application/json", *, classification="project"):
        hash_value = digest(data)
        path = self.root / hash_value[7:]
        if not path.exists():
            total = sum(p.stat().st_size for p in self.root.iterdir() if p.is_file())
            if total + len(data) > self.max_bytes:
                raise RuntimeError("Artifact storage budget exhausted")
            temporary = path.with_suffix(".partial")
            with temporary.open("wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(path)
        return ArtifactRef(
            artifact_id=hash_value,
            digest=hash_value,
            media_type=media_type,
            size_bytes=len(data),
            classification=classification,
            scope=scope,
        )

    def read(self, ref):
        if ref.artifact_id != ref.digest:
            raise ValueError("Unknown artifact namespace")
        content = (self.root / ref.digest[7:]).read_bytes()
        if digest(content) != ref.digest or len(content) != ref.size_bytes:
            raise ValueError("Corrupt artifact")
        return content

    def read_chunk(self, ref, offset, length):
        if ref.artifact_id != ref.digest:
            raise ValueError("Unknown artifact namespace")
        content = bytearray()
        verify = hashlib.sha256()
        size = 0
        with (self.root / ref.digest[7:]).open("rb") as stream:
            while chunk := stream.read(65536):
                verify.update(chunk)
                if size < offset + length and size + len(chunk) > offset:
                    content.extend(chunk[max(0, offset - size):offset + length - size])
                size += len(chunk)
        if verify.hexdigest() != ref.digest[7:] or size != ref.size_bytes:
            raise ValueError("Corrupt artifact")
        return bytes(content)
