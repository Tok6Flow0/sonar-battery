"""Reconcile outputs offline, including with a fresh clone containing no raw candles."""

import csv
import json
import unittest
from collections import Counter
from math import fsum

from backtest import render
from simulation import CAPITAL, NOTIONAL
from sonar import DEFAULT, ROOT

# Independent counts from the pinned inputs, in the order used below.
COUNTS = {
    "spy": (465, 1925, 1743, 348, 313, 302),
    "btcusdt": (5532, 36525, 33449, 4765, 4571, 4570),
    "ethusdt": (6787, 37890, 34886, 5654, 5424, 5424),
}


def read_csv(folder, name):
    with (folder / name).open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


class Reports(unittest.TestCase):
    def test_confirmations_volume_and_entry_times(self):
        for market, expected in COUNTS.items():
            with self.subTest(market=market):
                folder = ROOT / "reports" / market
                eligible = {}
                counts = Counter()
                for row in read_csv(folder, "events.csv"):
                    if row["event"] == "ignition":
                        counts["warning"] += 1
                        self.assertLess(float(row["tension"]), 0.8)
                        self.assertGreater(float(row["relative_volume"]), 1.2)
                        continue
                    counts["fire"] += 1
                    side = {"bull_fire": 1, "bear_fire": -1}[row["event"]]
                    aligned = side == int(row["saved_bias"])
                    self.assertEqual(aligned, row["agreement"] == "confirmed")
                    verified = row["ignition_verified"] == "1"
                    counts["aligned"] += aligned
                    counts["prior"] += verified
                    self.assertEqual(aligned and verified, row["default_signal"] == "1")
                    if aligned and verified:
                        eligible[row["bar_close_utc"]] = "long" if side > 0 else "short"
                trades = list(read_csv(folder, "trades.csv"))
                self.assertEqual((counts["warning"], counts["fire"], counts["aligned"],
                                  counts["prior"], len(eligible), len(trades)), expected)
                previous = ""
                for trade in trades:
                    entry, end = trade["entry_utc"], trade["exit_bar_end_utc"]
                    self.assertEqual(eligible.pop(entry), trade["side"])
                    self.assertLessEqual(previous, entry)
                    self.assertLess(entry, end)
                    if market == "spy":
                        self.assertEqual(entry[:10], end[:10])
                    previous = end

    def test_ledger_equity_and_summary(self):
        for market in COUNTS:
            with self.subTest(market=market):
                folder = ROOT / "reports" / market
                report = json.loads((folder / "summary.json").read_text())
                self.assertEqual(render(report), (folder / "README.md").read_text(encoding="utf-8"))
                self.assertEqual(report["default"], DEFAULT)
                for row in report["runs"].values():
                    metrics = row["metrics"]
                    signals = report["study"][row["filter"]]["signals"]
                    self.assertEqual(signals, metrics["trades"] + sum(metrics["skipped"].values()))
                    self.assertEqual(metrics["trades"], sum(metrics["exit_counts"].values()))
                    gross = metrics["gross_after_slippage"]
                    self.assertAlmostEqual(metrics["net"], gross + metrics["funding_cashflow"]
                                           - metrics["fees_paid"], places=6)
                base = report["runs"][DEFAULT]["metrics"]
                profits = []
                for t in read_csv(folder, "trades.csv"):
                    d = 1 if t["side"] == "long" else -1
                    gross = d * NOTIONAL * (float(t["exit"]) / float(t["entry"]) - 1)
                    net = gross - float(t["fees"]) + float(t["funding_cashflow"])
                    self.assertAlmostEqual(net, float(t["net"]), places=6)
                    profits.append(float(t["net"]))
                self.assertAlmostEqual(fsum(profits), base["net"], places=5)
                last = list(read_csv(folder, "equity.csv"))[-1]
                self.assertAlmostEqual(float(last["closing_equity"]), CAPITAL + base["net"], places=6)


if __name__ == "__main__":
    unittest.main()
