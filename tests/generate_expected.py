#!/usr/bin/env python3
"""Write the fixture the browser test replays.

Every case here is a real date and a real zone, because that is the whole point:
the browser has to agree with the Python package about the days the clocks
change, and those are the only days where a wrong answer matters.
"""

import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from meeting_time import finder, meeting, zones as z  # noqa: E402

TRANSITIONS = [
    ("Africa/Cairo", "2026-04-23"),
    ("Africa/Cairo", "2026-04-24"),
    ("Africa/Cairo", "2026-10-29"),
    ("America/New_York", "2026-03-08"),
    ("America/New_York", "2026-11-01"),
    ("Europe/London", "2026-03-29"),
    ("Europe/London", "2026-10-25"),
    ("Africa/Cairo", "2026-07-15"),
    ("Asia/Tokyo", "2026-07-15"),
]

MEETINGS = [
    ("2026-07-15 10:00", "Africa/Cairo", ["Europe/London", "America/New_York", "Asia/Tokyo"]),
    ("2026-12-16 23:00", "Africa/Cairo", ["Asia/Tokyo", "America/Los_Angeles"]),
    ("2026-03-08 12:00", "America/New_York", ["Africa/Cairo", "Europe/London"]),
    ("2026-11-01 12:00", "America/New_York", ["Africa/Cairo", "Asia/Kolkata"]),
    ("2026-01-15 09:00", "Europe/London", ["Asia/Kolkata", "Asia/Tokyo"]),
]

READINGS = [
    ("America/New_York", "2026-03-08 02:30"),
    ("America/New_York", "2026-11-01 01:30"),
    ("Africa/Cairo", "2026-04-24 00:30"),
    ("Africa/Cairo", "2026-07-15 10:00"),
]

FINDERS = [
    ("2026-07-15", ["Africa/Cairo=9-17", "Europe/London=9-17", "America/New_York=9-12"], 60, 2),
    ("2026-03-02", ["America/New_York=9-17", "Africa/Cairo=15-18"], 60, 1),
    ("2026-03-09", ["America/New_York=9-17", "Africa/Cairo=15-18"], 60, 1),
    ("2026-07-15", ["Africa/Cairo=9-10", "America/New_York=9-10"], 60, 1),
    ("2026-07-15", ["Asia/Tokyo=0-3"], 60, 1),
    ("2026-07-15", ["Africa/Cairo=20-24"], 60, 1),
]


def one_transition(zone_name, day_text):
    """A day's real length and the clock change on it."""
    day = dt.date.fromisoformat(day_text)
    zone = z.load(zone_name)
    change = z.transition_on(zone, day)
    return {
        "zone": zone_name,
        "day": day_text,
        "hours": z.day_length(zone, day).total_seconds() / 3600,
        "transition": None if change is None else {
            "forward": change.forward,
            "minutes": int(change.shift.total_seconds() // 60),
            "before": change.local_before.strftime("%H:%M"),
            "after": change.local_after.strftime("%H:%M"),
        },
    }


def one_meeting(when, zone_name, others):
    """One meeting, and how each zone reads it."""
    plan = meeting.plan(when, zone_name)
    seen = meeting.views(plan, others)
    return {
        "when": when,
        "zone": zone_name,
        "utc": plan.instant.isoformat(),
        "assumption": plan.assumption or None,
        "zones": [{
            "zone": view.zone,
            "local": view.local.strftime("%Y-%m-%d %H:%M"),
            "offset": z.clock(view.offset),
            "day_delta": view.day_delta,
            "day_hours": view.day_hours,
            "transition": None if view.transition is None else view.transition.forward,
        } for view in seen],
    }


def one_reading(zone_name, when):
    """A clock reading that may not exist, or may exist twice."""
    try:
        plan = meeting.plan(when, zone_name)
        return {"zone": zone_name, "when": when, "kind": plan.assumption or "normal",
                "utc": plan.instant.isoformat()}
    except z.ZoneError:
        return {"zone": zone_name, "when": when, "kind": "gap", "utc": None}


def one_finder(start, windows, duration, limit):
    """The earliest instants that fit every window."""
    parsed = [finder.Window.parse(text) for text in windows]
    slots = finder.find_slots(dt.date.fromisoformat(start), parsed, duration, limit=limit)
    return {
        "start": start,
        "windows": windows,
        "duration": duration,
        "limit": limit,
        "slots": [slot.instant.isoformat() for slot in slots],
    }


def main() -> None:
    payload = {
        "transitions": [one_transition(zone, day) for zone, day in TRANSITIONS],
        "meetings": [one_meeting(*case) for case in MEETINGS],
        "readings": [one_reading(*case) for case in READINGS],
        "finders": [one_finder(*case) for case in FINDERS],
    }
    path = os.path.join(HERE, "expected-cases.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    print(f"wrote {path}: {len(payload['transitions'])} days, {len(payload['meetings'])} meetings, "
          f"{len(payload['readings'])} readings, {len(payload['finders'])} searches")


if __name__ == "__main__":
    main()
