# -*- coding: utf-8 -*-
"""Walk-forward parameter selection.

The property that matters: parameters are chosen only on bars before the test
block, the test block is untouched by that choice, and the result always carries
the fixed-parameter and buy-and-hold comparisons that decide whether selection
was worth anything.
"""
from __future__ import annotations

import math
import unittest
from datetime import date, timedelta

from hs import walkforward_params
from hs.prices import Bar, PriceSeries


def make_series(n=1200, start=100.0):
    bars = []
    day = date(2015, 1, 1)
    for i in range(n):
        # a trend with a cycle, so trades happen in every block
        close = start * (1 + 0.0004 * i) * (1 + 0.08 * math.sin(i / 40.0))
        bars.append(Bar(date=(day + timedelta(days=i)).isoformat(),
                        open=close, high=close * 1.01, low=close * 0.99, close=close,
                        adjclose=close, volume=1_000 + i))
    return PriceSeries(symbol="TEST", currency="USD", exchange="NYSE", timezone="UTC", bars=bars)


class WalkForwardTests(unittest.TestCase):
    def test_folds_are_contiguous_and_ordered(self):
        result = walkforward_params.walk_forward(make_series(), folds=3)
        self.assertEqual(result["status"], "ok")
        for fold in result["folds"]:
            self.assertLess(fold["train_end"], fold["test_start"])
        starts = [fold["test_start"] for fold in result["folds"]]
        self.assertEqual(starts, sorted(starts))

    def test_chosen_params_come_from_the_grid(self):
        result = walkforward_params.walk_forward(make_series(), strategy_id="breakout_20d_volume", folds=2)
        self.assertEqual(result["status"], "ok")
        grid = walkforward_params.GRIDS["breakout_20d_volume"]
        for fold in result["folds"]:
            for key, value in fold["chosen_params"].items():
                self.assertIn(value, grid[key])

    def test_every_fold_reports_both_comparisons(self):
        result = walkforward_params.walk_forward(make_series(), folds=3)
        for fold in result["folds"]:
            self.assertIn("test_return_default", fold)
            self.assertIn("test_return_buy_hold", fold)
            self.assertIsInstance(fold["selection_helped"], bool)

    def test_short_history_is_reported_not_crashed(self):
        result = walkforward_params.walk_forward(make_series(n=200), folds=4)
        self.assertEqual(result["status"], "not enough history")

    def test_unknown_strategy_is_named(self):
        result = walkforward_params.walk_forward(make_series(), strategy_id="nope")
        self.assertEqual(result["status"], "unknown strategy")


if __name__ == "__main__":
    unittest.main()
