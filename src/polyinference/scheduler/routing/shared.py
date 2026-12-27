"""Conservative cross-workspace reservations for a single machine and user."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ...primitives import canonical, digest


def shared_limit(policy, estimate, at, *, debit=False, hold=None, release=False):
    """Charge before handoff, including retries. Never release on an uncertain outcome.

    One fixed epoch-aligned period per key. A crash between the two ledgers
    may waste allowance for the rest of that period, but cannot grant it twice.
    A short pre-dispatch hold is advisory. Only a new atomic debit can
    authorize a physical handoff, even after the hold expires.
    """
    if not policy:
        return None
    if policy.max_tokens is not None and not estimate.verified:
        return "reject", "shared token cap requires a verified bound", None
    if policy.max_microusd is not None and (
            estimate.cost is None or estimate.rate is None or estimate.rate > 0 and not estimate.verified):
        return "reject", "shared spend cap requires a verified price bound", None
    charge = (1, estimate.tokens if policy.max_tokens is not None else 0,
              estimate.cost if policy.max_microusd is not None else 0)
    caps = (policy.max_calls, policy.max_tokens, policy.max_microusd)
    if any(cap is not None and cost > cap for cost, cap in zip(charge, caps)):
        return "reject", "attempt exceeds shared account cap", None
    period = int(at.timestamp()) // policy.seconds
    reset = datetime.fromtimestamp((period + 1) * policy.seconds, timezone.utc)
    identity = digest(canonical(policy))
    write = debit or hold is not None
    try:
        root = Path.home() / ".local" / "state" / "polyinference" / "account-caps"
        if write:
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
        elif not root.exists() and not root.is_symlink():
            return None
        if root.is_symlink() or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
            return "reject", "shared account directory must be private", None
        path = root / (digest(canonical(policy.key))[7:] + ".sqlite")
        if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_uid != os.getuid())):
            return "reject", "shared account ledger must be an owned file", None
        if not write and not path.exists():
            return None
        # Qualification must stay side-effect free. Claim and debit both
        # serialize with other coordinators without keeping a lock over I/O.
        uri = path.as_uri() + ("?mode=rwc" if write else "?mode=ro")
        # Several simultaneous first sends can each need a durable journal
        # flush. Give the writer one bounded retry interval. A projection
        # never waits behind a writer, even when comparing many candidates.
        with closing(sqlite3.connect(uri, uri=True, timeout=0.25 if write else 0)) as db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            if write:
                db.execute("CREATE TABLE IF NOT EXISTS usage "
                           "(policy TEXT, period INTEGER PRIMARY KEY, calls INTEGER, tokens INTEGER, spend INTEGER)")
                db.execute("CREATE TABLE IF NOT EXISTS holds "
                           "(id TEXT PRIMARY KEY, policy TEXT, period INTEGER, expires REAL, "
                           "calls INTEGER, tokens INTEGER, spend INTEGER)")
                if release:
                    # Expiry or cancellation can return a provisional hold,
                    # never a pre-transport debit.
                    db.execute("DELETE FROM holds WHERE id=? AND policy=?", (hold, identity))
                    db.commit()
                    return None
                db.execute("DELETE FROM holds WHERE expires<=? OR period<?", (at.timestamp(), period))
            elif not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='usage'").fetchone():
                # A first writer may still be creating its ledger. It and
                # any subsequent sender must acquire the same write lock.
                return None
            row = db.execute("SELECT policy, period, calls, tokens, spend FROM usage "
                             "ORDER BY period DESC LIMIT 1").fetchone()
            if row and any(type(v) is not int or v < 0 for v in row[1:]):
                return "reject", "invalid shared account ledger", None
            if row and (row[0] != identity or row[1] > period):
                return "reject", "shared account policy or clock mismatch", None
            used = row[2:] if row and row[1] == period else (0, 0, 0)
            total = tuple(cost + prev for cost, prev in zip(charge, used))
            if any(cap is not None and amount > cap for amount, cap in zip(total, caps)):
                return "wait", "shared account cap", reset
            # Older ledgers can be previewed before their first new write.
            if write or db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='holds'").fetchone():
                reserved = total
                for key, signature, epoch, *amounts in db.execute(
                        "SELECT id,policy,period,calls,tokens,spend FROM holds WHERE expires>? AND period>=?",
                        (at.timestamp(), period)):
                    if signature != identity or epoch != period:
                        return "reject", "shared account policy or clock mismatch", None
                    if any(type(v) is not int or v < 0 for v in amounts):
                        return "reject", "invalid shared account ledger", None
                    if key != hold:
                        reserved = tuple(a + b for a, b in zip(reserved, amounts))
                if any(cap is not None and amount > cap for amount, cap in zip(reserved, caps)):
                    return "wait", "shared account reservation", min(reset, at + timedelta(milliseconds=250))
            if debit:
                if hold is not None:
                    db.execute("DELETE FROM holds WHERE id=?", (hold,))
                if row and row[1] < period:
                    db.execute("DELETE FROM usage WHERE period < ?", (period,))
                db.execute("INSERT OR REPLACE INTO usage VALUES (?,?,?,?,?)", (identity, period, *total))
            elif hold is not None:
                expiry = min(reset, at + timedelta(seconds=30))
                db.execute("INSERT INTO holds VALUES (?,?,?,?,?,?,?)",
                           (hold, identity, period, expiry.timestamp(), *charge))
            if write:
                db.commit()
    except (OSError, OverflowError, sqlite3.Error):
        return "wait", "shared account ledger unavailable", at + timedelta(milliseconds=250)
    return None
