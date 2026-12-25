"""Rebuildable indexes for settled usage. Unresolved handoffs never enter these indexes."""

from __future__ import annotations

from bisect import bisect_left, bisect_right, insort
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import timedelta, timezone
from math import ceil
from operator import attrgetter
from statistics import median
from typing import NamedTuple

from .contracts import WindowEvidence


class Usage(NamedTuple):
    calls: int = 0
    retries: int = 0
    tokens: int = 0
    cost: int | None = 0
    pending: bool = False

    def charge(self, entry):
        cost = self.cost + entry.cost if self.cost is not None and entry.cost is not None else None
        return Usage(self.calls + 1, self.retries + entry.retry, self.tokens + entry.tokens, cost,
                     self.pending or not entry.finished)


def reset(window, at):
    if window.calendar:
        anchor = window.anchor.astimezone(timezone.utc)
        current = at.astimezone(timezone.utc)
        year, month = current.year, current.month
        # Reuse the original billing day so February cannot shift March's reset.
        day = min(anchor.day, monthrange(year, month)[1])
        boundary = anchor.replace(year=year, month=month, day=day)
        if boundary > current:
            return boundary
        year, month = year + int(month == 12), month % 12 + 1
        return anchor.replace(year=year, month=month, day=min(anchor.day, monthrange(year, month)[1]))
    interval = timedelta(seconds=window.seconds)
    if window.anchor:
        return window.anchor + interval * ((at - window.anchor) // interval + 1)
    return at + interval


class AccountHistory:
    """One physical account. Keep start-time debits separate from finish-time health."""

    def __init__(self):
        self.entries = []
        self.tokens = [0]
        self.recent = defaultdict(list)
        self.overlap = {}
        self.unreported = None
        self.last_finish = None
        self.checked = None
        self.events = []

    def add(self, entry):
        key = entry.finished, entry.operation_id
        self.last_finish = max(self.last_finish or entry.finished, entry.finished)
        if entry.success or entry.fault in ("rate_limit", "connection", "service_unavailable", "model_unavailable"):
            order = attrgetter("finished", "operation_id")
            if self.events and key < order(self.events[-1]):
                self.checked = None
                insort(self.events, entry, key=order)
            else:
                self.events.append(entry)
            if entry.success and not entry.unsubmitted and not entry.breach and entry.at < entry.finished:
                insort(self.recent[entry.binding], (*key, (entry.finished - entry.at).total_seconds()))
        if entry.unsubmitted:
            return
        # Different nodes can finish in either order. Only the suffix
        # following a late completion needs its prefix sums adjusted.
        if not self.entries or self.entries[-1].at <= entry.at:
            self.entries.append(entry)
            self.tokens.append(self.tokens[-1] + entry.tokens)
        else:
            i = bisect_right(self.entries, entry.at, key=attrgetter("at"))
            self.entries.insert(i, entry)
            self.tokens.insert(i + 1, self.tokens[i] + entry.tokens)
            for j in range(i + 2, len(self.tokens)):
                self.tokens[j] += entry.tokens
        if not entry.reported_tokens:
            self.unreported = max(self.unreported or entry.at, entry.at)
        for shape, (window, _, _) in tuple(self.overlap.items()):
            if entry.finished <= window.observed_at:
                del self.overlap[shape]

    def health(self, limits):
        """Fold new outcomes in settlement order, restarting on a late earlier receipt."""
        rule = limits.failures_before_probe, limits.probe_delay_seconds
        if self.checked and self.checked[0] == rule:
            _, start, failures, probe_after, cooldown = self.checked
        else:
            start, failures, probe_after, cooldown = 0, 0, None, None
        waits = [cooldown] if cooldown else []
        for entry in self.events[start:]:
            if entry.success:
                # A late success already in flight is not a recovery probe.
                if probe_after is None or entry.at >= probe_after:
                    failures, probe_after = 0, None
                continue
            retry_at = entry.finished + timedelta(milliseconds=entry.retry_ms)
            if entry.retry_ms:
                waits.append((retry_at, "provider retry delay"))
            failures += 1
            if failures >= limits.failures_before_probe:
                delay = timedelta(seconds=limits.probe_delay_seconds)
                probe_after = max(entry.finished + delay, retry_at)
                waits.append((entry.finished + delay, "provider cooldown"))
        self.checked = rule, len(self.events), failures, probe_after, max(waits, default=None)
        if limits.cooldown_until:
            waits.append((limits.cooldown_until, "provider cooldown"))
        return failures, max(waits, default=None)

    def service(self, binding, at):
        samples = self.recent[binding]
        end = bisect_right(samples, at, key=lambda item: item[0])
        times = sorted(seconds for finished, _, seconds in samples[max(0, end - 15):end]
                       if (at - finished).total_seconds() < 86400)
        typical = median(times) if len(times) >= 3 else None
        busy = times[ceil(0.75 * len(times)) - 1] if len(times) >= 4 else typical
        return typical, busy, len(times)

    def boundary(self, window, at):
        """Number of confirmed charges whose window has expired by at."""
        if not window.anchor:
            return bisect_right(self.entries, at - timedelta(seconds=window.seconds), key=attrgetter("at"))
        return bisect_right(self.entries, at, key=lambda a: reset(window, a.at))

    def external(self, window, revision=0):
        """Provider totals include overlapping reported calls, never unresolved holds."""
        if not window.used:
            return 0
        shape = window.seconds, window.anchor, window.unit
        cached = self.overlap.get(shape)
        if cached is None or cached[0] != window or cached[1] != revision:
            tokens = window.unit == "tokens"
            start = self.boundary(window, window.observed_at)
            stop = bisect_right(self.entries, window.observed_at, key=attrgetter("at"))
            # A call granted under this observation cannot be part of its
            # total, even if both handoff and settlement share its clock tick.
            included = sum(a.tokens if tokens else 1 for a in self.entries[start:stop]
                           if a.success and a.finished <= window.observed_at and (not tokens or a.reported_tokens)
                           and (a.at < window.observed_at or a.observation_revision < revision))
            cached = self.overlap[shape] = (window, revision, max(0, window.used - included))
        return cached[2]


class History:
    """One writer appends confirmed receipts. A reopen rebuilds from the durable ledger."""

    def __init__(self):
        self.accounts = defaultdict(AccountHistory)
        self.objective = {}
        self.background = Usage()
        self.tokens = self.spend = 0
        self.unknown = Counter()
        self.breaches = set()

    def add(self, entry):
        self.tokens += entry.tokens
        self.spend += entry.cost or 0
        self.accounts[entry.account].add(entry)
        key = entry.objective_id
        self.objective[key] = self.objective.get(key, Usage()).charge(entry)
        if entry.background:
            self.background = self.background.charge(entry)
        if entry.unknown and not entry.unsubmitted:
            self.unknown[entry.account] += 1
        if entry.breach:
            self.breaches.add(entry.account)


class Balance:
    """Merge the settled prefix with live claims and an optional inclusive account total."""

    def __init__(self, account, active, window, at, revision=0):
        self.account = account
        self.window = window
        self.token_unit = window.unit == "tokens"
        self.total = account.tokens[-1] if self.token_unit else len(account.entries)
        self.expiry = reset(window, at) if window.anchor else None
        self.extra = [(reset(window, a.at), a.tokens if self.token_unit else 1)
                      for a in active if not a.unsubmitted and reset(window, a.at) > at]
        self.unsettled = bool(self.extra)
        if account.last_finish and account.last_finish > at:
            # A coordinator clock may have moved behind retained receipts.
            self.unsettled |= any(a.finished > at and reset(window, a.at) > at for a in account.entries)
        self.estimated = bool(not self.expiry and self.token_unit and (
            account.unreported and reset(window, account.unreported) > at
            or any(not a.reported_tokens and not a.unsubmitted and reset(window, a.at) > at for a in active)))
        if window.used and reset(window, window.observed_at) > at:
            external = account.external(window, revision)
            if external:
                self.extra.append((reset(window, window.observed_at), external))
                self.estimated = True
        self.expired = self._expired(at)
        self.used = self.total - self.expired + sum(units for _, units in self.extra)

    def _expired(self, at):
        i = self.account.boundary(self.window, at)
        return self.account.tokens[i] if self.token_unit else i

    def _end(self, units):
        # units is a one-based charge or token offset in the whole history.
        i = bisect_left(self.account.tokens, units) if self.token_unit else units
        return reset(self.window, self.account.entries[i - 1].at)

    def evidence(self, protected):
        first, expiring = None, 0
        if not self.expiry and not self.unsettled:
            if self.total > self.expired:
                first = self._end(self.expired + 1)
                expiring = self._expired(first) - self.expired
            for end, units in self.extra:
                if units > 0 and (first is None or end < first):
                    first, expiring = end, units
                elif end == first:
                    expiring += units
        return WindowEvidence(protected, first, expiring, self.estimated)

    def fit(self, at, amount, protected, earlier=()):
        """Find the first expiry that admits amount, including projected earlier calls."""
        if amount + protected > self.window.limit:
            return None
        extra = self.extra.copy()
        for entry in earlier:
            end = reset(self.window, entry.at)
            if end > at:
                extra.append((end, entry.tokens if self.token_unit else 1))
        needed = self.total + sum(units for _, units in extra) + amount + protected - self.window.limit
        cursor = at
        for end, units in sorted(extra):
            if needed <= self.expired:
                return cursor
            if needed <= self.total:
                fit = self._end(needed)
                if fit <= end:
                    return max(cursor, fit)
            cursor = max(cursor, end)
            needed -= units
        return max(cursor, self._end(needed)) if needed > self.expired else cursor
