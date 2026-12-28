"""Small synthetic series exercise event transitions, accounting and execution order."""

import unittest
from dataclasses import replace
from math import sqrt

from backtest import describe, study
from simulation import BTC_CHANGE, CAPITAL, Model, cap_target, enter, simulate, step
from sonar import (BAR, DAY, DEFAULT, FUNDING, UNIT, Bar, Battery, check_bar,
                   detect, price)

CENT = UNIT // 100
CLEAN = Model(fee=0, slippage=0, funding=False)


def bar(i, o=100, h=101, low=99, c=100, v=1):
    return Bar(i * BAR, *(price(str(x)) for x in (o, h, low, c)), v)


class SignalTests(unittest.TestCase):
    def test_squeeze_saved_bias_and_warning_edge(self):
        b = Battery()
        b.update(0.48, 1.1, -1, -1)
        event = b.update(0.51, 1.21, -1, 1)
        self.assertEqual(event.side, 0)
        self.assertAlmostEqual(event.charge, 98)
        self.assertFalse(event.selected("All fires"))
        self.assertIsNone(b.update(0.54, 3, 1, 1))
        b.update(1, 2, -1, -1)
        e = b.update(1.05, 0.2, -1, 1)
        self.assertEqual((e.saved, e.current, e.length), (1, -1, 3))
        self.assertTrue(e.selected(DEFAULT))
        self.assertEqual(e.charge, 0)
        self.assertIsNone(b.update(1.09, 1, 1, 1))
        self.assertFalse(b.seen)

    def test_fire_does_not_require_ignition(self):
        b = Battery()
        b.update(0.5, 1, -1, 1)
        self.assertIsNone(b.update(0.7, 1.2, -1, 1))
        self.assertIsNone(b.update(0.8, 2, -1, 1))
        e = b.update(1.3, 0, 1, 1)
        self.assertTrue(e.selected("All fires"))
        self.assertFalse(e.aligned or e.verified or e.selected(DEFAULT))
        b.update(0.99, 1, -1, 1)
        self.assertTrue(b.update(1.01, 0, 1, -1).selected("Aligned"))

    def test_unverified_warning_and_split(self):
        b = Battery()
        b.update(0.1, None, 0, 0)
        self.assertEqual(b.update(0.4, None, 0, -1).charge, 100)
        e = b.update(1.2, 2, 1, 1)
        self.assertTrue(e.seen)
        self.assertFalse(e.aligned or e.selected("Prior ignition"))
        b.update(0.5, 1, 1, 1)
        b.update(0.55, 1.3, 1, 1)
        e = b.update(1.1, 0.9, -1, -1)
        self.assertTrue(e.selected("Prior ignition"))
        self.assertFalse(e.selected(DEFAULT))

    def test_equal_close_cross_and_new_squeeze_clear_history(self):
        for crossed in (True, False):
            b = Battery()
            b.update(0.5, 1, 1, 1)
            b.update(0.55, 3, 1, 1)
            self.assertIsNone(b.update(1.1 if crossed else 1, 1, 1, 0))
            self.assertEqual(b.seen, not crossed)
            b.update(0.95, 1, 1, 1)
            self.assertFalse(b.update(1.1, 1, 1, 1).verified)

    def test_population_deviation_wilder_and_no_lookahead(self):
        flat = [bar(i, o=99.5) for i in range(199)]
        bars = flat + [bar(199, 100, 115, 100, 115)]
        e = detect(bars)[199]
        self.assertAlmostEqual(e.tension, 4 * 15 * sqrt(19) / 20 / (3 * (13 * 2 + 15) / 14))
        self.assertTrue(e.aligned)
        self.assertEqual(e, detect(bars + [bar(200, 15, 16, 14, 15)])[199])
        self.assertFalse(detect(flat[:-1] + [bar(198, 100, 115, 100, 115)]))

    def test_zero_atr_and_bad_inputs(self):
        self.assertFalse(detect([bar(i, 1, 1, 1, 1, 0) for i in range(210)]))
        for other in [bar(0), bar(2), bar(1, v=-1), bar(1, v=0), bar(1, h=98)]:
            with self.assertRaises(ValueError):
                check_bar(other, bar(0))
        self.assertEqual(price("510.415678"), 510415678)
        with self.assertRaises(ValueError):
            price("9.0000001")


