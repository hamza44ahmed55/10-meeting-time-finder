"""Command line for the meeting finder.

    show   one meeting, as every zone that has to attend will see it
    find   the earliest instants that fit everyone's working hours

Exit codes, because a script needs to tell these apart:
  0  answered
  1  no time fits every window in the range
  2  the request itself was wrong (unknown zone, impossible time, bad window)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

from meeting_time import finder, formatting, meeting, zones


class CliError(Exception):
    """A problem the person can fix, printed without a traceback."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise CliError(message)


def build_parser() -> Parser:
    top = Parser(prog="meeting.py", description="One meeting, every time zone.")
    sub = top.add_subparsers(dest="command", parser_class=Parser)

    show = sub.add_parser("show", help="one meeting in every zone that matters")
    show.add_argument("--at", required=True, help='the clock reading, as "2026-07-15 10:00"')
    show.add_argument("--zone", required=True, help="the zone that reading is in")
    show.add_argument("--with", dest="others", default="", help="other zones, comma separated")
    show.add_argument("--duration", type=int, default=60, help="minutes, default 60")
    show.add_argument("--work", default="", help='windows, as "Europe/London=9-17,..."')
    show.add_argument("--lang", default="en", choices=["ar", "en"])
    show.add_argument("--json", action="store_true")

    find = sub.add_parser("find", help="the earliest times that fit every window")
    find.add_argument("--from", dest="start", required=True, help="first day to search, 2026-07-15")
    find.add_argument("--zones", required=True, help='"Africa/Cairo=9-17,Europe/London=9-17"')
    find.add_argument("--duration", type=int, default=60)
    find.add_argument("--count", type=int, default=3, help="how many slots to suggest")
    find.add_argument("--days", type=int, default=14, help="how far ahead to search")
    find.add_argument("--step", type=int, default=15, help="minutes between candidates")
    find.add_argument("--lang", default="en", choices=["ar", "en"])
    find.add_argument("--json", action="store_true")
    return top


def parse_windows(text: str) -> list[finder.Window]:
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if not parts:
        raise CliError('no working windows given; write them as "Europe/London=9-17"')
    return [finder.Window.parse(part) for part in parts]


def zone_list(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def windows_by_zone(text: str) -> dict[str, tuple[int, int]]:
    if not text.strip():
        return {}
    return {window.zone: (window.start_hour, window.end_hour)
            for window in parse_windows(text)}


def show_payload(meeting_obj: meeting.Meeting, seen: list[meeting.ZoneView]) -> dict:
    """The answer as JSON, with the warnings kept next to the numbers."""
    return {
        "utc": meeting_obj.instant.isoformat(),
        "duration_minutes": meeting_obj.duration_minutes,
        "given_in": meeting_obj.zone,
        "assumption": meeting_obj.assumption or None,
        "zones": [{
            "zone": view.zone,
            "label": view.label,
            "local": view.local.isoformat(),
            "offset": zones.clock(view.offset),
            "day_delta": view.day_delta,
            "dst": view.dst,
            "day_hours": view.day_hours,
            "in_work_hours": view.in_work_hours,
            "transition": None if view.transition is None else {
                "at": view.transition.at.isoformat(),
                "forward": view.transition.forward,
                "minutes": int(view.transition.shift.total_seconds() // 60),
                "local_before": view.transition.local_before.strftime("%H:%M"),
                "local_after": view.transition.local_after.strftime("%H:%M"),
            },
        } for view in seen],
    }


def cmd_show(args) -> int:
    meeting_obj = meeting.plan(args.at, args.zone, args.duration)
    seen = meeting.views(meeting_obj, zone_list(args.others), windows_by_zone(args.work))
    if args.json:
        print(json.dumps(show_payload(meeting_obj, seen), ensure_ascii=False, indent=1))
    else:
        print(formatting.show_text(meeting_obj, seen, args.lang))
    return 0


def cmd_find(args) -> int:
    windows = parse_windows(args.zones)
    try:
        start = dt.date.fromisoformat(args.start)
    except ValueError:
        raise CliError(f"{args.start!r} is not a date; write it as 2026-07-15") from None
    slots = finder.find_slots(start, windows, args.duration, args.step, args.days, args.count)
    if args.json:
        print(json.dumps({
            "searched_from": start.isoformat(),
            "duration_minutes": args.duration,
            "windows": [{"zone": w.zone, "start_hour": w.start_hour, "end_hour": w.end_hour,
                         "weekdays_only": w.weekdays_only} for w in windows],
            "slots": [show_payload(slot, meeting.views(
                slot, [w.zone for w in windows],
                {w.zone: (w.start_hour, w.end_hour) for w in windows})) for slot in slots],
        }, ensure_ascii=False, indent=1))
    else:
        print(formatting.find_text(slots, windows, args.lang))
    return 0 if slots else 1


HANDLERS = {"show": cmd_show, "find": cmd_find}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv and argv[0] in ("-h", "--help", "help"):
            print("usage: meeting.py <command> [options]")
            print("  show --at '2026-07-15 10:00' --zone Africa/Cairo --with Europe/London,America/New_York")
            print("  find --from 2026-07-15 --zones 'Africa/Cairo=9-17,Europe/London=9-17,America/New_York=9-12'")
            print("exit: 0 answered, 1 no slot fits, 2 the request was wrong")
            return 0
        if not argv:
            raise CliError("no command given (use show or find)")
        if argv[0] not in HANDLERS:
            raise CliError(f"unknown command: {argv[0]} (use show or find)")
        args = build_parser().parse_args(argv)
        return HANDLERS[args.command](args)
    except CliError as error:
        message = str(error)
    except zones.ZoneError as error:
        message = str(error)
    except OSError as error:
        message = f"cannot read or write a file: {error}"
    except Exception as error:  # never show a traceback over somebody's meeting
        message = f"unexpected error: {error}"
    print(f"error: {' '.join(message.split())}", file=sys.stderr)
    return 2
