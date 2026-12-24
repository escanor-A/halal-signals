# -*- coding: utf-8 -*-
"""Tests for the daily snapshot store (hs/store.py).

The point of these tests is the as-of rule: nothing filed after a date may be
visible on that date. If that breaks, every model result built on the store is
look-ahead and worthless.
"""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from hs import store


def bars(rows):
    return [SimpleNamespace(date=d, close=c, volume=v) for d, c, v in rows]


class PriceSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")

    def tearDown(self):
        self.conn.close()

    def test_roundtrip_and_idempotent_write(self):
        rows = [("2024-03-04", 31.5, 1000), ("2024-03-05", 32.0, 1200)]
        self.assertEqual(store.save_prices(self.conn, "2222.SR", bars(rows)), 2)
        self.assertEqual(store.save_prices(self.conn, "2222.SR", bars(rows)), 2)
        loaded = store.load_prices(self.conn, "2222.sr")
        self.assertEqual([r["date"] for r in loaded], ["2024-03-04", "2024-03-05"])
        self.assertAlmostEqual(loaded[1]["close"], 32.0)
        self.assertAlmostEqual(loaded[1]["volume"], 1200)

    def test_range_filter(self):
        store.save_prices(self.conn, "AAPL", bars([
            ("2024-01-02", 100, 1), ("2024-02-01", 110, 1), ("2024-03-01", 120, 1)]))
        got = store.load_prices(self.conn, "AAPL", start="2024-02-01", end="2024-02-28")
        self.assertEqual([r["date"] for r in got], ["2024-02-01"])

    def test_revised_close_replaces_old_row(self):
        store.save_prices(self.conn, "AAPL", bars([("2024-01-02", 100, 1)]))
        store.save_prices(self.conn, "AAPL", bars([("2024-01-02", 101, 2)]))
        got = store.load_prices(self.conn, "AAPL")
        self.assertEqual(len(got), 1)
        self.assertAlmostEqual(got[0]["close"], 101)


class FundamentalsAsOfTests(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        # FY2023 numbers filed 2024-02-14, FY2024 numbers filed 2025-02-13.
        store.save_fundamentals(self.conn, "AAPL", "2024-02-14",
                                {"fiscal_end": "2023-12-31", "total_debt": 100.0, "revenue": 380.0},
                                source="edgar")
        store.save_fundamentals(self.conn, "AAPL", "2025-02-13",
                                {"fiscal_end": "2024-12-31", "total_debt": 90.0, "revenue": 400.0},
                                source="edgar")

    def tearDown(self):
        self.conn.close()

    def test_no_look_ahead_before_first_filing(self):
        self.assertIsNone(store.fundamentals_as_of(self.conn, "AAPL", "2024-01-31"))

    def test_uses_the_report_public_on_that_day(self):
        got = store.fundamentals_as_of(self.conn, "AAPL", "2024-06-01")
        self.assertEqual(got["as_of"], "2024-02-14")
        self.assertAlmostEqual(got["revenue"], 380.0)

    def test_filing_day_itself_counts(self):
        got = store.fundamentals_as_of(self.conn, "AAPL", "2025-02-13")
        self.assertEqual(got["as_of"], "2025-02-13")

    def test_missing_field_stays_none_not_zero(self):
        got = store.fundamentals_as_of(self.conn, "AAPL", "2024-06-01")
        self.assertIsNone(got["interest_income"])


class FilingAndNewsTests(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")

    def tearDown(self):
        self.conn.close()

    def test_filings_respect_window_and_date(self):
        store.save_filing(self.conn, "AAPL", "2024-01-10", "4")
        store.save_filing(self.conn, "AAPL", "2024-03-01", "8-K")
        store.save_filing(self.conn, "AAPL", "2024-05-01", "10-Q")  # after the query date
        got = store.filings_as_of(self.conn, "AAPL", "2024-03-15", window_days=30)
        self.assertEqual([r["form"] for r in got], ["8-K"])
        wider = store.filings_as_of(self.conn, "AAPL", "2024-03-15", window_days=90)
        self.assertEqual([r["form"] for r in wider], ["8-K", "4"])

    def test_duplicate_filing_is_one_row(self):
        store.save_filing(self.conn, "AAPL", "2024-01-10", "4", "u1")
        store.save_filing(self.conn, "AAPL", "2024-01-10", "4", "u2")
        self.assertEqual(len(store.filings_as_of(self.conn, "AAPL", "2024-02-01")), 1)

    def test_news_window_sum(self):
        for day, n in [("2024-03-01", 3), ("2024-03-10", 4), ("2024-04-20", 9)]:
            store.save_news_count(self.conn, "AAPL", day, n)
        self.assertEqual(store.news_as_of(self.conn, "AAPL", "2024-03-15", window_days=30), 7)


class CoverageTests(unittest.TestCase):
    def test_coverage_counts_what_is_held(self):
        conn = store.connect(":memory:")
        store.save_prices(conn, "2222.SR", bars([("2024-03-04", 31.5, 1), ("2024-03-05", 32.0, 1)]))
        store.save_fundamentals(conn, "2222.SR", "2024-03-20", {"revenue": 1.0})
        cov = store.coverage(conn)
        self.assertEqual(cov["2222.SR"]["price_days"], 2)
        self.assertEqual(cov["2222.SR"]["fundamentals"], 1)
        self.assertEqual(cov["2222.SR"]["first"], "2024-03-04")
        conn.close()


if __name__ == "__main__":
    unittest.main()
