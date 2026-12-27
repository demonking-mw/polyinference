"""Calendar series in the user's time zone, with explicit missed-run handling."""

from __future__ import annotations

import calendar
from bisect import bisect_left, bisect_right
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


def parse_time(value):
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


def eligible_seconds(wait, at):
    """Time earned by a ready chat head or process outside pause intervals."""
    since = parse_time(wait["since"])
    return wait["credit"] + (max(0, (at - since).total_seconds()) if since else 0)


def wait_end(row, at):
    """An unsent turn can't keep earning wait after its window closes offline."""
    limit = parse_time(row.get("cutoff"))
    stop = parse_time((row.get("scheduling") or {}).get("stop_sending_at"))
    return min(t for t in (at, limit, stop) if t)


class Schedule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    priority: Literal["auto", "low", "mid", "high", "top"] = "auto"
    included_occurrence: int | None = Field(default=None, ge=1, le=2**53 - 1, strict=True)
    release_at: AwareDatetime | None = None
    target_at: AwareDatetime | None = None
    stop_sending_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None
    repeat: Literal["daily", "weekdays", "weekly", "monthly", "first_monday", "interval"] | None = None
    interval_minutes: int | None = Field(default=None, ge=1, le=1440, strict=True)
    timezone: str | None = None
    count: int | None = Field(default=None, ge=2, le=366, strict=True)
    until_cancelled: bool | None = Field(default=None, strict=True)

    @field_validator("release_at", "target_at", "stop_sending_at", "expires_at", mode="before")
    @classmethod
    def timestamp(cls, value):
        if value is None or isinstance(value, datetime) or isinstance(value, str) and "T" in value:
            return value
        raise ValueError("Use a date and time with a timezone")

    @model_validator(mode="after")
    def validate_schedule(self):
        for stamp in (self.release_at, self.target_at, self.stop_sending_at, self.expires_at):
            if stamp and stamp.year > 9950:
                raise ValueError("Schedule is too far in the future")
            if stamp and stamp.year == 1:
                try:
                    stamp.astimezone(timezone.utc)
                except OverflowError:
                    raise ValueError("Schedule is outside the UTC calendar") from None
        if (self.repeat == "interval") != (self.interval_minutes is not None):
            raise ValueError("Custom intervals require a whole number of minutes from 1 to 1440")
        if self.repeat:
            if not self.timezone or not self.release_at or bool(self.count) == bool(self.until_cancelled):
                raise ValueError("Repeats need a start, time zone and either a count or Until cancelled")
            try:
                zone = ZoneInfo(self.timezone)
            except (ValueError, ZoneInfoNotFoundError):
                raise ValueError("Unknown time zone") from None
            try:
                start = self.release_at.astimezone(zone)
            except OverflowError:
                raise ValueError("Start is outside the local calendar") from None
            if self.repeat == "weekdays" and start.weekday() > 4:
                raise ValueError("Choose a weekday as the first occurrence")
            if self.repeat == "first_monday" and (start.day > 7 or start.weekday() != 0):
                raise ValueError("Choose the first Monday of a month as the first occurrence")
        elif self.count is not None or self.timezone or self.until_cancelled:
            raise ValueError("Set a repeat interval before choosing an end or zone")
        for end in (self.stop_sending_at, self.expires_at):
            if end and self.release_at and end <= self.release_at:
                raise ValueError("The sending and expiry limits must be after the start")
        if self.target_at and self.release_at and self.target_at < self.release_at:
            raise ValueError("Desired finish cannot precede start")
        if self.expires_at and any(t and t > self.expires_at for t in (self.stop_sending_at, self.target_at)):
            raise ValueError("Finish target and sending limit cannot exceed expiry")
        return self

    def initial(self, id, sequence):
        data = {k: v.astimezone(timezone.utc).isoformat() if isinstance(v, datetime) else v
                for k, v in self.model_dump(exclude_none=True).items()}
        return {**data, "revision": 1, "top_order": sequence, "background": self.priority == "low",
                "series_priority": self.priority,
                "remaining": None if self.until_cancelled else (self.count or 1) - 1,
                "series": id, "series_revision": 1, "anchor": data.get("release_at"),
                "occurrence": 1, "paused": False, "cancelled": False, "activated": False}


