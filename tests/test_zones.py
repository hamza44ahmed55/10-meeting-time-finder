"""Zones: the clock changes, the days that are not 24 hours, and the two kinds of
local time that are not a single instant."""

import datetime as dt
import unittest

from meeting_time import zones as z


class OffsetTests(unittest.TestCase):
    def test_cairo_is_two_hours_in_winter_and_three_in_summer(self):
        cairo = z.load("Africa/Cairo")
        winter = dt.datetime(2026, 1, 15, 12, 0, tzinfo=dt.timezone.utc)
        summer = dt.datetime(2026, 7, 15, 12, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(z.offset_at(winter, cairo), dt.timedelta(hours=2))
        self.assertEqual(z.offset_at(summer, cairo), dt.timedelta(hours=3))

    def test_an_offset_asked_for_at_the_change_is_the_new_one(self):
        # The trap this whole module is built around: a datetime that already
        # carries the zone hands back its own attached offset, not the one in
        # force at that instant.
        new_york = z.load("America/New_York")
        at_change = dt.datetime(2026, 3, 8, 7, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(z.offset_at(at_change, new_york), dt.timedelta(hours=-4))
        self.assertEqual(z.offset_at(at_change - dt.timedelta(minutes=1), new_york),
                         dt.timedelta(hours=-5))


    def test_two_datetimes_in_the_same_zone_subtract_as_wall_clock(self):
        # This is why the search for a clock change runs in UTC. Between these two
        # readings one real hour passed, and subtracting them the obvious way says
        # two, which is how the first version of this module missed the change.
        new_york = z.load("America/New_York")
        before = dt.datetime(2026, 3, 8, 1, 0, tzinfo=new_york)
        after = dt.datetime(2026, 3, 8, 3, 0, tzinfo=new_york)
        self.assertEqual(after - before, dt.timedelta(hours=2))
        self.assertEqual(after.astimezone(dt.timezone.utc) - before.astimezone(dt.timezone.utc),
                         dt.timedelta(hours=1))


class DayLengthTests(unittest.TestCase):
    def test_a_normal_day_is_twenty_four_hours(self):
        self.assertEqual(z.day_length(z.load("Africa/Cairo"), dt.date(2026, 7, 15)),
                         dt.timedelta(hours=24))

    def test_the_spring_day_is_twenty_three_hours(self):
        self.assertEqual(z.day_length(z.load("America/New_York"), dt.date(2026, 3, 8)),
                         dt.timedelta(hours=23))

    def test_the_autumn_day_is_twenty_five_hours(self):
        self.assertEqual(z.day_length(z.load("Europe/London"), dt.date(2026, 10, 25)),
                         dt.timedelta(hours=25))

    def test_a_midnight_change_still_makes_a_short_day(self):
        # Egypt changes at midnight, so the first hour of the day does not exist.
        self.assertEqual(z.day_length(z.load("Africa/Cairo"), dt.date(2026, 4, 24)),
                         dt.timedelta(hours=23))

    def test_adding_a_day_to_a_short_day_does_not_land_tomorrow(self):
        # The question the roadmap asks, answered with a number.
        cairo = z.load("Africa/Cairo")
        start = z.local_midnight(cairo, dt.date(2026, 4, 24)).astimezone(dt.timezone.utc)
        plus_24 = (start + dt.timedelta(hours=24)).astimezone(cairo)
        self.assertEqual(plus_24.date(), dt.date(2026, 4, 25))
        self.assertNotEqual(plus_24.strftime("%H:%M"), "00:00")


class TransitionTests(unittest.TestCase):
    def test_a_spring_forward_change_is_found_to_the_minute(self):
        change = z.transition_on(z.load("America/New_York"), dt.date(2026, 3, 8))
        self.assertIsNotNone(change)
        self.assertTrue(change.forward)
        self.assertEqual(change.shift, dt.timedelta(hours=1))
        self.assertEqual(change.local_before.strftime("%H:%M"), "01:59")
        self.assertEqual(change.local_after.strftime("%H:%M"), "03:00")

    def test_an_autumn_change_is_found_and_points_backwards(self):
        change = z.transition_on(z.load("Europe/London"), dt.date(2026, 10, 25))
        self.assertFalse(change.forward)
        self.assertEqual(change.local_before.strftime("%H:%M"), "01:59")
        self.assertEqual(change.local_after.strftime("%H:%M"), "01:00")

    def test_a_change_at_midnight_is_found_on_the_day_it_belongs_to(self):
        change = z.transition_on(z.load("Africa/Cairo"), dt.date(2026, 4, 24))
        self.assertIsNotNone(change)
        self.assertTrue(change.forward)
        self.assertEqual(change.local_before.strftime("%H:%M"), "23:59")
        self.assertEqual(change.local_after.strftime("%H:%M"), "01:00")

    def test_the_day_before_a_midnight_change_reports_nothing(self):
        # The jump happens at the first instant of the 24th, so the 23rd did not
        # change and must not carry a warning of its own.
        self.assertIsNone(z.transition_on(z.load("Africa/Cairo"), dt.date(2026, 4, 23)))

    def test_a_quiet_day_has_no_change(self):
        self.assertIsNone(z.transition_on(z.load("Africa/Cairo"), dt.date(2026, 7, 15)))


class LocalTimeTests(unittest.TestCase):
    def test_an_ordinary_reading_has_one_instant(self):
        instant, kind = z.local_to_instant(z.load("Africa/Cairo"), dt.datetime(2026, 7, 15, 10, 0))
        self.assertEqual(kind, "normal")
        self.assertEqual(instant, dt.datetime(2026, 7, 15, 7, 0, tzinfo=dt.timezone.utc))

    def test_a_reading_inside_the_spring_gap_never_happens(self):
        _, kind = z.local_to_instant(z.load("America/New_York"), dt.datetime(2026, 3, 8, 2, 30))
        self.assertEqual(kind, "gap")

    def test_a_reading_in_the_autumn_overlap_happens_twice(self):
        instant, kind = z.local_to_instant(z.load("America/New_York"), dt.datetime(2026, 11, 1, 1, 30))
        self.assertEqual(kind, "ambiguous")
        # The first of the two, which is the earlier instant.
        self.assertEqual(instant, dt.datetime(2026, 11, 1, 5, 30, tzinfo=dt.timezone.utc))


class NameTests(unittest.TestCase):
    def test_a_typo_gets_a_near_miss(self):
        with self.assertRaises(z.ZoneError) as caught:
            z.load("America/NewYork")
        self.assertIn("America/New_York", str(caught.exception))

    def test_an_empty_name_says_so(self):
        with self.assertRaises(z.ZoneError):
            z.load("")

    def test_an_offset_is_written_with_a_sign(self):
        self.assertEqual(z.clock(dt.timedelta(hours=3)), "+03:00")
        self.assertEqual(z.clock(dt.timedelta(hours=-4)), "-04:00")
        self.assertEqual(z.clock(dt.timedelta(hours=5, minutes=30)), "+05:30")


if __name__ == "__main__":
    unittest.main()
