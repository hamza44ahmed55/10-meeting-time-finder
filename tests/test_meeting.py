"""One meeting as every zone sees it: the day it lands on, and what changes."""

import datetime as dt
import unittest

from meeting_time import meeting, zones as z


class PlanTests(unittest.TestCase):
    def test_a_meeting_is_stored_as_an_instant(self):
        plan = meeting.plan("2026-07-15 10:00", "Africa/Cairo", 60)
        self.assertEqual(plan.instant, dt.datetime(2026, 7, 15, 7, 0, tzinfo=dt.timezone.utc))
        self.assertEqual(plan.ends, dt.datetime(2026, 7, 15, 8, 0, tzinfo=dt.timezone.utc))

    def test_a_reading_in_the_spring_gap_is_refused_with_the_jump_named(self):
        with self.assertRaises(z.ZoneError) as caught:
            meeting.plan("2026-03-08 02:30", "America/New_York")
        message = str(caught.exception)
        self.assertIn("never happens", message)
        self.assertIn("01:59", message)
        self.assertIn("03:00", message)

    def test_a_reading_that_happens_twice_says_which_one_was_taken(self):
        plan = meeting.plan("2026-11-01 01:30", "America/New_York")
        self.assertEqual(plan.assumption, "ambiguous")
        self.assertEqual(plan.instant, dt.datetime(2026, 11, 1, 5, 30, tzinfo=dt.timezone.utc))

    def test_a_meeting_that_lasts_no_time_is_refused(self):
        with self.assertRaises(z.ZoneError):
            meeting.plan("2026-07-15 10:00", "Africa/Cairo", 0)

    def test_a_bad_reading_says_how_to_write_it(self):
        with self.assertRaises(z.ZoneError) as caught:
            meeting.plan("15 July 2026 10am", "Africa/Cairo")
        self.assertIn("2026-07-15 10:00", str(caught.exception))


class ViewTests(unittest.TestCase):
    def setUp(self):
        self.plan = meeting.plan("2026-07-15 10:00", "Africa/Cairo", 60)
        self.seen = meeting.views(self.plan, ["Europe/London", "America/New_York", "Asia/Tokyo"])

    def test_the_given_zone_comes_first(self):
        self.assertEqual(self.seen[0].zone, "Africa/Cairo")
        self.assertEqual([view.zone for view in self.seen],
                         ["Africa/Cairo", "Europe/London", "America/New_York", "Asia/Tokyo"])

    def test_each_zone_shows_its_own_clock(self):
        clocks = {view.zone: view.local.strftime("%H:%M") for view in self.seen}
        self.assertEqual(clocks, {"Africa/Cairo": "10:00", "Europe/London": "08:00",
                                  "America/New_York": "03:00", "Asia/Tokyo": "16:00"})

    def test_the_day_is_named_relative_to_the_zone_the_meeting_was_given_in(self):
        plan = meeting.plan("2026-12-16 23:00", "Africa/Cairo", 60)
        seen = {view.zone: view for view in meeting.views(plan, ["Asia/Tokyo"])}
        self.assertEqual(seen["Africa/Cairo"].day_delta, 0)
        self.assertEqual(seen["Asia/Tokyo"].day_delta, 1)
        self.assertEqual(meeting.day_delta_words(1), "tomorrow")

    def test_a_short_day_is_reported_with_its_real_length(self):
        plan = meeting.plan("2026-03-08 12:00", "America/New_York", 60)
        seen = meeting.views(plan, [])[0]
        self.assertEqual(seen.day_hours, 23)
        self.assertIsNotNone(seen.transition)
        self.assertTrue(seen.transition.forward)

    def test_a_working_window_is_checked_against_the_local_clock(self):
        seen = {view.zone: view for view in meeting.views(
            self.plan, ["Europe/London"], {"Europe/London": (9, 17)})}
        self.assertFalse(seen["Europe/London"].in_work_hours)   # 08:00 is too early
        self.assertIsNone(seen["Africa/Cairo"].in_work_hours)   # no window was given

    def test_a_meeting_that_runs_past_the_end_of_the_window_does_not_fit(self):
        plan = meeting.plan("2026-07-15 15:30", "Europe/London", 120)
        seen = {view.zone: view for view in meeting.views(plan, [], {"Europe/London": (9, 17)})}
        self.assertFalse(seen["Europe/London"].in_work_hours)

    def test_an_unknown_zone_in_the_list_is_refused_by_name(self):
        with self.assertRaises(z.ZoneError):
            meeting.views(self.plan, ["Mars/Olympus"])


if __name__ == "__main__":
    unittest.main()
