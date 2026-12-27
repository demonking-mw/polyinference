"""Wall-time recurrence stays stable across calendar and DST boundaries."""

from datetime import datetime, timedelta, timezone

import pytest

from polyinference.scheduler import timing
from polyinference.scheduler.timing import Schedule, advance, catch_up


def series(date, repeat="daily", count=5):
    return Schedule(release_at=date, repeat=repeat, timezone="America/Toronto", count=count).initial("a", 1)


@pytest.mark.parametrize(("date", "repeat", "expected"), [
    ("2027-01-31T10:00:00-05:00", "monthly", ["2027-02-28T15:00:00+00:00", "2027-03-31T14:00:00+00:00"]),
    ("2027-01-04T07:00:00-05:00", "first_monday", ["2027-02-01T12:00:00+00:00", "2027-03-01T12:00:00+00:00"]),
    ("2027-03-12T09:00:00-05:00", "weekdays", ["2027-03-15T13:00:00+00:00", "2027-03-16T13:00:00+00:00"]),
    ("2027-03-13T02:30:00-05:00", "daily", ["2027-03-14T07:30:00+00:00", "2027-03-15T06:30:00+00:00"]),
    ("2027-11-06T01:30:00-04:00", "daily", ["2027-11-07T05:30:00+00:00", "2027-11-08T06:30:00+00:00"]),
    ("2027-11-01T10:00:00-04:00", "weekly", ["2027-11-08T15:00:00+00:00", "2027-11-15T15:00:00+00:00"]),
])
def test_recurrence_preserves_local_time(date, repeat, expected):
    s = series(date, repeat, 3)
    for day in expected:
        s = advance(s)
        assert s["release_at"] == day
    assert advance(s) is None


def test_changing_end_choice_preserves_month_end_anchor():
    january = series("2027-01-31T10:00:00-05:00", "monthly", 3)
    february = advance(january)
    edit = Schedule(release_at=february["release_at"], repeat="monthly", timezone="America/Toronto",
                    until_cancelled=True)
    february.update(timing.revised_timing(edit, february))
    march = advance(february)
    assert march["release_at"] == "2027-03-31T14:00:00+00:00" and march["remaining"] is None


def test_offline_catch_up_does_not_replay_individual_missed_turns():
    s = series("2026-01-01T10:00:00-05:00")
    s = catch_up(s, datetime.fromisoformat("2026-01-03T15:00:00+00:00"))
    assert s["occurrence"] == 3 and s["remaining"] == 2 and s["missed"] == 2
    s = catch_up(s, datetime.fromisoformat("2027-01-01T15:00:00+00:00"))
    assert s["occurrence"] == 5 and s["remaining"] == 0 and s["missed"] == 4


@pytest.mark.parametrize(("start", "zone", "repeat"), [
    ("0001-01-01T00:00:00+00:00", "UTC", "daily"),
    ("9950-10-31T23:59:59-05:00", "America/Toronto", "monthly"),
    ("2024-01-31T19:00:00+05:45", "Asia/Kathmandu", "monthly"),
    ("2024-02-29T09:30:00-05:00", "America/Toronto", "weekdays"),
    ("2024-01-01T02:30:00+00:00", "Europe/London", "first_monday"),
    ("2027-03-13T02:30:00-05:00", "America/Toronto", "daily"),
    ("2027-11-06T01:30:00-04:00", "America/Toronto", "daily"),
    ("2027-11-07T01:30:00-05:00", "America/Toronto", "weekly"),
    ("2027-09-26T02:15:00+10:30", "Australia/Lord_Howe", "weekly"),
    ("2011-12-29T10:00:00-10:00", "Pacific/Apia", "daily"),
    ("2011-12-29T10:00:00-10:00", "Pacific/Apia", "weekdays"),
    ("2011-12-23T10:00:00-10:00", "Pacific/Apia", "weekly"),
    ("1994-10-31T18:00:00-10:00", "Pacific/Kiritimati", "monthly"),
    ("2009-06-18T23:30:00+06:00", "Asia/Dhaka", "daily"),
])
def test_catch_up_matches_advancing_each_release(start, zone, repeat):
    release = datetime.fromisoformat(start)
    original = Schedule(
        release_at=release, repeat=repeat, count=366, timezone=zone, priority="low",
        target_at=release + timedelta(hours=2, microseconds=1),
        stop_sending_at=release + timedelta(minutes=30),
        expires_at=release + timedelta(hours=30),
    ).initial("template", 12)
    original.update(priority="top", paused=True, revision=7, input_revision=3)
    snapshot = original.copy()
    previous = original
    resumed = original
    for missed in range(1, 366):
        later = advance(previous)
        later.update(priority="top", paused=True, revision=7, missed=missed)
        if missed in (1, 2, 3, 5, 17, 126, 259, 364, 365):
            instant = datetime.fromisoformat(later["release_at"])
            assert catch_up(original, instant - timedelta.resolution) == previous
            assert catch_up(original, instant) == later
            resumed = catch_up(resumed, instant)
            assert resumed == later
        previous = later
    assert catch_up(original, datetime.max.replace(tzinfo=timezone.utc)) == previous
    assert original == snapshot


