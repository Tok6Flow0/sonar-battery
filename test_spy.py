"""Offline checks for the trading calendar, input validation and OHLCV aggregation."""

import json
import unittest
from datetime import datetime, timezone

import download_spy as spy


class SpyTests(unittest.TestCase):
    def setUp(self):
        opening = datetime(2024, 3, 11, 13, 30, tzinfo=timezone.utc)
        self.calendar = [("20240311", opening, 3)]
        self.minutes = [
            dict(iminu=f"20240311133{i}00", idte="20240311", itick=str(i + 1),
                 popn="100.0", phgh="102", plow="99", pcls="101", pvol="30.1")
            for i in range(3)
        ]

    def test_calendar_matches_manifest(self):
        calendar = list(spy.sessions())
        report = json.loads(spy.REFERENCE.read_text(encoding="utf-8"))
        self.assertEqual(len(calendar), 504)
        self.assertEqual(sum(n == 210 for _, _, n in calendar), 6)
        self.assertEqual(sum(n for _, _, n in calendar), report["source_rows"])
        self.assertEqual(sum(n // 3 for _, _, n in calendar), report["bars.csv"]["rows"])

    def test_holidays_early_close_and_dst(self):
        sessions = {day: (start.strftime("%H%M"), n) for day, start, n in spy.sessions()}
        self.assertNotIn("20250109", sessions)
        self.assertNotIn("20250704", sessions)
        self.assertEqual(sessions["20250703"], ("1330", 210))
        self.assertEqual(sessions["20251128"], ("1430", 210))
        self.assertEqual(sessions["20260306"], ("1430", 390))
        self.assertEqual(sessions["20260309"], ("1330", 390))

    def test_three_minutes(self):
        self.minutes[0]["popn"] = "99.5"
        self.minutes[1].update(phgh="104.1", plow="98")
        self.minutes[2].update(pcls="102", pvol="20.012345")
        result = list(spy.bars(self.minutes, self.calendar))
        self.assertEqual(result, [(1710163800000, "99.5", "104.1", "98", "102", "80.212345")])

    def test_gaps_duplicates_out_of_order_and_extra_rows(self):
        a, b, c = self.minutes
        for records in ([a, b], [a, a, c], [c, b, a], [a, b, c, c]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                list(spy.bars(records, self.calendar))

    def test_bad_price_volume_or_session(self):
        for values in ({"phgh": "99"}, {"plow": "0"}, {"pcls": "NaN"},
                       {"pvol": "0"}, {"pvol": "Infinity"}, {"itick": "3"}, {"idte": "20240312"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                list(spy.bars([self.minutes[0] | values, *self.minutes[1:]], self.calendar))

    def test_checksum_mismatch(self):
        with self.assertRaises(ValueError):
            spy.verify(b"changed data", "0" * 64, "source")


if __name__ == "__main__":
    unittest.main()
