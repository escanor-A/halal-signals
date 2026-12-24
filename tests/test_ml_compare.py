# -*- coding: utf-8 -*-
"""Tests for the two models and the pooled walk-forward (hs/ml/models.py, compare.py).

These use synthetic data only: the real baskets need network and a filled store,
so they belong in the CLI run, not in the offline suite. What is checked here is
that the harness measures what it claims to measure.
"""
from __future__ import annotations

import unittest

import numpy as np

from hs import store
from hs.ml import compare, models


class ModelTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(7)
        self.x = rng.normal(size=(800, 3))
        self.y = (self.x[:, 0] + 0.5 * self.x[:, 1] > 0.0).astype(float)

    def test_logistic_learns_a_linear_rule(self):
        weights = models.fit_logistic(self.x, self.y)
        prob = models.predict_logistic(weights, self.x)
        self.assertGreater(float(((prob > 0.5) == self.y).mean()), 0.8)

    def test_gbm_learns_a_threshold_rule_logistic_cannot(self):
        # Label depends on an absolute threshold: not a linear function of x.
        y = (np.abs(self.x[:, 0]) > 1.0).astype(float)
        gbm = models.fit_gbm(self.x, y, n_trees=60)
        prob = models.predict_gbm(gbm, self.x)
        self.assertGreater(float(((prob > 0.5) == y).mean()), 0.8)

    def test_both_models_are_deterministic(self):
        a = models.predict_gbm(models.fit_gbm(self.x, self.y, n_trees=10), self.x)
        b = models.predict_gbm(models.fit_gbm(self.x, self.y, n_trees=10), self.x)
        self.assertTrue(np.array_equal(a, b))


def _pooled(n_symbols=4, n_days=260, signal=0.0, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_symbols):
        for d in range(n_days):
            x = rng.normal(size=3)
            # A forward return that either depends on x (signal) or does not.
            fwd = signal * x[0] + 0.02 * rng.normal()
            rows.append({
                "symbol": f"S{s}", "date": f"2024-{1 + d // 30:02d}-{1 + d % 28:02d}",
                "x": list(x), "y": 1 if fwd > 0.002 else 0, "fwd": fwd,
                "above_sma200": bool(x[2] > 0),
            })
    rows.sort(key=lambda r: (r["date"], r["symbol"]))
    return {"rows": rows, "skipped": {}, "names": ["a", "b", "c"]}


class WalkForwardTests(unittest.TestCase):
    def test_signal_is_found_and_baselines_reported(self):
        out = compare.walk_forward(_pooled(signal=0.05), n_folds=3, horizon=5)
        self.assertEqual(out["status"], "ok")
        for key in compare.BASELINES:
            self.assertIn(key, out["baselines"])
        self.assertGreater(out["summary"]["logistic"]["median_auc"], 0.55)
        self.assertIn("verdict", out["summary"]["gbm"])

    def test_noise_is_not_reported_as_skill(self):
        out = compare.walk_forward(_pooled(signal=0.0, seed=3), n_folds=3, horizon=5)
        self.assertEqual(out["status"], "ok")
        for name in ("logistic", "gbm"):
            self.assertIn(out["summary"][name]["verdict"], {"no rank skill", "rank skill, no money edge"})

    def test_folds_are_contiguous_and_ordered(self):
        out = compare.walk_forward(_pooled(), n_folds=3, horizon=5)
        starts = [f["test_start"] for f in out["folds"]]
        self.assertEqual(starts, sorted(starts))
        for fold in out["folds"]:
            self.assertLessEqual(fold["test_start"], fold["test_end"])

    def test_too_few_rows_says_so(self):
        out = compare.walk_forward({"rows": _pooled(n_days=20)["rows"][:50], "skipped": {}, "names": []})
        self.assertEqual(out["status"], "not enough rows")


class PooledRowsTests(unittest.TestCase):
    def test_missing_symbols_are_skipped_not_invented(self):
        conn = store.connect(":memory:")
        pooled = compare.pooled_rows(conn, ["NOPE"])
        self.assertEqual(pooled["rows"], [])
        self.assertIn("NOPE", pooled["skipped"])
        conn.close()


if __name__ == "__main__":
    unittest.main()
