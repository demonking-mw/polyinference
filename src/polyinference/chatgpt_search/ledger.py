"""Local owner and exact terminal evidence shared by independent kernels."""

import json
import os
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path

from ..builtin_web_search import PUBLIC_SCHEMA
from ..primitives import canonical, digest
from ..runtime.mcp_deadline import MCPDeadline
from .protocol import prompt

PRE_SEND_ERRORS = frozenset({
    "login_required", "browser_unavailable", "session_request_failed", "no_access_token",
    "models_request_failed", "models_unavailable", "prepare_request_failed",
    "finalize_request_failed", "deadline", "invalid_query",
})


class SearchLedger:
    public_schema = PUBLIC_SCHEMA

    def __init__(self, directory, *, worker=False):
        self.directory = Path(directory).absolute()
        metadata = self.directory.lstat()
        if (self.directory.resolve() != self.directory or not stat.S_ISDIR(metadata.st_mode)
                or metadata.st_uid != os.getuid() or metadata.st_mode & 0o077):
            raise ValueError("ChatGPT Search requires an owned private enrollment directory")
        self.enrollment = json.loads(self.read_private("enrollment.json"))
        if (self.enrollment.get("version") != 1 or self.enrollment.get("mode") not in {"fixture", "browser"}
                or not isinstance(self.enrollment.get("identity"), str) or not self.enrollment["identity"]):
            raise ValueError("Invalid ChatGPT Search enrollment")
        if self.enrollment["mode"] != "fixture":
            from .browser import browser_directory, check_qualified_enrollment

            check_qualified_enrollment(self.enrollment)
            if not worker and self.directory != browser_directory():
                raise ValueError("Live ChatGPT Search requires the canonical private enrollment directory")
        self.principal = "chatgpt-" + digest(canonical(self.enrollment["identity"]))[7:]
        self.path = self.directory / "search.sqlite"
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            self._verify_file(os.fstat(fd))
        finally:
            os.close(fd)
        with self.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS receipts (key TEXT PRIMARY KEY, data TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS owner (slot INTEGER PRIMARY KEY CHECK (slot=1), key TEXT NOT NULL)")

    @staticmethod
    def _verify_file(metadata):
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
            raise ValueError("ChatGPT Search enrollment files must be private")

    def read_private(self, filename):
        with os.fdopen(os.open(self.directory / filename, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
            self._verify_file(os.fstat(stream.fileno()))
            return stream.read(256 * 1024 + 1)

    @contextmanager
    def connection(self, *, write=False):
        db = sqlite3.connect(self.path, timeout=0.1, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if write:
                db.execute("COMMIT")
        finally:
            db.close()

    @staticmethod
    def _get(db, key):
        saved = db.execute("SELECT data FROM receipts WHERE key = ?", (key,)).fetchone()
        return json.loads(saved[0]) if saved else None

    @staticmethod
    def _put(db, key, entry):
        db.execute("INSERT OR REPLACE INTO receipts VALUES (?, ?)", (key, canonical(entry).decode()))

    def available(self):
        with self.connection() as db:
            return db.execute("SELECT 1 FROM owner").fetchone() is None

    @staticmethod
    def validate_arguments(arguments):
        prompt(arguments["query"])

    def disconnected(self):
        return (self.directory / "disconnected").exists()

    def disconnect(self):
        with self.connection(write=True):
            fd = os.open(self.directory / "disconnected", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.close(fd)

    def claim(self, broker, row, arguments):
        key = row["external_write_key"]
        message_digest = digest(prompt(arguments["query"]).encode())
        with self.connection(write=True) as db:
            if self.disconnected() or db.execute("SELECT 1 FROM owner").fetchone() or self._get(db, key):
                return False
            self._put(db, key, {
                "namespace": broker.namespace, "coordinator": broker.generation,
                "operation": row["operation_id"], "intent": row["intent_fingerprint"],
                "owner_generation": row["owner_generation"], **MCPDeadline.load(row).fields(),
                "principal": row["principal"], "message_digest": message_digest,
                "argument_digest": digest(canonical(arguments)), "state": "prepared",
            })
            db.execute("INSERT INTO owner VALUES (1, ?)", (key,))
        return True

    def release(self, row):
        key = row["external_write_key"]
        with self.connection(write=True) as db:
            entry = self._get(db, key)
            if entry and entry["state"] == "prepared":
                db.execute("DELETE FROM owner WHERE key = ?", (key,))
                db.execute("DELETE FROM receipts WHERE key = ?", (key,))

    def settled(self, row):
        key = row["external_write_key"]
        with self.connection(write=True) as db:
            entry = self._get(db, key)
            if (entry and self._matches(entry, row) and
                    (entry.get("outcome") or (
                        entry["state"] == "prepared" and row["execution_termination"] == "not_started"
                    ))):
                db.execute("DELETE FROM owner WHERE key = ?", (key,))

    def recover(self, broker):
        with self.connection() as db:
            owner = db.execute("SELECT key FROM owner").fetchone()
            if not owner:
                return
            entry = self._get(db, owner[0])
        if entry["namespace"] != broker.namespace or entry["coordinator"] == broker.generation:
            return
        saved = broker.records.get("mcp/call/" + entry["operation"])
        if not saved or saved[1]["external_write_key"] != owner[0]:
            return
        row = saved[1]
        if not row.get("sent_at"):
            self.release(row)
        elif row["state"] not in {"dispatch_intent", "queued", "uncertain"}:
            self.settled(row)

    @staticmethod
    def _matches(entry, row):
        return (entry["operation"] == row["operation_id"] and entry["intent"] == row["intent_fingerprint"]
                and entry["principal"] == row["principal"] and entry["owner_generation"] == row["owner_generation"])

    def peer_entry(self, key, arguments):
        with self.connection() as db:
            entry = self._get(db, key)
            if not entry or entry["argument_digest"] != digest(canonical(arguments)):
                raise ValueError("Unknown or changed search dispatch")
            return entry

    def _owned_preparation(self, db, key, expected):
        entry = self._get(db, key)
        if (not entry or entry != expected or entry["state"] != "prepared"
                or entry["principal"] != self.principal
                or db.execute("SELECT key FROM owner").fetchone() != (key,)):
            raise ValueError("Search lost its prepared account owner")
        return entry

    def begin_send(self, key, expected):
        with self.connection(write=True) as db:
            entry = self._owned_preparation(db, key, expected)
            if self.disconnected() or not MCPDeadline.load(entry).remaining():
                return False
            self._put(db, key, {**entry, "state": "send_intent"})
            return True

    @staticmethod
    def _empty_result(code):
        return {"ok": False, "session_status": None, "access_token_source": None,
                "models_status": None, "model": None, "prepare_status": None,
                "finalize_status": None, "proof_token_present": False,
                "chat_requirements_token_present": False, "post_status": None,
                "stream_event_count": 0, "after_detail_status": None,
                "posted_user_found": False, "assistant_tail_text": "",
                "conversation_id": None, "code": code}

    def fail_prepared(self, key, expected, code, details=None):
        """Compete with begin_send under the same write lock. Never infer a stop from an exception."""
        result = self._empty_result(code if isinstance(code, str) and code in PRE_SEND_ERRORS else "browser_unavailable")
        if details:
            for field in ("session_status", "models_status", "prepare_status", "finalize_status"):
                status = details.get(field)
                if type(status) is int and 100 <= status <= 599:
                    result[field] = status
        with self.connection(write=True) as db:
            entry = self._owned_preparation(db, key, expected)
            return self._record_terminal(db, key, entry, result)

    def terminal(self, key, *, proof):
        with self.connection(write=True) as db:
            entry = self._get(db, key)
            if entry.get("outcome"):
                return entry["outcome"]
            if (entry["state"] != "send_intent" or proof.get("post_status") != 200
                    or proof.get("after_detail_status") != 200 or proof.get("posted_user_found") is not True):
                raise ValueError("Possible Send without matching read-back is unresolved")
            return self._record_terminal(db, key, entry, {**proof, "ok": True, "code": None})

    def _record_terminal(self, db, key, entry, result):
        receipt = digest(canonical([key, entry["intent"], result]))[7:]
        outcome = {**result, "receipt_id": receipt}
        proof = ({"conversation_id": result["conversation_id"], "posted_user_found": True}
                 if result["ok"] else None)
        self._put(db, key, {**entry, "state": "terminal", "outcome": outcome, "proof": proof})
        return outcome

    @staticmethod
    def validate_result(payload):
        answer = payload["structured"]["answer"]
        if payload != {"text": [], "structured": {"answer": answer}} or not isinstance(answer, str) or not answer:
            raise ValueError("Invalid normalized search evidence")

    def _verdict(self, row, expected=None):
        key = row["external_write_key"]
        with self.connection() as db:
            entry = self._get(db, key)
        if not entry or not self._matches(entry, row) or not entry.get("outcome"):
            return None
        outcome = entry["outcome"]
        if expected is not None and outcome != expected:
            return None
        result = None
        if outcome["ok"] and outcome["assistant_tail_text"]:
            result = {"text": [], "structured": {"answer": outcome["assistant_tail_text"]}}
            self.validate_result(result)
        effects = "known" if outcome["posted_user_found"] else "none"
        return {"effects": effects, "result": result, "remote_ref": outcome["receipt_id"],
                "failure_code": outcome["code"]}

    def verify_reply(self, row, payload):
        if payload["text"]:
            return None
        return self._verdict(row, payload["structured"])

    def verify_evidence(self, row, evidence):
        if evidence == {"lookup": "local_terminal_receipt"}:
            # A worker can die before writing its failure receipt. Fence it
            # atomically before certifying that it can never submit this turn.
            if row["state"] == "uncertain":
                key = row["external_write_key"]
                with self.connection() as db:
                    entry = self._get(db, key)
                if entry and entry["state"] == "prepared" and self._matches(entry, row):
                    try:
                        self.fail_prepared(key, entry, "browser_unavailable")
                    except ValueError:
                        # Another worker won the transition. Only a terminal receipt can settle it.
                        pass
            return self._verdict(row)
