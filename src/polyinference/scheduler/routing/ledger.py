"""Recover admission debits by physical attempt and project OS termination evidence."""

from __future__ import annotations

from collections import ChainMap, Counter, UserDict, defaultdict
from math import ceil
from operator import attrgetter
from typing import NamedTuple

from pydantic import AwareDatetime, Field

from ...contracts import Wire
from ...primitives import canonical, digest
from .contracts import Budget, RouteRequest, WindowEvidence
from .history import AccountHistory, Balance, History, Usage
from .history import reset as reset


class Attempt(Wire):
    operation_id: str
    process_id: str
    objective_id: str
    background: bool
    binding: str
    pool: str
    account: str
    at: AwareDatetime
    tokens: int
    verified: bool
    cost: int | None
    rate: float | None
    retry: bool = False
    unknown: bool = False
    finished: AwareDatetime | None = None
    fault: str | None = None
    retry_ms: int = 0
    breach: bool = False
    reported_tokens: bool = False
    success: bool = False
    unsubmitted: bool = False
    observation_revision: int = 0
    intent_digest: str | None = None
    output_limit: int | None = None
    # Derived on each replay from the settled OS receipt. Never include
    # these observations in a new handoff or its authority fingerprint.
    submission_confirmed: bool = Field(default=False, exclude=True)
    output_cutoff: bool = Field(default=False, exclude=True)

    def observe(self, result):
        if (not result or result["execution_termination"] == "unknown"
                or result["effects"] == "unknown" or result["state"] == "uncertain"):
            return self
        provider = result["extensions"].get("polyinference/provider-error", {})
        attempted = result["extensions"].get("polyinference/attempted-backend", {})
        incomplete = result["extensions"].get("polyinference/incomplete-generation", {})
        used = next((measure["value"] for measure in result["usage"]
                     if measure["metric"] == "tokens" and measure["provenance"] == "provider_reported"), None)
        update = {
            "finished": result["finished_at"],
            "success": result["state"] == "succeeded",
            "submission_confirmed": bool(result.get("actual_backend") or attempted.get("submitted") is True),
            "output_cutoff": incomplete.get("category") == "output_limit",
            "fault": provider.get("category"),
            "retry_ms": max(0, provider.get("retry_after_ms") or 0),
        }
        if provider.get("submitted") is False:
            update.update(unsubmitted=True, tokens=0, cost=0)
        elif used is not None and used >= 0:
            update.update(tokens=ceil(used), reported_tokens=True, breach=self.verified and used > self.tokens,
                          cost=ceil(used * self.rate) if self.rate is not None else None)
        return Attempt.model_validate({**self.model_dump(), **update})


class Estimate(NamedTuple):
    """An identity-free cost for a route. Only a fresh grant gets an owner."""

    tokens: int
    cost: int | None
    rate: float | None
    verified: bool
    unknown: bool
    retry: bool

    def grant(self, req, node, at, operation_id=""):
        return Attempt(
            operation_id=operation_id, process_id=req.process_id, objective_id=req.objective_id,
            background=req.background, binding=node.name, account=node.account, pool=node.pool, at=at,
            tokens=self.tokens, cost=self.cost, rate=self.rate, verified=self.verified, unknown=self.unknown,
            retry=self.retry, observation_revision=node.observation_revision,
        )


def budget_block(budget: Budget, charges: Usage | None, next_attempt: Estimate):
    if charges is None:
        charges = Usage()
    for limit, amount, consumed, reason, settleable in (
        (budget.max_calls, 1, charges.calls, "call limit", False),
        (budget.max_retries, next_attempt.retry, charges.retries, "retry limit", False),
        (budget.max_tokens, next_attempt.tokens, charges.tokens, "token limit", True),
        (budget.max_microusd, next_attempt.cost, charges.cost, "estimated spend limit", True),
    ):
        if limit is None:
            continue
        if reason == "token limit" and not next_attempt.verified:
            return "reject", "no verified full-attempt token bound"
        if amount is None or consumed is None:
            return "reject", "unknown price"
        if amount + consumed > limit:
            if settleable and amount <= limit and charges.pending:
                return "wait", reason + " pending usage"
            return "reject", reason
    return None


