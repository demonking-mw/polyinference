"""Single-writer chat acceptance ledger. The runtime journal owns effects."""

import json
import os
import sqlite3
from uuid import uuid4

from .primitives import canonical


class WorkspaceRequestError(ValueError):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code


class WorkspaceStore:
    def __init__(self, root, timeout):
        path = root / "workspace-v2.sqlite"
        fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        self.db = sqlite3.connect(path, timeout=timeout)
        try:
            self.db.execute("PRAGMA foreign_keys = ON")
            self.db.execute("PRAGMA journal_mode = WAL")
            self.db.execute("PRAGMA synchronous = FULL")
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise ValueError("Unsupported workspace schema")
            self.db.executescript("""
                BEGIN;
                CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS submissions (
                    id TEXT PRIMARY KEY,
                    fingerprint TEXT NOT NULL,
                    acknowledgement BLOB,
                    sequence INTEGER UNIQUE,
                    steer BLOB
                );
                CREATE TABLE IF NOT EXISTS turns (
                    id TEXT PRIMARY KEY REFERENCES submissions(id),
                    body BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS completions (
                    identity TEXT PRIMARY KEY,
                    invocation_id TEXT NOT NULL REFERENCES turns(id)
                );
                CREATE INDEX IF NOT EXISTS completions_invocation ON completions(invocation_id);
                PRAGMA user_version = 1;
                COMMIT;
            """)
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO metadata VALUES ('root', ?)", (str(root.resolve()),))
                self.db.execute("INSERT OR IGNORE INTO metadata VALUES ('id', ?)", (uuid4().hex,))
                if self.metadata("root") != str(root.resolve()):
                    raise ValueError("Workspace database belongs to a different state directory")
            self.root_id = self.metadata("id")
        except BaseException:
            self.db.close()
            raise

    def metadata(self, key):
        row = self.db.execute("SELECT value FROM metadata WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def submission(self, message_id):
        return self.db.execute(
            "SELECT fingerprint, acknowledgement FROM submissions WHERE id = ?", (message_id,)
        ).fetchone()

    def sequence(self):
        return self.db.execute("SELECT COALESCE(MAX(sequence), 0) + 1 FROM submissions").fetchone()[0]

    def accept(self, row, acknowledgement, *, steer=False):
        self.publish([], [(row, acknowledgement)], steer=steer)

    def publish(self, updates, arrivals=(), *, steer=False):
        """Commit related transitions and any new receipts at one durable boundary."""
        with self.db:
            for row in updates:
                self._write_turn(row)
            for row, acknowledgement in arrivals:
                self.db.execute("INSERT INTO submissions VALUES (?, ?, ?, ?, ?)", (
                    row["id"], row["fingerprint"], canonical(acknowledgement), row["sequence"],
                    canonical(row) if steer else None,
                ))
                if not steer:
                    self._write_turn(row)

    def _write_turn(self, row):
        self.db.execute("INSERT INTO turns VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET body = excluded.body",
                        (row["id"], canonical(row)))

    def save(self, row):
        with self.db:
            self._write_turn(row)

    def close_unaccepted(self, message_id, fingerprint):
        with self.db:
            self.db.execute("INSERT INTO submissions (id, fingerprint) VALUES (?, ?)", (message_id, fingerprint))

    def turns(self):
        return [json.loads(row[0]) for row in self.db.execute(
            "SELECT body FROM turns JOIN submissions USING(id) ORDER BY sequence")]

    def pending_steers(self):
        return [json.loads(row[0]) for row in self.db.execute(
            "SELECT steer FROM submissions WHERE steer IS NOT NULL ORDER BY sequence")
                if json.loads(row[0])["delivery"] == "pending"]

    def finish_steer(self, row, delivery):
        with self.db:
            self.db.execute("UPDATE submissions SET steer = ? WHERE id = ?",
                            (canonical({**row, "delivery": delivery}), row["id"]))
            if delivery == "queued":
                self._write_turn(row)

    def steer_history(self, chat_id):
        for (body,) in self.db.execute("SELECT steer FROM submissions WHERE steer IS NOT NULL ORDER BY sequence"):
            row = json.loads(body)
            if row["chat_id"] == chat_id:
                yield {key: row[key] for key in ("id", "text", "delivery", "target_invocation_id", "created_at")}

    def project(self, completions, watermark):
        affected = set()
        with self.db:
            for identity, invocation_id in completions:
                cursor = self.db.execute("INSERT OR IGNORE INTO completions VALUES (?, ?)", (identity, invocation_id))
                if cursor.rowcount:
                    affected.add(invocation_id)
            results = {invocation_id: self.db.execute(
                "SELECT COUNT(*) FROM completions WHERE invocation_id = ?", (invocation_id,)
            ).fetchone()[0] for invocation_id in affected}
            self.db.execute("INSERT OR REPLACE INTO metadata VALUES ('progress_watermark', ?)", (str(watermark),))
        return results

    def counts(self):
        return dict(self.db.execute("SELECT invocation_id, COUNT(*) FROM completions GROUP BY invocation_id"))
