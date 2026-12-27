"""Pinned placement constraints, provider declarations and public, content-free previews."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, model_validator

from ...contracts import Identifier, Wire
from ...system_settings import Endpoint

Count = Annotated[int, Field(strict=True, ge=0)]
Positive = Annotated[int, Field(strict=True, gt=0)]
Billing = Literal["local", "subscription", "metered"]
Location = Literal["local", "cloud"]
Classification = Literal["public", "project", "restricted"]
Effort = Literal["none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"]
State = Literal["run", "wait", "reject", "expired"]


class Budget(Wire):
    max_calls: Count | None = None
    max_retries: Count | None = None
    max_tokens: Count | None = None
    max_microusd: Count | None = None


class Window(Wire):
    """A rolling allowance, anchored fixed interval or UTC billing month."""

    seconds: Positive | None = Field(default=None, le=315_576_000, exclude_if=lambda v: v is None)
    calendar: Literal["month"] | None = Field(default=None, exclude_if=lambda v: v is None)
    limit: Positive
    unit: Literal["requests", "tokens"] = "requests"
    anchor: AwareDatetime | None = None
    used: Count = 0
    observed_at: AwareDatetime | None = None
    reserve: Count = 0

    @model_validator(mode="after")
    def check_usage(self):
        if (self.seconds is None) == (self.calendar is None):
            raise ValueError("Choose exactly one of seconds or calendar")
        if self.calendar and self.anchor is None:
            raise ValueError("A calendar month requires a billing anchor")
        if self.reserve > self.limit:
            raise ValueError("Window reservation cannot exceed the limit")
        if self.used and self.observed_at is None:
            raise ValueError("Existing usage requires an observation timestamp")
        return self


class SharedCap(Wire):
    key: Identifier
    seconds: Positive = Field(le=315_576_000)
    max_calls: Count | None = None
    max_tokens: Count | None = None
    max_microusd: Count | None = None

    @model_validator(mode="after")
    def require_cap(self):
        if self.max_calls is self.max_tokens is self.max_microusd is None:
            raise ValueError("Specify at least one shared account cap")
        return self


class Account(Wire):
    shared_cap: SharedCap | None = Field(default=None, exclude_if=lambda v: v is None)
    codex_plan: bool = Field(default=False, strict=True, exclude_if=lambda v: not v)
    max_inflight: Positive | None = None
    windows: tuple[Window, ...] = ()
    cooldown_until: AwareDatetime | None = None
    verified: bool = Field(default=True, strict=True)
    known_until: AwareDatetime | None = None
    available: bool = Field(default=True, strict=True)
    unknown_allowance: Count = 0
    failures_before_probe: Positive = 3
    probe_delay_seconds: Positive = 60


class Observation(Wire):
    """Trusted, timestamped account totals in the original window order."""

    observed_at: AwareDatetime
    known_until: AwareDatetime
    evidence_ref: Identifier
    used: tuple[Count, ...]
    limits: tuple[Positive, ...] | None = None
    max_inflight: Positive | None = None
    cooldown_until: AwareDatetime | None = None
    available: bool = Field(default=True, strict=True)


class Route(Wire):
    """Trusted host declarations. Models in one bracket have equal fidelity."""

    endpoint: Endpoint | None = None
    account: Identifier | None = None
    pool: Identifier | None = None
    billing: Billing | None = None
    bracket: Count = 1
    roles: tuple[Identifier, ...] = ()
    phases: tuple[Identifier, ...] = ()
    tools: tuple[Identifier, ...] = ()
    modalities: tuple[Identifier, ...] = ("text",)
    formats: tuple[Identifier, ...] = ("text", "json")
    sessions: tuple[Identifier, ...] = ()
    maximum_classification: Classification = "project"
    context_tokens: Positive | None = None
    output_tokens: Positive | None = None
    output_sizes: tuple[Positive, ...] = ()
    verified_total_tokens: Positive | None = None
    verification_ref: Identifier | None = None
    estimated_seconds: float = Field(default=1, gt=0, le=315_576_000)
    tokens_per_second: float | None = Field(default=None, ge=0.000001)

    @model_validator(mode="after")
    def require_evidence(self):
        if bool(self.verified_total_tokens) != bool(self.verification_ref):
            raise ValueError("A verified full-attempt token bound requires its pinned verification reference")
        if self.output_sizes != tuple(sorted(set(self.output_sizes))):
            raise ValueError("List provider-supported output sizes in increasing order")
        return self


class RouteRequest(Budget):
    process_id: Identifier
    objective_id: Identifier
    role: Identifier
    phase: Identifier
    binding: Identifier | None = None
    bindings: tuple[Identifier, ...] = ()
    models: tuple[Identifier, ...] = ()
    bracket: Count | None = None
    locations: tuple[Location, ...] = ()
    classification: Classification = "project"
    tools: tuple[Identifier, ...] = ()
    modalities: tuple[Identifier, ...] = ("text",)
    output_format: Identifier = "text"
    session: Identifier | None = None
    priority: int = Field(default=2, ge=1, le=4, strict=True)
    scheduled: bool = Field(default=False, strict=True)
    reserve_eligible: bool = Field(default=True, strict=True)
    background: bool = Field(default=False, strict=True)
    input_tokens: Count = 0
    # Local, content-free preparation results. Exclude estimates from the
    # durable authorization. The kernel independently measures each attempt.
    prepared_inputs: tuple[tuple[Identifier, Count | None], ...] = Field(default=(), exclude=True, repr=False)
    output_tokens: Positive | None = None
    effort: Effort | None = None
    start: AwareDatetime | None = None
    target: AwareDatetime | None = None
    cutoff: AwareDatetime | None = None
    expires: AwareDatetime | None = None
    allow_metered: bool = Field(default=True, strict=True)

    @property
    def reserve_allowed(self):
        return self.scheduled and self.reserve_eligible and self.priority >= 3


@dataclass(frozen=True)
class WindowEvidence:
    """The protection and first rolling debit expiry in a single allowance calculation."""

    protected: int
    next_expiry: datetime | None = None
    expiring: int = 0
    estimated: bool = False


class Candidate(Wire):
    plan_windows: tuple[tuple[int, float, AwareDatetime], ...] = Field(default=(), exclude_if=lambda v: not v)
    plan_observed: AwareDatetime | None = Field(default=None, exclude_if=lambda v: v is None)
    binding: str
    model: str
    location: Location | None
    billing: Billing
    bracket: int
    state: State
    reason: str
    wake_at: AwareDatetime | None = None
    estimated_microusd: int | None
    estimated_seconds: float
    recent_median_seconds: float | None = None
    recent_p75_seconds: float | None = None
    duration_samples: int = 0
    effort: Effort | None
    output_tokens: int | None
    verified_total_tokens: int | None
    active: int
    capacity: int
    account_active: int
    account_capacity: int | None
    quota_known: bool
    remaining: tuple[int, ...] = ()
    # Preserve the same immutable policy and clock as remaining. Only the
    # monitoring projection selects public fields from this local evidence.
    evaluated_at: AwareDatetime | None = Field(default=None, exclude=True, repr=False)
    limits: Account | None = Field(default=None, exclude=True, repr=False)
    window_evidence: tuple[WindowEvidence, ...] = Field(default=(), exclude=True, repr=False)


class Decision(Wire):
    state: State
    reason: str
    binding: str | None = None
    role_alias: str | None = None
    wake_at: AwareDatetime | None = None
    candidates: tuple[Candidate, ...]
    reserve_allowed: bool
    priority: int
    start: AwareDatetime | None
    target: AwareDatetime | None
    cutoff: AwareDatetime | None
    expires: AwareDatetime | None
    recheck: str = "Credentials, provider client, OS grants, actual input, quotas and budget at dispatch"