def allowance(window, account, at, amount, protected, with_evidence=False):
    """Return remaining, earliest fit, expiry preference and optional debit evidence."""
    if amount > window.limit:
        return (0, None, 0, WindowEvidence(protected)) if with_evidence else (0, None, 0)
    if isinstance(account, Balance):
        balance = account
    else:
        # One-off calculations without a retained journal.
        settled, active = AccountHistory(), []
        for entry in account:
            if entry.finished:
                settled.add(entry)
            else:
                active.append(entry)
        balance = Balance(settled, active, window, at)
    remaining = window.limit - protected - balance.used
    wake = at if remaining >= amount else balance.fit(at, amount, protected)
    surplus = max(remaining, 0) / (balance.expiry - at).total_seconds() if balance.expiry else 0
    result = remaining, wake, surplus
    return (*result, balance.evidence(protected)) if with_evidence else result


class Capacity:
    """Overlay unsettled handoffs and provisional claims on confirmed receipts."""

    def __init__(self, entries, at, *, history=None):
        self.at = at
        if history is None:
            history, active = History(), []
            for entry in entries:
                if entry.finished:
                    history.add(entry)
                else:
                    active.append(entry)
            entries = active
        self._history = history
        self._active = defaultdict(list)
        self.objective = ChainMap({}, history.objective)
        self.background = history.background
        self.run_tokens = history.tokens
        self.run_spend = history.spend
        self.pools = Counter()
        self.accounts = Counter()
        self.unknown = history.unknown.copy()
        self.breaches = history.breaches.copy()
        self._windows = {}
        self._balances = {}
        self._health = {}
        self._durations = {}
        self.forecasts = {}
        for entry in entries:
            self.run_tokens += entry.tokens
            self.run_spend += entry.cost or 0
            self._active[entry.account].append(entry)
            key = entry.objective_id
            self.objective[key] = self.objective.get(key, Usage()).charge(entry)
            if entry.background:
                self.background = self.background.charge(entry)
            if entry.unknown and not entry.unsubmitted:
                self.unknown[entry.account] += 1
            if entry.breach:
                self.breaches.add(entry.account)
            self.pools[entry.pool] += 1
            self.accounts[entry.account] += 1

    def service(self, node):
        if node.name not in self._durations:
            self._durations[node.name] = self._history.accounts[node.account].service(node.name, self.at)
        return self._durations[node.name]

    def active(self):
        for entries in self._active.values():
            yield from entries

    def _balance(self, name, window, revision):
        key = name, window, revision
        if key not in self._balances:
            self._balances[key] = Balance(self._history.accounts[name], self._active[name], window, self.at, revision)
        return self._balances[key]

    def allowance(self, name, window, amount, protected, *, with_evidence=False, revision=0):
        key = name, window, revision, amount, protected
        if key not in self._windows:
            balance = self._balance(name, window, revision)
            self._windows[key] = allowance(window, balance, self.at, amount, protected, True)
        result = self._windows[key]
        return result if with_evidence else result[:3]

    def projected_fit(self, name, window, at, amount, protected, earlier, *, revision=0):
        return self._balance(name, window, revision).fit(at, amount, protected, earlier)

    def health(self, name, limits):
        if name not in self._health:
            self._health[name] = self._history.accounts[name].health(limits)
        return self._health[name]


class _Attempts(UserDict):
    """Keep the durable audit order and index only new confirmed settlements."""

    def __init__(self):
        super().__init__()
        self.unsettled = set()
        self._history = None

    def __setitem__(self, key, value):
        prior = self.data.get(key)
        if prior and prior.finished:
            self._history = None
        self.data[key] = value
        if value.finished:
            self.unsettled.discard(key)
            if self._history is not None:
                self._history.add(value)
        else:
            self.unsettled.add(key)

    def __delitem__(self, key):
        del self.data[key]
        self.unsettled.discard(key)
        self._history = None

    def history(self):
        if self._history is None:
            rebuilt = History()
            confirmed = (entry for entry in self.data.values() if entry.finished)
            for entry in sorted(confirmed, key=attrgetter("at")):
                rebuilt.add(entry)
            self._history = rebuilt
        return self._history


