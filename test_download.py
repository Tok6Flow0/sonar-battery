"""Offline regression tests for the public market data downloader."""

import hashlib
import io
import unittest
import zipfile
from datetime import date
from unittest.mock import patch

import download as d


class MarketDataTests(unittest.TestCase):
    def setUp(self):
        self.candle = [0, "100", "102", "99", "101", "42", d.BAR - 1]

    def test_rest_pages_exclude_cutoff(self):
        start = d.FIRST_BAR["ETHUSDT"]
        end = start + 1001 * d.BAR
        with patch.object(d, "fetch", return_value=b"[]") as get:
            list(d.rest_rows("ETHUSDT", "klines", start, end))
        first, second = sorted(call.args[1] for call in get.call_args_list)
        self.assertIn("symbol=ETHUSDT&interval=3m", first)
        self.assertIn(f"endTime={end - d.BAR - 1}&", first)
        self.assertIn(f"startTime={end - d.BAR}&endTime={end - 1}&", second)

    def test_archive_replacements_use_only_checked_dates(self):
        t = d.midnight(date(2020, 1, 1))
        current = (t, "100", "102", "99", "101", "42")
        old = [t, "100", "100", "100", "100", "0", t + d.BAR - 1]
        next_row = [t + d.BAR, "101", "101", "101", "101", "0", t + 2 * d.BAR - 1]
        with patch.dict(d.FIRST_BAR, BTCUSDT=t), patch.object(d, "rest_rows", return_value=[]), \
             patch.object(d, "archived_rows", return_value=[old, next_row]), \
             patch.object(d, "reviewed_rows", return_value=[current]), \
             patch.object(d, "midnight", side_effect=[t] + [t + 2 * d.BAR] * 3), \
             patch("builtins.print"):
            rows = list(d.candles("BTCUSDT", date(2020, 2, 1)))
        self.assertEqual(rows, [current, tuple(next_row[:6])])

    def test_archive_checksum(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("BTCUSDT-3m-2020-01.csv", b"test")
        raw = data.getvalue()
        digest = hashlib.sha256(raw).hexdigest().encode()
        with patch.object(d, "fetch", side_effect=[digest, raw, digest, raw + b"x"]):
            self.assertEqual(d.archive_month("BTCUSDT", "2020-01"), "test")
            with self.assertRaisesRegex(ValueError, "Checksum"):
                d.archive_month("BTCUSDT", "2020-01")

    def test_price_validity_and_flat_zero_volume_candles(self):
        flat = [0, "100", "100", "100", "100", "0", d.BAR - 1]
        self.assertEqual(list(d.checked_candles([flat], 0, d.BAR)), [tuple(flat[:6])])
        for i, value in [(1, "103"), (3, "0"), (4, "NaN"), (5, "0"), (5, "-1"), (6, d.BAR)]:
            row = self.candle.copy()
            row[i] = value
            with self.subTest(i=i), self.assertRaises(ValueError):
                list(d.checked_candles([row], 0, d.BAR))

    def test_no_missing_duplicate_or_extra_bars(self):
        for rows in [[], [self.candle], [self.candle] * 2]:
            with self.assertRaises(ValueError):
                list(d.checked_candles(rows, 0, 2 * d.BAR))
        with self.assertRaises(ValueError):
            list(d.checked_candles([self.candle], 0, 0))

    @staticmethod
    def rate(ts, mark=""):
        return {"symbol": "BTCUSDT", "fundingTime": ts, "fundingRate": "-0.0001", "markPrice": mark}

    def test_funding_cutoff_lag_and_price_source(self):
        t = d.USABLE_FROM
        s = d.INTERVAL
        rows = [self.rate(t - s), self.rate(t + 47), self.rate(t + s, "105")]
        with patch.dict(d.FIRST_RATE, BTCUSDT=t - s):
            events = list(d.checked_funding("BTCUSDT", rows, {t: "102", t + s: "106"}, t + 2 * s))
        self.assertEqual(events, [(t, "-0.0001", "102", False), (t + s, "-0.0001", "105", True)])

    def test_reject_missing_marks_wrong_symbol_or_gaps(self):
        t = d.USABLE_FROM
        with patch.dict(d.FIRST_RATE, BTCUSDT=t, ETHUSDT=t):
            for rows in [[], [self.rate(t)], [self.rate(t, "0")], [self.rate(t + 1000, "1")],
                         [self.rate(t, "1"), self.rate(t, "1")]]:
                with self.assertRaises(ValueError):
                    list(d.checked_funding("BTCUSDT", rows, {}, t + d.INTERVAL))
            with self.assertRaises(ValueError):
                list(d.checked_funding("ETHUSDT", [self.rate(t, "10")], {}, t + d.INTERVAL))

    def test_hashes_cover_header_and_line_endings(self):
        payload, summary = d.encode_csv(["t", "x"], [(0, "100.00")])
        self.assertEqual(payload, b"t,x\n0,100.00\n")
        d.check_hashes({"test": payload}, {"test": summary})
        with self.assertRaises(ValueError):
            d.check_hashes({"test": payload.rstrip()}, {"test": summary})


if __name__ == "__main__":
    unittest.main()