def _calendar_day(current: date, anchor: datetime, repeat: str, steps: int) -> date:
    if repeat in {"monthly", "first_monday"}:
        year, month = divmod(current.year * 12 + current.month - 1 + steps, 12)
        month += 1
        if repeat == "first_monday":
            day = 1 + (-calendar.weekday(year, month, 1)) % 7
        else:
            day = min(anchor.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)
    if repeat == "weekdays":
        # A skipped Friday can leave the previous release on a Saturday.
        if current.weekday() >= 5:
            current += timedelta(days=7 - current.weekday())
            steps -= 1
        steps += 2 * ((current.weekday() + steps) // 5)
    elif repeat == "weekly":
        steps *= 7
    return current + timedelta(days=steps)


def _release(day: date, anchor: datetime) -> datetime:
    # Choose the first occurrence of an ambiguous wall time. A skipped spring
    # time advances by the clock gap without shifting subsequent occurrences.
    local = datetime.combine(day, anchor.time(), tzinfo=anchor.tzinfo).replace(fold=0)
    return local.astimezone(timezone.utc)


def series_preview(settings, *, expiry=None):
    """Project later windows with the same calendar and limits used on recovery."""
    if not settings.get("repeat"):
        return {}
    result = {"occurrence": settings["occurrence"]}
    following = advance(settings)
    if following:
        result["next_release_at"] = following["release_at"]
        if expiry:
            result["next_expires_at"] = expiry(following).isoformat()
        if following["remaining"] is not None:
            last = catch_up(following, datetime.max.replace(tzinfo=timezone.utc))
            result["last_release_at"] = last["release_at"]
            if expiry:
                result["last_expires_at"] = expiry(last).isoformat()
    return result


def next_release(settings):
    """Intervals measure elapsed time. Other schedules retain the original wall time."""
    if settings["repeat"] == "interval":
        return parse_time(settings["release_at"]) + timedelta(minutes=settings["interval_minutes"])
    zone = ZoneInfo(settings["timezone"])
    anchor = parse_time(settings["anchor"]).astimezone(zone)
    current = parse_time(settings["release_at"]).astimezone(zone).date()
    return _release(_calendar_day(current, anchor, settings["repeat"], 1), anchor)


def has_successor(settings):
    if not settings.get("repeat"):
        return False
    remaining = settings.get("remaining")
    return remaining > 0 if remaining is not None else settings.get("until_cancelled") is True


TIMING_FIELDS = ("release_at", "target_at", "stop_sending_at", "expires_at", "repeat", "timezone",
                 "interval_minutes", "count", "until_cancelled")


def revised_timing(schedule, target):
    """Replace only calendar values. Counts in the editor include the first affected run."""
    values = schedule.initial(target["series"], 0)
    if values.get("count"):
        values["count"] += target["occurrence"] - 1
    elif target.get("repeat") and not schedule.repeat:
        # Once ends an existing series at this run. Keep its occurrence
        # identity so a link to a skipped run can never select this answer.
        values.update(count=target["occurrence"], repeat=target["repeat"], timezone=target["timezone"],
                      interval_minutes=target.get("interval_minutes"))
    if all(values.get(k) == target.get(k) for k in ("release_at", "repeat", "timezone")):
        # A February 28 run can still belong to a January 31 template.
        values["anchor"] = target["anchor"]
    return {key: values.get(key) for key in (*TIMING_FIELDS, "anchor", "remaining")}


def advance(settings):
    """Advance a recurring template exactly once, shifting relative limits together."""
    if not has_successor(settings):
        return None
    following = _shift(settings, next_release(settings), 1)
    following.pop("schedule_edits", None)
    if pending := following.pop("pending_schedule", None):
        following.update(pending)
    return following


def _shift(settings, release, steps):
    offset = release - parse_time(settings["release_at"])
    remaining = settings["remaining"]
    data = dict(settings, occurrence=settings["occurrence"] + steps,
                remaining=None if remaining is None else remaining - steps,
                priority=settings.get("series_priority", settings["priority"]),
                activated=False, cancelled=False, paused=False, revision=1, missed=0)
    data.pop("admission_wait", None)
    data.pop("step_waits", None)
    data.pop("send_clock", None)
    data.pop("expiry_clock", None)
    for key in ("release_at", "target_at", "expires_at", "stop_sending_at"):
        if settings.get(key):
            data[key] = (parse_time(settings[key]) + offset).isoformat()
    return data


@lru_cache(maxsize=4096)
def _skipped_ends(zone: ZoneInfo, year: int, monthly: bool) -> tuple[date, ...]:
    """Share the rare end-of-day clock gaps across all wall times in this zone."""
    gaps = []
    folded = time.max.replace(fold=1)
    for month in range(1, 13):
        last = calendar.monthrange(year, month)[1]
        for number in range(last if monthly else 1, last + 1):
            day = date(year, month, number)
            # In a gap, fold=0 uses the earlier (smaller) UTC offset.
            if zone.utcoffset(datetime.combine(day, time.max)) < zone.utcoffset(datetime.combine(day, folded)):
                gaps.append(day)
    return tuple(gaps)


def _jump(current, anchor, repeat, remaining, at):
    def day(index):
        return _calendar_day(current, anchor, repeat, index)

    def release(index):
        return _release(day(index), anchor)

    # Most active hosts have nothing to coalesce. For a backlog, search UTC
    # instants so a repeated hour can't cause a second activation.
    if release(1) > at:
        return 0, None
    if remaining is None:
        # No wall rule has more than one occurrence per local date. Bound
        # the search by the elapsed calendar span, allowing for UTC offsets.
        days = (at.date() - current).days + 2
        if repeat in {"monthly", "first_monday"}:
            remaining = 1 + (at.year - current.year) * 12 + at.month - current.month
        elif repeat == "weekly":
            remaining = max(1, days // 7)
        elif repeat == "weekdays":
            remaining = days * 5 // 7 + 2
        else:
            remaining = days
    steps = remaining
    candidate = release(steps)
    if candidate > at:
        steps = 1 + bisect_right(range(2, remaining), at, key=release)
        candidate = release(steps)
    # Advancing starts from the previous *realized* date. A clock gap across
    # midnight can change it (including a whole missing date in Pacific/Apia).
    # Stop there and rebase. Monthly rules only depend on the realized month.
    if steps > 1 and repeat != "first_monday" and (repeat != "monthly" or anchor.day >= 28):
        last = day(steps)
        for year in range(current.year, last.year + 1):
            for gap in _skipped_ends(anchor.tzinfo, year, repeat == "monthly"):
                if current < gap < last:
                    steps = 1 + bisect_left(range(1, steps), gap, key=day)
                    return steps, release(steps)
    return steps, candidate


def catch_up(settings, at):
    """Coalesce missed intervals to one latest due occurrence. Never replay a backlog."""
    remaining = settings["remaining"]
    if not has_successor(settings):
        return settings
    release = parse_time(settings["release_at"])
    if release > at:
        return settings
    if pending := settings.get("pending_schedule"):
        # A dependent may have pinned this planned turn. Never use the old
        # cadence beyond it, including when downtime spans the first edit.
        if parse_time(pending["release_at"]) > at:
            return settings
        result = catch_up(advance(settings), at)
        result["missed"] = settings.get("missed", 0) + result["occurrence"] - settings["occurrence"]
        for key in ("paused", "priority", "revision", "schedule_edits"):
            if key in settings:
                result[key] = settings[key]
        return result
    if settings["repeat"] == "interval":
        # Receipts store UTC. Integer division keeps a boundary inclusive
        # even after a long outage or across a repeated local hour.
        interval = timedelta(minutes=settings["interval_minutes"])
        missed = (at - release) // interval
        if remaining is not None:
            missed = min(remaining, missed)
        release += interval * missed
    else:
        zone = ZoneInfo(settings["timezone"])
        anchor = parse_time(settings["anchor"]).astimezone(zone)
        missed = 0
        while remaining != 0:
            current = release.astimezone(zone).date()
            steps, later = _jump(current, anchor, settings["repeat"], remaining, at)
            if not steps:
                break
            missed += steps
            if remaining is not None:
                remaining -= steps
            release = later
    if not missed:
        return settings
    result = _shift(settings, release, missed)
    result["missed"] = settings.get("missed", 0) + missed
    # The original receipt still controls this occurrence.
    for key in ("paused", "priority", "revision"):
        result[key] = settings[key]
    return result
