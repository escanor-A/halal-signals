# -*- coding: utf-8 -*-
"""The trend baseline in the walk-forward report (hs/ml/evaluate.py).

A model that beats "the average day" has not shown anything if a plain SMA200
filter also beats it. These tests keep that comparison in the output and check
the number is computed from the same test block the model was scored on.
"""
from __future__ import annotations

import unittest

from hs.ml import evaluate


def _design(n, above):
    # Two columns: a constant, and the above_sma200 flag.
    return [[1.0, 1.0 if above[i] else 0.0] for i in range(n)]


class TrendBaselineTests(unittest.TestCase):
    def _data(self, n=600):
        above = [(i % 2 == 0) for i in range(n)]
        X = _design(n, above)
        # Label and return follow the flag, so the baseline is easy to predict.
        y = [1 if above[i] else 0 for i in range(n)]
        fwd = [0.02 if above[i] else -0.01 for i in range(n)]
        dates = [f"2024-01-{i:03d}" for i in range(n)]
        return X, y, fwd, dates

    def test_sma200_baseline_is_reported_when_named(self):
        X, y, fwd, dates = self._data()
        out = evaluate.walk_forward(X, y, fwd, dates, n_folds=3, horizon=5, names=["const", "above_sma200"])
        self.assertEqual(out["status"], "ok")
        self.assertIsNotNone(out["mean_sma200_return"])
        for fold in out["folds"]:
            self.assertIn("sma200_return", fold)
            self.assertGreater(fold["sma200_share"], 0.45)
            self.assertLess(fold["sma200_share"], 0.55)

    def test_baseline_is_absent_when_the_column_is_not_named(self):
        X, y, fwd, dates = self._data()
        out = evaluate.walk_forward(X, y, fwd, dates, n_folds=3, horizon=5)
        self.assertIsNone(out["mean_sma200_return"])
        self.assertIn("Price and volume features only", out["caveats"][1])

    def test_store_features_change_the_caveat(self):
        X, y, fwd, dates = self._data()
        out = evaluate.walk_forward(X, y, fwd, dates, n_folds=3, horizon=5,
                                    names=["const", "above_sma200", "has_report"])
        self.assertIn("snapshot store", out["caveats"][1])


if __name__ == "__main__":
    unittest.main()
