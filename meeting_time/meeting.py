"""One meeting: a moment, and how it reads in every zone that matters.

A meeting is stored as an instant. Every other zone is worked out from that
instant, never by adding hours to somebody's clock reading, because the two are
only the same thing on days when no clock changes.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from meeting_time import zones as z

UTC = dt.timezone.utc
ONE_DAY = dt.timedelta(days=1)

WHEN = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})\s*$")


@dataclass(frozen=True)
class Meeting:
    """A moment, the zone it was given in, and how long it lasts."""

    instant: dt.datetime          # always in UTC
    zone: str                     # the zone the person typed the time in
    duration_minutes: int = 60
    assumption: str = ""          # "" or "ambiguous": the clock reading happens twice

    @property
    def ends(self) -> dt.datetime:
        return self.instant + dt.timedelta(minutes=self.duration_minutes)


@dataclass(frozen=True)
class ZoneView:
    """That meeting as it reads in one zone."""

    zone: str
    label: str                    # the zone's own short name at that moment
    local: dt.datetime            # wall clock there
    offset: dt.timedelta
    day_delta: int                # -1 yesterday, 0 same day, +1 tomorrow
    dst: bool                     # is daylight saving in force there
    day_hours: float              # 23, 24 or 25 on that local date
    transition: z.Transition | None
    in_work_hours: bool | None    # None when no window was given
    work_window: tuple[int, int] | None = None


def parse_when(text: str) -> dt.datetime:
    """Read 2026-07-15 10:00 or 2026-07-15T10:00, and say what was wrong if not."""
    match = WHEN.match(text or "")
    if not match:
        raise z.ZoneError(f"{text!r} is not a date and a time; write it as 2026-07-15 10:00")
    year, month, day, hour, minute = (int(part) for part in match.groups())
    try:
        return dt.datetime(year, month, day, hour, minute)
    except ValueError as problem:
        raise z.ZoneError(f"{text!r} is not a real date and time: {problem}") from None


def plan(when: str, zone_name: str, duration_minutes: int = 60) -> Meeting:
    """Fix a meeting from a clock reading in one zone.

    A reading that never happens, because the clocks jumped forward that morning,
    is refused with the jump named rather than moved silently. A reading that
    happens twice is taken as the first one, and the meeting says so.
    """
    zone = z.load(zone_name)
    naive = parse_when(when)
    if duration_minutes <= 0:
        raise z.ZoneError("a meeting has to last at least a minute")
    instant, kind = z.local_to_instant(zone, naive)
    if kind == "gap":
        change = z.transition_on(zone, naive.date())
        detail = ""
        if change:
            detail = (f": the clocks in {zone_name} jump from "
                      f"{change.local_before:%H:%M} to {change.local_after:%H:%M} that day")
        raise z.ZoneError(f"{naive:%Y-%m-%d %H:%M} never happens in {zone_name}{detail}")
    return Meeting(instant, zone_name, duration_minutes,
                   "ambiguous" if kind == "ambiguous" else "")


def views(meeting: Meeting, wanted: list[str] | None = None,
          windows: dict[str, tuple[int, int]] | None = None) -> list[ZoneView]:
    """How the meeting reads in each zone, the given one first."""
    names = [meeting.zone] + [name for name in (wanted or []) if name != meeting.zone]
    reference_day = meeting.instant.astimezone(z.load(meeting.zone)).date()
    out: list[ZoneView] = []
    for name in names:
        zone = z.load(name)
        local = meeting.instant.astimezone(zone)
        offset = local.utcoffset() or dt.timedelta(0)
        window = (windows or {}).get(name)
        inside = None
        if window:
            start, end = window
            ends_local = meeting.ends.astimezone(zone)
            begins = local.hour * 60 + local.minute
            finishes = (ends_local.date() - local.date()).days * 24 * 60 \
                + ends_local.hour * 60 + ends_local.minute
            inside = start * 60 <= begins and finishes <= end * 60
        out.append(ZoneView(
            zone=name,
            label=z.zone_label(zone, meeting.instant),
            local=local,
            offset=offset,
            day_delta=(local.date() - reference_day).days,
            dst=bool(local.dst()),
            day_hours=round(z.day_length(zone, local.date()).total_seconds() / 3600, 2),
            transition=z.transition_on(zone, local.date()),
            in_work_hours=inside,
            work_window=window,
        ))
    return out


def day_delta_words(delta: int) -> str:
    """The day difference as a word, because -1 and +1 are easy to read past."""
    return {-1: "yesterday", 0: "same day", 1: "tomorrow"}.get(delta, f"{delta:+d} days")
