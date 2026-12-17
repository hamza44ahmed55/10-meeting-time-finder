"""Finding a time that works in every zone at once.

The obvious way is to pick a slot in one zone and convert it, which is how people
end up with a call at 23:00 for somebody. This searches the instants instead: for
every quarter hour in a range of days, it asks each zone whether that moment falls
inside that zone's working window, and it keeps the ones where everybody is inside
their own window on the same local day.

It is deliberately not clever about preferences. It answers one question, earliest
first, and prints what each zone will see so a person can choose.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from meeting_time import zones as z
from meeting_time.meeting import Meeting

UTC = dt.timezone.utc


@dataclass(frozen=True)
class Window:
    """The hours a person will take a call, in their own zone.

    These are wall clock hours: nine to five means nine to five on the clock in
    that zone, whatever the offset is doing that day. The start of the meeting and
    its end are both checked, so a call cannot run out of the window.
    """

    zone: str
    start_hour: int = 9
    end_hour: int = 17
    weekdays_only: bool = True

    @classmethod
    def parse(cls, text: str) -> "Window":
        """Read Africa/Cairo=9-17, or Europe/London=8-16:weekends."""
        body, _, hours = text.partition("=")
        zone = body.strip()
        z.load(zone)                      # fail now, with the near misses, not later
        hours = (hours or "9-17").strip()
        # Read wherever it is written: silently answering a request for weekends
        # with a weekday-only window is the kind of bug nobody notices until the
        # call is on a Saturday.
        weekend = ":weekends" in hours
        hours = hours.replace(":weekends", "")
        try:
            start, end = (int(part) for part in hours.split("-"))
        except ValueError:
            raise z.ZoneError(f"{text!r} should look like {zone}=9-17") from None
        if not (0 <= start < end <= 24):
            raise z.ZoneError(f"{text!r}: the window has to start before it ends, inside one day")
        return cls(zone, start, end, not weekend)

    def accepts(self, instant: dt.datetime, duration_minutes: int) -> bool:
        """True when a meeting starting then fits inside this window."""
        zone = z.load(self.zone)
        start = instant.astimezone(zone)
        end = (instant + dt.timedelta(minutes=duration_minutes)).astimezone(zone)
        if self.weekdays_only and start.weekday() >= 5:
            return False
        # Minutes from the start of the local day the meeting begins on, so a
        # window that ends at 24:00 and a call that runs to midnight both work.
        begins = start.hour * 60 + start.minute
        finishes = (end.date() - start.date()).days * 24 * 60 + end.hour * 60 + end.minute
        return self.start_hour * 60 <= begins and finishes <= self.end_hour * 60


def find_slots(start: dt.date, windows: list[Window], duration_minutes: int = 60,
               step_minutes: int = 15, days: int = 14, limit: int = 3,
               reference_zone: str | None = None) -> list[Meeting]:
    """The earliest instants that fit every window, up to a limit.

    The search starts at midnight UTC on the first day and walks forward in
    steps. Working in instants is what makes it survive a clock change: a step is
    always the same length in real time, whatever the clocks did that morning.
    """
    if not windows:
        raise z.ZoneError("no zones to fit")
    if step_minutes < 5:
        raise z.ZoneError("a step under five minutes is slower than it is useful")
    if duration_minutes <= 0:
        raise z.ZoneError("a meeting has to last at least a minute")
    if limit < 1:
        raise z.ZoneError("asking for fewer than one slot is not a search")
    if days < 1:
        raise z.ZoneError("a search over no days cannot find anything")
    reference = reference_zone or windows[0].zone
    # The day the search starts on is the reference zone's day, so a window that
    # opens before that zone's UTC offset is still searched.
    instant = z.local_midnight(z.load(reference), start).astimezone(UTC)
    last = instant + dt.timedelta(days=days)
    found: list[Meeting] = []
    step = dt.timedelta(minutes=step_minutes)
    while instant < last and len(found) < limit:
        if all(window.accepts(instant, duration_minutes) for window in windows):
            found.append(Meeting(instant, reference, duration_minutes))
            instant += dt.timedelta(minutes=duration_minutes)   # do not return the same hour twice
        else:
            instant += step
    return found
