# -*- coding: utf-8 -*-
"""Scoring for the Kronos research layer, tested without torch.

The point of these tests is that the comparison against persistence is
arithmetic, not opinion: if a forecast equals the last close it must score
exactly the same MAPE as persistence, and a perfect forecast must score zero.
"""
from __future__ import annotations

import unittest

from hs import kronos_forecast as kf


class ScoreTests(unittest.TestCase):
    def test_perfect_forecast_scores_zero(self):
        actual = [[101.0, 102.0], [103.0, 104.0]]
        out = kf.score(actual, actual, [100.0, 102.0], horizons=(1, 2))
        for h in (1, 2):
            self.assertAlmostEqual(out["horizons"][h]["kronos_mape"], 0.0)
            self.assertEqual(out["horizons"][h]["direction_accuracy"], 1.0)
        self.assertEqual(out["verdict"], "beats persistence at every horizon")

    def test_forecast_equal_to_last_close_matches_persistence(self):
        actual = [[101.0, 104.0], [99.0, 98.0]]
        last = [100.0, 100.0]
        forecast = [[last[0]] * 2, [last[1]] * 2]
        out = kf.score(actual, forecast, last, horizons=(1, 2))
        for h in (1, 2):
            row = out["horizons"][h]
            self.assertAlmostEqual(row["kronos_mape"], row["persistence_mape"])
        self.assertEqual(out["verdict"], "loses to persistence at every horizon")

    def test_signals_need_to_clear_the_cost(self):
        out = kf.score([[100.1]], [[100.5]], [100.0], horizons=(1,), cost=0.002)
        row = out["horizons"][1]
        self.assertEqual(row["signals_over_cost"], 1)
        self.assertEqual(row["signal_hit_rate"], 0.0)
        self.assertIsNone(row["mean_signal_return"])

    def test_cost_clearing_win_is_counted(self):
        out = kf.score([[101.0]], [[101.5]], [100.0], horizons=(1,), cost=0.002)
        row = out["horizons"][1]
        self.assertEqual(row["signal_hit_rate"], 1.0)
        self.assertAlmostEqual(row["mean_signal_return"], 0.01, places=6)

    def test_empty_input_is_reported_not_crashed(self):
        self.assertEqual(kf.score([], [], [])["status"], "no dates")


class AvailabilityTests(unittest.TestCase):
    def test_available_returns_a_reason_when_it_cannot_run(self):
        ok, message = kf.available()
        self.assertIsInstance(ok, bool)
        self.assertTrue(message)


if __name__ == "__main__":
    unittest.main()
