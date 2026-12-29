# -*- coding: utf-8 -*-
"""Dividend-by-dividend purification.

The screen used to report one number for the last twelve months. These tests pin
the newer behaviour: each payment is purified on its own date, the yearly totals
add up, and an unknown interest share makes the amount unknown rather than zero.
"""
from __future__ import annotations

import unittest

from hs import purification
from hs.fundamentals import Fundamentals
from hs.prices import Bar, Dividend, PriceSeries


def make_fund(**fields):
    fund = Fundamentals(symbol="TEST", provider="synthetic", currency="USD")
    for key, value in fields.items():
        if value is None:
            fund.missing[key] = "not supplied"
        else:
            fund.set(key, value, "USD", "synthetic fixture")
    return fund


def make_series(dividends, last="2026-12-20"):
    bars = [Bar(date="2026-01-02", open=100, high=100, low=100, close=100, adjclose=100, volume=1),
            Bar(date=last, open=100, high=100, low=100, close=100, adjclose=100, volume=1)]
    return PriceSeries(symbol="TEST", currency="USD", exchange="NYSE", timezone="UTC",
                       bars=bars, dividends=[Dividend(date=d, amount=a) for d, a in dividends])


class EventTests(unittest.TestCase):
    def setUp(self):
        # interest income 10 on revenue 990 -> 1% non-permissible
        self.fund = make_fund(revenue=990.0, interest_income=10.0)
        self.series = make_series([
            ("2026-02-10", 0.20), ("2026-05-10", 0.20), ("2026-08-10", 0.25), ("2026-11-10", 0.25),
            ("2025-11-10", 0.50),
        ])

    def test_each_payment_is_purified_on_its_own_date(self):
        result = purification.dividend_events(self.series, self.fund, shares=1_000.0, year="2026")
        self.assertEqual(len(result["events"]), 4)
        first = result["events"][0]
        self.assertEqual(first.date, "2026-02-10")
        self.assertAlmostEqual(first.ratio, 0.01, places=6)
        self.assertAlmostEqual(first.purification_per_share, 0.002, places=6)
        self.assertAlmostEqual(first.amount_to_purify, 2.0, places=6)

    def test_yearly_totals_add_up(self):
        result = purification.dividend_events(self.series, self.fund, shares=1_000.0, year="2026")
        row = result["by_year"]["2026"]
        self.assertEqual(row["count"], 4)
        self.assertAlmostEqual(row["dividends"], 900.0)   # 0.90 per share x 1000
        self.assertAlmostEqual(row["purified"], 9.0)      # 1% of 900
        self.assertTrue(row["complete"])

    def test_year_filter_excludes_other_years(self):
        result = purification.dividend_events(self.series, self.fund, shares=1_000.0, year="2025")
        self.assertEqual(len(result["events"]), 1)
        self.assertEqual(list(result["by_year"]), ["2025"])

    def test_unknown_ratio_is_unknown_not_zero(self):
        fund = make_fund(revenue=990.0, interest_income=None)
        result = purification.dividend_events(self.series, fund, shares=1_000.0, year="2026")
        self.assertEqual(result["status"], "unknown")
        self.assertTrue(all(event.amount_to_purify is None for event in result["events"]))
        self.assertFalse(result["by_year"]["2026"]["complete"])

    def test_no_dividends_says_empty(self):
        series = make_series([])
        result = purification.dividend_events(series, self.fund, shares=10.0, year="2026")
        self.assertEqual(result["status"], "empty")
        self.assertEqual(result["events"], [])


if __name__ == "__main__":
    unittest.main()
