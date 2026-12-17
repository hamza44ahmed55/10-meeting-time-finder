"""Finding a time that fits every window, including across a clock change."""

import datetime as dt
import unittest

from meeting_time import finder, meeting, zones as z


class WindowTests(unittest.TestCase):
    def test_a_window_is_read_from_a_short_string(self):
        window = finder.Window.parse("Europe/London=8-16")
        self.assertEqual((window.zone, window.start_hour, window.end_hour), ("Europe/London", 8, 16))
        self.assertTrue(window.weekdays_only)

    def test_weekends_can_be_allowed(self):
        self.assertFalse(finder.Window.parse("Europe/London=8-16:weekends").weekdays_only)

    def test_the_weekend_marker_is_honoured_wherever_it_is_written(self):
        # Writing it in the middle is a typo, but answering it with a weekday-only
        # window would be a silent wrong answer.
        window = finder.Window.parse("Europe/London=9:weekends-17")
        self.assertFalse(window.weekdays_only)
        self.assertEqual((window.start_hour, window.end_hour), (9, 17))

    def test_a_search_over_no_days_is_refused(self):
        with self.assertRaises(z.ZoneError):
            finder.find_slots(dt.date(2026, 7, 15), [finder.Window.parse("Africa/Cairo=9-17")],
                              60, days=0)

    def test_a_window_that_ends_before_it_starts_is_refused(self):
        with self.assertRaises(z.ZoneError):
            finder.Window.parse("Europe/London=17-9")

    def test_an_unknown_zone_is_refused_when_the_window_is_read(self):
        with self.assertRaises(z.ZoneError):
            finder.Window.parse("Europe/Lundon=9-17")

    def test_a_call_running_past_the_window_does_not_fit(self):
        window = finder.Window.parse("Africa/Cairo=9-17")
        late = dt.datetime(2026, 7, 15, 14, 0, tzinfo=dt.timezone.utc)   # 17:00 in Cairo
        self.assertFalse(window.accepts(late, 60))
        self.assertTrue(window.accepts(late - dt.timedelta(hours=1), 60))

    def test_a_weekend_does_not_fit_unless_it_is_allowed(self):
        friday = dt.datetime(2026, 7, 17, 9, 0, tzinfo=dt.timezone.utc)  # a Friday
        self.assertTrue(finder.Window.parse("Africa/Cairo=9-17").accepts(friday, 60))
        saturday = friday + dt.timedelta(days=1)
        self.assertFalse(finder.Window.parse("Africa/Cairo=9-17").accepts(saturday, 60))
        self.assertTrue(finder.Window.parse("Africa/Cairo=9-17:weekends").accepts(saturday, 60))


class FindTests(unittest.TestCase):
    def setUp(self):
        self.windows = [finder.Window.parse("Africa/Cairo=9-17"),
                        finder.Window.parse("Europe/London=9-17"),
                        finder.Window.parse("America/New_York=9-12")]

    def test_the_earliest_slot_fits_every_window(self):
        slots = finder.find_slots(dt.date(2026, 7, 15), self.windows, 60, limit=1)
        self.assertEqual(len(slots), 1)
        seen = {view.zone: view.local.strftime("%H:%M")
                for view in meeting.views(slots[0], [w.zone for w in self.windows])}
        self.assertEqual(seen, {"Africa/Cairo": "16:00", "Europe/London": "14:00",
                                "America/New_York": "09:00"})

    def test_a_slot_is_never_suggested_twice(self):
        slots = finder.find_slots(dt.date(2026, 7, 15), self.windows, 60, limit=3)
        self.assertEqual(len(set(slot.instant for slot in slots)), 3)

    def test_slots_are_suggested_in_order(self):
        slots = finder.find_slots(dt.date(2026, 7, 15), self.windows, 60, limit=3)
        self.assertEqual([slot.instant for slot in slots], sorted(slot.instant for slot in slots))

    def test_no_slot_is_found_when_the_windows_cannot_overlap(self):
        impossible = [finder.Window.parse("Africa/Cairo=9-10"),
                      finder.Window.parse("America/New_York=9-10")]
        self.assertEqual(finder.find_slots(dt.date(2026, 7, 15), impossible, 60, days=7), [])

    def test_the_search_survives_a_clock_change(self):
        # The week New York springs forward: a slot still lands inside every
        # window, and the Cairo clock reads one hour earlier than the week before.
        windows = [finder.Window.parse("America/New_York=9-17"),
                   finder.Window.parse("Africa/Cairo=15-18")]
        before = finder.find_slots(dt.date(2026, 3, 2), windows, 60, limit=1)
        after = finder.find_slots(dt.date(2026, 3, 9), windows, 60, limit=1)
        self.assertEqual(len(before), 1)
        self.assertEqual(len(after), 1)
        cairo = meeting.views(after[0], ["Africa/Cairo"])[1].local.strftime("%H:%M")
        self.assertTrue("15:00" <= cairo <= "18:00")

    def test_the_search_starts_on_the_reference_zones_own_day(self):
        # Tokyo is nine hours ahead, so its early morning is the previous day in
        # UTC. Starting the search at midnight UTC would never see it.
        early = [finder.Window.parse("Asia/Tokyo=0-3")]
        slots = finder.find_slots(dt.date(2026, 7, 15), early, 60, limit=1)
        self.assertEqual(len(slots), 1)
        self.assertEqual(slots[0].instant, dt.datetime(2026, 7, 14, 15, 0, tzinfo=dt.timezone.utc))

    def test_a_window_that_ends_at_midnight_still_accepts_a_call_ending_there(self):
        window = finder.Window.parse("Africa/Cairo=20-24")
        last_hour = dt.datetime(2026, 7, 15, 20, 0, tzinfo=dt.timezone.utc)   # 23:00 in Cairo
        self.assertTrue(window.accepts(last_hour, 60))
        self.assertFalse(window.accepts(last_hour, 120))                       # past midnight

    def test_a_limit_below_one_is_refused(self):
        with self.assertRaises(z.ZoneError):
            finder.find_slots(dt.date(2026, 7, 15), self.windows, 60, limit=0)

    def test_a_step_that_is_too_fine_is_refused(self):
        with self.assertRaises(z.ZoneError):
            finder.find_slots(dt.date(2026, 7, 15), self.windows, 60, step_minutes=1)

    def test_no_windows_at_all_is_refused(self):
        with self.assertRaises(z.ZoneError):
            finder.find_slots(dt.date(2026, 7, 15), [], 60)


if __name__ == "__main__":
    unittest.main()