class Ledger:
    """Single coordinator owns writes. Journal rows survive interrupted handoffs."""

    PREFIX = "scheduler/routing/"

    def __init__(self, records):
        self.records = records
        self.pending = {}
        self.attempts = _Attempts()
        if records is not None:
            for _, _, body in records.scan(self.PREFIX + "attempt/"):
                entry = Attempt.model_validate(body)
                self.attempts[entry.operation_id] = entry

    def restore(self, nodes):
        """Rebuild confirmed usage during coordinator startup, before accepting new work."""
        if not self.attempts:
            return
        self.refresh()
        # Compact the set after checking every record from a previous run.
        self.attempts.unsettled = set(self.attempts.unsettled)
        history = self.attempts.history()
        for node in nodes:
            account = history.accounts[node.account]
            account.health(node.limits)
            for window in node.limits.windows:
                account.external(window, node.observation_revision)

    def refresh(self):
        if self.records is not None and self.attempts.unsettled:
            for operation in tuple(self.attempts.unsettled):
                entry = self.attempts[operation]
                index = self.records.get("inference-attempt-index/" + operation)
                key = index[1]["record_ref"] if index else "effect/" + operation
                receipt = self.records.get(key)
                if receipt:
                    self.attempts[operation] = entry.observe(receipt[1].get("result"))

    def snapshot(self):
        self.refresh()
        return (*self.attempts.values(), *self.pending.values())

    def usage(self, at, *, exclude=None):
        """Refresh all unconfirmed operations. An attempt replaces its own provisional claim."""
        self.refresh()
        active = [self.attempts[op] for op in self.attempts.unsettled]
        active.extend(entry for pid, entry in self.pending.items() if pid != exclude)
        return Capacity(active, at, history=self.attempts.history())

    def capacity(self, at):
        """Include provisional claims and any additional usage known to the OS."""
        capacity = self.usage(at)
        if self.records is not None:
            # Native preparation can hold a kernel allocation before handoff.
            # It overlaps the provisional claim, so don't add the totals.
            tokens = self.records.get("budget/run")
            spend = self.records.get("spend/run")
            if tokens:
                capacity.run_tokens = max(capacity.run_tokens, tokens[1]["reserved_or_used"])
            if spend:
                capacity.run_spend = max(capacity.run_spend, spend[1]["estimated_microusd"])
        return capacity

    def authority(self, request: RouteRequest):
        authority = request.model_dump(mode="json", exclude={"priority", "reserve_eligible", "input_tokens"})
        budget = {name: getattr(request, name) for name in Budget.model_fields}
        return {
            self.PREFIX + "objective/" + request.objective_id: {**budget, "background": request.background},
            self.PREFIX + "authority/" + request.process_id: {"authority": digest(canonical(authority))},
        }

    def pin(self, request: RouteRequest, binding):
        original = self.binding(request)
        if original and original != binding:
            raise ValueError("Cannot change the registered process binding")
        immutable = self.authority(request)
        missing = {}
        for key, value in immutable.items():
            saved = self.records.get(key)
            if not saved:
                missing[key] = value
            elif saved[1] != value:
                raise ValueError("Cannot change retained routing authority")
        if missing:
            # Standalone hosts can use this guard without a pre-dispatch journal.
            self.records.compare_and_publish({}, {}, missing)

    def binding(self, request):
        if self.records is not None:
            pin = self.records.get(self.PREFIX + "pin/" + request.process_id)
            if pin:
                return pin[1]["binding"]
            # Process registration durably pins the physical route before
            # admission. A restart in the gap before first send must honor it.
            status = self.records.get("process-status/" + request.process_id)
            if status:
                return status[1]["binding_ref"]
        return None

    def debit(self, attempt):
        key = self.PREFIX + "attempt/" + attempt.operation_id
        pin = self.PREFIX + "pin/" + attempt.process_id
        self.records.compare_and_publish({key: 0}, {key: attempt.model_dump(mode="json")},
                                         {pin: {"binding": attempt.binding}})
        self.attempts[attempt.operation_id] = attempt
        self.pending.pop(attempt.process_id, None)