@pytest.mark.parametrize("minutes", [1, 30, 480, 1440])
@pytest.mark.parametrize("start", ["2027-03-13T23:15-05:00", "2027-11-06T23:15-04:00"])
def test_elapsed_shifts_and_offline_recovery_across_clock_changes(start, minutes):
    first = datetime.fromisoformat(start)
    base = Schedule(release_at=first, repeat="interval", interval_minutes=minutes, count=366,
                    timezone="America/Toronto", priority="mid", target_at=first + timedelta(minutes=3),
                    stop_sending_at=first + timedelta(minutes=4), expires_at=first + timedelta(minutes=5))
    original = base.initial("daily-ops", 4)
    original.update(paused=True, priority="top", revision=9)
    step = timedelta(minutes=minutes)
    for index in (1, 2, 58, 64, 365):
        point = first.astimezone(timezone.utc) + index * step
        assert catch_up(original, point - timedelta.resolution)["occurrence"] == index
        current = catch_up(original, point)
        assert current["missed"] == index and current["occurrence"] == index + 1
        assert current["remaining"] == 365 - index and current["interval_minutes"] == minutes
        assert current["paused"] and current["priority"] == "top" and current["revision"] == 9
        for key, lag in {"release_at": 0, "target_at": 3, "stop_sending_at": 4, "expires_at": 5}.items():
            assert datetime.fromisoformat(current[key]) == point + timedelta(minutes=lag)
        assert catch_up(current, point) == current
        following = advance(current)
        if index == 365:
            assert following is None
        else:
            assert not following["paused"] and following["priority"] == "mid"
            assert datetime.fromisoformat(following["release_at"]) == point + step


@pytest.mark.parametrize(("repeat", "duration"), [
    ("interval", None), ("interval", True), ("interval", 0), ("interval", -3), ("interval", 1441),
    ("interval", 3.1), ("interval", "15"), ("daily", 60), (None, 120),
])
def test_reject_mismatched_or_invalid_interval(repeat, duration):
    args = dict(repeat=repeat, count=4, timezone="UTC") if repeat else {}
    with pytest.raises(ValueError):
        Schedule(release_at="2027-03-13T12:00Z", interval_minutes=duration, **args)


def test_skipped_month_end_rebases_the_following_month():
    template = Schedule(release_at="1994-10-31T18:00:00-10:00", repeat="monthly", count=4,
                        timezone="Pacific/Kiritimati").initial("a", 1)
    # Kiritimati skipped December 31. The third release falls on local
    # January 1, so there is no additional release at the end of January.
    january = catch_up(template, datetime(1995, 2, 1, tzinfo=timezone.utc))
    assert january["occurrence"] == 3
    assert january["release_at"] == "1995-01-01T04:00:00+00:00"
    assert advance(january)["release_at"] == "1995-02-28T04:00:00+00:00"