class OrderTests(unittest.TestCase):
    def test_threshold_tick_change(self):
        self.assertEqual(step("btcusdt", BTC_CHANGE - BAR), CENT)
        self.assertEqual(step("btcusdt", BTC_CHANGE), 10 * CENT)
        self.assertEqual(step("ethusdt", BTC_CHANGE), CENT)
        self.assertEqual(step("spy", BTC_CHANGE), CENT)

    def test_long_short_stop_first_and_gap(self):
        for d in (1, -1):
            signal = bar(0)
            p = enter(0, d, signal, 100 * UNIT, CENT, CLEAN)
            self.assertEqual(p.stop, 100 * UNIT - d * 101 * CENT)
            self.assertEqual(p.target, 100 * UNIT + d * 202 * CENT)
            both = bar(1, 100, 104, 96)
            self.assertEqual(p.execution(both, 1, CENT, CLEAN), ("both_stop", p.stop - d * CENT))
            self.assertEqual(p.execution(both, 1, CENT, replace(CLEAN, target_first=True)),
                             ("both_target", p.target))
            worse = bar(1, 100 - d * 3, 104, 96)
            self.assertEqual(p.execution(worse, 1, CENT, CLEAN), ("gap_stop", worse.open - d * CENT))
            better = bar(1, 100 + d * 3, 104, 96)
            self.assertEqual(p.execution(better, 1, CENT, CLEAN), ("gap_target", p.target))

    def test_target_cap_uses_only_earlier_bars(self):
        bars = [bar(i, 100, 101.5, 98.5) for i in range(20)] + [bar(20), bar(21, 100, 150, 50)]
        for d in (1, -1):
            p = enter(20, d, bars[20], 100 * UNIT, CENT, CLEAN)
            cap_target(p, bars, CENT)
            self.assertTrue(p.capped)
            self.assertEqual(p.target, 100 * UNIT + d * 150 * CENT)
            cap_target(p, bars[:21], CENT)
        p = enter(20, 1, bars[20], 100 * UNIT, CENT, CLEAN)
        cap_target(p, [bar(i) for i in range(21)], CENT)
        self.assertFalse(p.capped)

    def test_price_grid_and_position_size(self):
        p = enter(0, 1, bar(0, low=99.995), 101 * UNIT, CENT, Model())
        self.assertEqual(p.stop, 9999 * CENT)
        self.assertEqual(p.target, 10002 * CENT)
        self.assertEqual(p.fill, 10103 * CENT)
        self.assertAlmostEqual(p.qty * p.fill / UNIT, 100)

    def test_funding_before_entries_and_exits(self):
        k = FUNDING // BAR
        bars = [bar(i) for i in (k - 2, k - 1, k)]
        for d in (1, -1):
            for signal in (0, 1):
                r = simulate(bars, {signal: d}, {FUNDING: (0.001, 102)}, "ethusdt", 0,
                             Model(slippage=0))
                fund = -d * 0.102 if signal == 0 else 0
                self.assertAlmostEqual(r.trades[0].net, fund - 0.1)
                self.assertAlmostEqual(r.equity[-1], CAPITAL + fund - 0.1)
                self.assertAlmostEqual(describe(r)["fees_paid"], 0.1)
        with self.assertRaises(KeyError):
            simulate(bars, {0: 1}, {}, "ethusdt", 0)

    def test_inactive_bars_and_time_limit(self):
        bars = [bar(i) for i in range(22)]
        r = simulate(bars, {0: 1, 1: -1, 20: 1, 21: 1}, {}, "ethusdt", 0, CLEAN)
        self.assertEqual([(t.last, t.reason) for t in r.trades], [(20, "time"), (21, "end")])
        self.assertEqual(dict(r.skipped), {"occupied": 1, "cutoff": 1})
        bars[20] = bar(20, 100, 100, 100, 100, 0)
        r = simulate(bars, {0: 1}, {}, "ethusdt", 0, CLEAN)
        self.assertEqual(r.trades[0].reason, "deferred_time")
        self.assertEqual(simulate(bars, {19: 1}, {}, "ethusdt", 0, CLEAN).skipped["no_volume"], 1)

    def test_spy_exit_and_forward_window(self):
        bars = [bar(0), bar(1, c=101), bar(DAY // BAR), bar(DAY // BAR + 1)]
        r = simulate(bars, {0: 1, 1: -1}, {}, "spy", 0)
        self.assertEqual(r.trades[0].reason, "session")
        self.assertEqual(r.skipped["session"], 1)
        self.assertEqual(study(bars, {0: 1}, 2)["n"], 0)
        self.assertEqual(study(bars, {0: 1}, 1)["mean_bps"], 100)
        with self.assertRaises(ValueError):
            simulate(bars, {0: 1}, {}, "btcusdt", 0, CLEAN)


if __name__ == "__main__":
    unittest.main()
