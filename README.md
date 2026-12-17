# مواعيد الاجتماعات بين البلاد · Meeting time finder

A call between Cairo and a client in New York means converting a time by hand, and
the obvious way to do it, subtract seven hours, is wrong for part of the year.
Egypt put daylight saving back in 2023, Europe and the United States change on
different weekends, and a local day is 23 or 25 hours long twice a year (23 and a half in a zone that
shifts by thirty minutes). Those are
exactly the weeks a meeting gets missed.

**The idea:** a meeting is one instant, not a clock reading. It is stored once and
every zone is read out of the time zone database from that instant, and the tool
says out loud when a day is not 24 hours long or when the time somebody typed does
not exist at all. That is what a freelancer juggling Cairo, Gulf and Western
clients needs, and what a support rota covering several countries needs, so that
nobody has to be the person who converts times by hand at 11pm.

Live page: https://hamza44ahmed55.github.io/10-meeting-time-finder/

## What it answers

```bash
python3 meeting.py show --at "2026-07-15 10:00" --zone Africa/Cairo \
  --with Europe/London,America/New_York,Asia/Tokyo \
  --work "Africa/Cairo=9-17,Europe/London=9-17,America/New_York=9-17"
```

```
Meeting: 2026-07-15 07:00 in UTC   Length: 60 minutes

Zone              Their clock       Day       Offset       Day length
----------------  ----------------  --------  -----------  ----------  ------------------
Africa/Cairo      2026-07-15 10:00  same day  +03:00 EEST  24          inside work hours
Europe/London     2026-07-15 08:00  same day  +01:00 BST   24          outside work hours
America/New_York  2026-07-15 03:00  same day  -04:00 EDT   24          outside work hours
Asia/Tokyo        2026-07-15 16:00  same day  +09:00 JST   24
```

And on a day the clocks move, it says so instead of quietly being an hour out:

```
python3 meeting.py show --at "2026-03-08 12:00" --zone America/New_York --with Africa/Cairo
...
America/New_York: warning: clocks go forward 60 minutes (01:59 -> 03:00)
America/New_York: that local day is not 24 hours: it is 23 hours
```

A time that never happens is refused, with the jump named, rather than moved:

```
$ python3 meeting.py show --at "2026-03-08 02:30" --zone America/New_York
error: 2026-03-08 02:30 never happens in America/New_York: the clocks in America/New_York jump from 01:59 to 03:00 that day
```

A time that happens twice, the night the clocks go back, is taken as the first one
and the output says so.

## Finding a time that works for everyone

```bash
python3 meeting.py find --from 2026-07-15 \
  --zones "Africa/Cairo=9-17,Europe/London=9-17,America/New_York=9-12" --count 3
```

It searches the instants rather than one zone's clock: for every quarter hour it
asks each zone whether that moment is inside that zone's window, on a weekday, and
whether the call still fits before the window closes. A window is a wall clock
range, nine to five on the clock in that zone, and both the start and the end of the
call are checked against it. Then it prints what every
zone will see, earliest first. `=9-17:weekends` allows weekends, and `--json` gives
the same answer with the warnings attached.

Exit codes, so a script can tell the cases apart:

| code | meaning |
| ---- | ------- |
| 0 | answered |
| 1 | no time fits every window in the range searched |
| 2 | the request itself was wrong: unknown zone, impossible time, bad window |

## The page

`docs/index.html` does the same work in the browser, with Arabic right to left by
default and an English toggle. It reads the zone data through the browser's own
`Intl` support, so there is nothing to download and no library. Pick your time and
zone, tick who else is coming, and you get every clock, the day each one lands on,
how long that local day is, and a warning when the clocks move. The "earliest time
that works" button searches 9 to 5 for everyone you ticked.

The button "try a day the clocks change" fills in 8 March 2026 in New York, the
morning 02:30 does not exist there and the local day is 23 hours long.

Everything runs in the page. There is no network code at all: no upload, no
telemetry, no third-party script, and no meeting ever leaves the device.

## Tests

```bash
python3 -m unittest discover -s tests -p 'test_*.py'   # zones, meetings, finder, CLI
node tests/test_zonetimes_js.js                         # the browser copy against the same cases
```

`tests/expected-cases.json` is generated from the Python package by
`tests/generate_expected.py`, and the browser test replays it: the real clock
changes in Cairo, London and New York for 2026, the readings that do not exist, the
readings that happen twice, and the searches either side of a change. The two copies
cannot drift apart without a test failing.

The clock change logic is worth a word, because the first version of it was wrong.
Two datetimes that carry the same zone subtract as wall clock readings rather than
real time, so 01:00 to 03:00 on the morning the clocks go forward measures two hours
when one hour passed. The search for a change therefore runs entirely in UTC, and
`tests/test_zones.py` pins that difference so the mistake cannot come back quietly.
The other thing worth knowing: in a zone that changes the clocks at midnight, that
day has no midnight at all, so the day's first instant has to be found rather than
assumed, in Python and in the browser copy alike.

MIT licensed.

---

المشروع 10 من 100 · Project 10 of 100