@pytest.mark.parametrize("repeat", ["daily", "weekdays", "weekly", "monthly", "first_monday"])
def test_catch_up_uses_bounded_calendar_lookups(monkeypatch, repeat):
    template = series("2027-01-04T10:00:00-05:00", repeat, 366)
    calls = 0
    release = timing._release

    def counted(day, anchor):
        nonlocal calls
        calls += 1
        return release(day, anchor)

    monkeypatch.setattr(timing, "_release", counted)
    result = catch_up(template, datetime(2027, 9, 1, tzinfo=timezone.utc))
    assert 1 < result["occurrence"] < 366
    assert calls <= 14
    calls = 0
    assert catch_up(template, datetime(2060, 1, 1, tzinfo=timezone.utc))["missed"] == 365
    assert calls <= 2


@pytest.mark.parametrize("bad", [
    {"release_at": "2026-01-01T12:00"}, {"target_at": True}, {"priority": "sync"},
    {"release_at": "2026-01-01T12:00Z", "expires_at": "2026-01-01T11:00Z"},
    {"repeat": "daily"}, {"timezone": "UTC"}, {"repeat": "daily", "count": 366,
     "release_at": "2026-01-01T12:00Z", "timezone": "missing/zone"},
    {"repeat": "first_monday", "count": 3, "release_at": "2026-01-01T12:00Z", "timezone": "UTC"},
    {"release_at": "0001-01-01T00:00+14:00"},
    {"target_at": "0001-01-01T00:00+01:00"},
    {"release_at": "0001-01-01T00:00Z", "repeat": "weekly", "count": 2, "timezone": "America/Toronto"},
    {"release_at": "9999-12-31T23:59Z", "repeat": "monthly", "count": 2, "timezone": "Asia/Tokyo"},
])
def test_invalid_schedules(bad):
    with pytest.raises(ValueError):
        Schedule.model_validate(bad)


@pytest.mark.parametrize("bad", [
    {"until_cancelled": True}, {"repeat": "daily", "until_cancelled": "yes"},
    {"repeat": "daily", "until_cancelled": True, "count": 2}, {"repeat": "monthly"},
])
def test_open_ended_requires_explicit_end_choice(bad):
    with pytest.raises(ValueError):
        Schedule(release_at="2027-01-04T12:00Z", timezone="UTC", **bad)


@pytest.mark.parametrize("repeat", ["interval", "weekdays", "daily", "weekly", "first_monday", "monthly"])
def test_open_ended_catch_up_skips_decades_and_still_has_next_start(monkeypatch, repeat):
    start = datetime.fromisoformat("1990-01-01T13:00+00:00")
    at = datetime.fromisoformat("2030-08-01T16:31+00:00")
    extra = {"interval_minutes": 1} if repeat == "interval" else {}
    first = Schedule(release_at=start, repeat=repeat, timezone="America/Toronto", until_cancelled=True,
                     expires_at=start + timedelta(minutes=30), **extra).initial("open", 4)
    calls = 0
    release = timing._release

    def counted(day, anchor):
        nonlocal calls
        calls += 1
        return release(day, anchor)

    monkeypatch.setattr(timing, "_release", counted)
    current = catch_up(first, at)
    assert current["occurrence"] > 366 and current["remaining"] is None
    assert current["missed"] == current["occurrence"] - 1
    due = datetime.fromisoformat(current["release_at"])
    assert datetime.fromisoformat(current["expires_at"]) == due + timedelta(minutes=30)
    if repeat == "interval":
        assert due == at and current["missed"] == (at - start) // timedelta(minutes=1)
    else:
        assert due.hour == 12
    following = advance(current)
    assert due <= at < datetime.fromisoformat(following["release_at"])
    assert timing.series_preview(current) == {
        "occurrence": current["occurrence"], "next_release_at": following["release_at"]}
    assert calls < 30
    assert catch_up(current, at) == current
    assert advance(dict(current, remaining=0)) is None
