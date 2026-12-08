"""Tests for cron_explainer (run with: python -m unittest)."""

import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cron_explainer import Cron, CronError, parse_field, main  # noqa: E402


class ParseTests(unittest.TestCase):
    def test_star_step(self):
        self.assertEqual(parse_field("*/15", 0), [0, 15, 30, 45])

    def test_range_and_list(self):
        self.assertEqual(parse_field("1-3,10", 1), [1, 2, 3, 10])

    def test_names(self):
        self.assertEqual(parse_field("mon-fri", 4), [1, 2, 3, 4, 5])
        self.assertEqual(parse_field("jan,dec", 3), [1, 12])

    def test_sunday_seven(self):
        self.assertEqual(parse_field("7", 4), [0])

    def test_start_with_step(self):
        self.assertEqual(parse_field("5/20", 0), [5, 25, 45])

    def test_errors(self):
        for bad in ["60 * * * *", "* * * *", "5-1 * * * *", "*/0 * * * *", "x * * * *"]:
            with self.assertRaises(CronError, msg=bad):
                Cron(bad)


class ExplainTests(unittest.TestCase):
    def test_every_minute(self):
        self.assertEqual(Cron("* * * * *").explain(), "Every minute.")

    def test_weekday_office_hours(self):
        self.assertEqual(Cron("*/15 9-17 * * mon-fri").explain(),
                         "Every 15 minutes between 09:00 and 17:59 on weekdays.")
        text = Cron("30 9 * * 1-5").explain()
        self.assertEqual(text, "At 09:30 on weekdays.")

    def test_macro(self):
        self.assertEqual(Cron("@monthly").explain(), "At 00:00 on day 1 of the month.")

    def test_months(self):
        self.assertEqual(Cron("0 12 1 jan,jul *").explain(),
                         "At 12:00 on day 1 of the month in January and July.")


class NextRunTests(unittest.TestCase):
    START = datetime(2026, 12, 8, 10, 7)  # a Tuesday

    def test_every_15(self):
        runs = Cron("*/15 * * * *").next_runs(self.START, 3)
        self.assertEqual([d.minute for d in runs], [15, 30, 45])

    def test_weekend(self):
        runs = Cron("0 8 * * sat,sun").next_runs(self.START, 2)
        self.assertEqual(runs, [datetime(2026, 12, 12, 8, 0), datetime(2026, 12, 13, 8, 0)])

    def test_dom_or_dow(self):
        # Day 10 OR any Friday -> Thu 10th, Fri 11th
        runs = Cron("0 0 10 * fri").next_runs(self.START, 2)
        self.assertEqual(runs, [datetime(2026, 12, 10), datetime(2026, 12, 11)])

    def test_leap_day(self):
        runs = Cron("0 0 29 2 *").next_runs(self.START, 1)
        self.assertEqual(runs, [datetime(2028, 2, 29)])

    def test_impossible_date(self):
        self.assertEqual(Cron("0 0 31 2 *").next_runs(self.START, 1), [])


class CliTests(unittest.TestCase):
    def test_bad_expression_exit_code(self):
        self.assertEqual(main(["99 * * * *"]), 2)

    def test_ok(self):
        self.assertEqual(main(["@daily", "--from", "2026-12-08T10:00", "-n", "1"]), 0)


if __name__ == "__main__":
    unittest.main()
