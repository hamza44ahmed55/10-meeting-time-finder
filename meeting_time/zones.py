"""Time zones, and the two things people get wrong about them.

The first mistake is treating a clock reading as a moment. "Ten in the morning"
is not a time until it has a zone, and the same instant is a different clock
reading everywhere else, sometimes on a different day.

The second is adding a fixed offset. Egypt put daylight saving back in 2023, so
Cairo is +02:00 in winter and +03:00 in summer, and London and New York change on
different weekends. Any arithmetic that adds hours to a clock reading breaks twice
a year, on exactly the days when a meeting matters most.

So this module never adds hours to a clock. It converts a local reading to an
instant once, and every other zone is rendered from that instant by the system's
own time zone database. It also answers the question the roadmap asks: a local day
is 23, 24 or 25 hours long depending on the zone and the date, so "the same time
tomorrow" is not always 24 hours away.
"""

from __future__ import annotations

import datetime as dt
import difflib
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

UTC = dt.timezone.utc
ONE_DAY = dt.timedelta(days=1)


class ZoneError(ValueError):
    """A zone name or a local time this program cannot use, said in one sentence."""


def load(name: str) -> ZoneInfo:
    """The zone with that IANA name, or a sentence naming the near misses."""
    name = (name or "").strip()
    if not name:
        raise ZoneError("no time zone given")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        near = suggest(name)
        hint = f" Did you mean: {', '.join(near)}?" if near else ""
        raise ZoneError(f"unknown time zone {name!r}.{hint}") from None


def suggest(name: str, limit: int = 3) -> list[str]:
    """Zone names close to what somebody typed, so a typo is one glance to fix."""
    known = sorted(available_timezones())
    city = {zone.split("/")[-1].replace("_", " ").lower(): zone for zone in known}
    wanted = name.strip().replace("_", " ").lower()
    hits = difflib.get_close_matches(wanted, list(city), n=limit, cutoff=0.7)
    if not hits and "/" in wanted:
        # "America/NewYork" is a city with a typo, not a name with a typo.
        hits = difflib.get_close_matches(wanted.split("/")[-1], list(city), n=limit, cutoff=0.7)
    return [city[hit] for hit in hits]


def offset_at(instant: dt.datetime, zone: ZoneInfo) -> dt.timedelta:
    """How far that zone's clock is from UTC at that instant.

    The trip through UTC means a caller may hand in a datetime that carries a
    fixed offset, or one that carries this zone: either way the answer is for the
    instant, not for whatever number travelled with the value.
    """
    return instant.astimezone(UTC).astimezone(zone).utcoffset() or dt.timedelta(0)


def local_midnight(zone: ZoneInfo, day: dt.date) -> dt.datetime:
    """The instant the clock in that zone reads 00:00 on that day."""
    return dt.datetime.combine(day, dt.time(0, 0), tzinfo=zone)


def day_length(zone: ZoneInfo, day: dt.date) -> dt.timedelta:
    """How long that local day really is: 23, 24 or 25 hours."""
    start = local_midnight(zone, day).astimezone(UTC)
    end = local_midnight(zone, day + ONE_DAY).astimezone(UTC)
    return end - start


@dataclass(frozen=True)
class Transition:
    """A moment the clock in a zone jumps, and how far."""

    at: dt.datetime          # the instant the offset changes
    local_before: dt.datetime
    local_after: dt.datetime
    before: dt.timedelta
    after: dt.timedelta

    @property
    def forward(self) -> bool:
        """True when the clocks went forward, so an hour of the morning vanished."""
        return self.after > self.before

    @property
    def shift(self) -> dt.timedelta:
        return abs(self.after - self.before)


def transition_on(zone: ZoneInfo, day: dt.date) -> Transition | None:
    """The clock change on that local day, or None if the clocks held still.

    A day whose midnight does not exist, which is what a midnight clock change
    looks like, is caught by comparing the instant the day begins with the minute
    before it. A change in the middle of the day is caught by comparing the two
    ends of the day. Both are searched, in that order, because a change at the
    first instant of a day belongs to that day.

    The search runs entirely in UTC. Two datetimes carrying the same zone subtract
    as wall clock readings, which is exactly the wrong arithmetic across the
    boundary this function exists to find.
    """
    minute = dt.timedelta(minutes=1)
    start = local_midnight(zone, day).astimezone(UTC)
    end = local_midnight(zone, day + ONE_DAY).astimezone(UTC)
    low, high = start - minute, start
    if offset_at(low, zone) == offset_at(high, zone):
        low, high = start, end
        if offset_at(low, zone) == offset_at(high, zone):
            return None
    while high - low > minute:
        middle = low + (high - low) / 2
        if offset_at(middle, zone) == offset_at(low, zone):
            low = middle
        else:
            high = middle
    at = high.replace(second=0, microsecond=0)
    # The jump belongs to the day its new local time falls on. Without this, the
    # day before a midnight change reports the same jump as its own.
    if at.astimezone(zone).date() != day:
        return None
    return Transition(at, (at - minute).astimezone(zone), at.astimezone(zone),
                      offset_at(at - minute, zone), offset_at(at, zone))


def local_to_instant(zone: ZoneInfo, naive: dt.datetime) -> tuple[dt.datetime, str]:
    """Turn a clock reading in a zone into an instant.

    Returns the instant and one of three words: "normal", "ambiguous" when that
    clock reading happens twice (the night the clocks go back), or "gap" when it
    never happens at all (the morning they go forward). The caller decides what to
    do about the last two; this function never quietly picks one.
    """
    first = naive.replace(tzinfo=zone, fold=0)
    second = naive.replace(tzinfo=zone, fold=1)
    if first.utcoffset() == second.utcoffset():
        return first.astimezone(UTC), "normal"
    back_first = first.astimezone(UTC).astimezone(zone).replace(tzinfo=None)
    back_second = second.astimezone(UTC).astimezone(zone).replace(tzinfo=None)
    if back_first == naive and back_second == naive:
        return first.astimezone(UTC), "ambiguous"
    if back_first != naive and back_second != naive:
        return first.astimezone(UTC), "gap"
    return first.astimezone(UTC), "normal"


def clock(offset: dt.timedelta) -> str:
    """An offset as a person writes it: +03:00, -04:00, +00:00."""
    total = int(offset.total_seconds())
    sign = "-" if total < 0 else "+"
    total = abs(total)
    return f"{sign}{total // 3600:02d}:{(total % 3600) // 60:02d}"


def zone_label(zone: ZoneInfo, instant: dt.datetime) -> str:
    """The zone's own short name at that instant, such as EET or EDT."""
    name = instant.astimezone(zone).tzname() or ""
    return name
