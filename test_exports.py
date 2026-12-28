"""Offline checks of the actual public files. No market credentials or network access."""

import csv
import json
import unittest
from decimal import Decimal as D

from export_backtests import OUT, PRIMARY, ROOT, SERIES, main


def rows(name):
    with (OUT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class BacktestExports(unittest.TestCase):
    def test_exact_rebuild_and_source_integrity(self):
        main()

    def test_signals_and_months(self):
        months = rows("monthly.csv")
        for key, _, _, _, currency, _, _ in SERIES:
            with self.subTest(key=key):
                records = rows(key + ".csv")
                periods = [r for r in months if r["dataset"] == key]
                self.assertTrue(records and periods)
                self.assertEqual({r["record_type"] for r in records}, {"historical_simulation"})
                self.assertEqual({r["currency"] for r in records}, {currency})
                self.assertEqual(sum(int(r["closed_trades"]) for r in periods), len(records))
                for period in periods:
                    count = int(period["closed_trades"])
                    self.assertEqual(int(period["longs"]) + int(period["shorts"]), count)
                    self.assertEqual(sum(int(period[k]) for k in ("wins", "losses", "flat")), count)
                total = sum(D(r["net_pnl"]) for r in records)
                self.assertEqual(total, D(records[-1]["cumulative_closed_pnl"]))
                self.assertEqual(total, sum(D(r["closed_net_pnl"]) for r in periods))
                self.assertLessEqual(abs(total - sum(D(r["marked_net_change"]) for r in periods)), D("0.00001"))

    def test_flusso_links_only_baselines(self):
        manifest = json.loads((ROOT / "flusso.json").read_text())
        self.assertEqual(manifest["kind"], "prompt")
        self.assertEqual(manifest["evidence"], [
            {"mode": "signal", "trades": f"backtests/{key}.csv"} for key in PRIMARY
        ])
        self.assertEqual(set(PRIMARY), {r["market_key"] for r in rows("scenarios.csv")})


if __name__ == "__main__":
    unittest.main()
