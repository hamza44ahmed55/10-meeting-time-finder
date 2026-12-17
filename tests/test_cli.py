"""The command line: what it prints, and the exit code a script can rely on."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from meeting_time import cli


def run(*argv):
    """Run one command, returning the exit code and what it printed."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class ShowTests(unittest.TestCase):
    def test_a_meeting_prints_every_zone_with_its_own_clock(self):
        code, out, _ = run("show", "--at", "2026-07-15 10:00", "--zone", "Africa/Cairo",
                           "--with", "Europe/London,America/New_York")
        self.assertEqual(code, 0)
        self.assertIn("Africa/Cairo", out)
        self.assertIn("2026-07-15 08:00", out)
        self.assertIn("2026-07-15 03:00", out)

    def test_the_json_carries_the_warnings_not_only_the_numbers(self):
        code, out, _ = run("show", "--at", "2026-03-08 12:00", "--zone", "America/New_York",
                           "--json")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["zones"][0]["day_hours"], 23)
        self.assertTrue(payload["zones"][0]["transition"]["forward"])
        self.assertEqual(payload["zones"][0]["offset"], "-04:00")

    def test_arabic_is_a_real_language_of_the_output(self):
        code, out, _ = run("show", "--at", "2026-07-15 10:00", "--zone", "Africa/Cairo",
                           "--lang", "ar")
        self.assertEqual(code, 0)
        self.assertIn("الاجتماع", out)

    def test_an_impossible_time_exits_two_with_a_sentence(self):
        code, out, err = run("show", "--at", "2026-03-08 02:30", "--zone", "America/New_York")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("never happens", err)

    def test_an_unknown_zone_exits_two(self):
        code, _, err = run("show", "--at", "2026-07-15 10:00", "--zone", "Africa/Kairo")
        self.assertEqual(code, 2)
        self.assertIn("unknown time zone", err)


class FindTests(unittest.TestCase):
    def test_a_slot_that_fits_everyone_exits_zero(self):
        code, out, _ = run("find", "--from", "2026-07-15", "--zones",
                           "Africa/Cairo=9-17,Europe/London=9-17,America/New_York=9-12",
                           "--count", "2")
        self.assertEqual(code, 0)
        self.assertIn("16:00", out)
        self.assertIn("09:00", out)

    def test_no_slot_at_all_exits_one(self):
        code, out, _ = run("find", "--from", "2026-07-15", "--zones",
                           "Africa/Cairo=9-10,America/New_York=9-10", "--days", "3")
        self.assertEqual(code, 1)
        self.assertIn("No time fits", out)

    def test_a_bad_window_exits_two(self):
        code, _, err = run("find", "--from", "2026-07-15", "--zones", "Africa/Cairo=17-9")
        self.assertEqual(code, 2)
        self.assertIn("before it ends", err)

    def test_a_bad_date_exits_two(self):
        code, _, err = run("find", "--from", "next tuesday", "--zones", "Africa/Cairo=9-17")
        self.assertEqual(code, 2)
        self.assertIn("2026-07-15", err)


class HelpTests(unittest.TestCase):
    def test_help_names_both_commands_and_the_exit_codes(self):
        code, out, _ = run("--help")
        self.assertEqual(code, 0)
        self.assertIn("show", out)
        self.assertIn("find", out)
        self.assertIn("exit", out)

    def test_an_unknown_command_exits_two(self):
        code, _, err = run("book")
        self.assertEqual(code, 2)
        self.assertIn("unknown command", err)


if __name__ == "__main__":
    unittest.main()
