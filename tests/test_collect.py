# -*- coding: utf-8 -*-
"""The daily collector, tested without the network.

What matters here: a run appends rows, a second run does not duplicate them, a
symbol that fails does not stop the others, and a non-US symbol is not given
someone else's filings.
"""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from hs import collect, store


def _series(prices):
    return SimpleNamespace(bars=[SimpleNamespace(date=d, close=c, volume=1000) for d, c in prices])


def _fund(period_end="2025-12-31"):
    class F:
        provider = "test"
        def __init__(self, end):
            self.period_end = end
        def get(self, key):
            return {"total_debt": 100.0, "cash": 50.0, "receivables": 10.0,
                    "revenue": 400.0, "interest_income": 4.0}.get(key)
    return F(period_end)


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        self.calls = []

        def prices(symbol, range_):
            self.calls.append(("prices", symbol))
            if symbol == "BOOM":
                raise RuntimeError("429 from the vendor")
            return _series([("2026-12-23", 100.0), ("2026-12-24", 101.0)])

        def filings(symbol):
            self.calls.append(("filings", symbol))
            if symbol == "AAPL":
                return [{"filing_date": "2026-12-20", "form": "8-K", "url": "https://sec.gov/x"}]
            return []

        def news(symbol):
            self.calls.append(("news", symbol))
            return 3

        def form_d():
            self.calls.append(("form_d", "market"))
            return [
                {"company": "Acme Robotics, Inc.", "industry": "Other Technology",
                 "offering_amount": 5_000_000.0, "amount_sold": 2_250_000.0,
                 "filed": "2026-12-23", "url": "https://sec.gov/a"},
                {"company": "Pooled Fund LP", "industry": "Pooled Investment Fund",
                 "offering_amount": None, "amount_sold": 0.0,
                 "filed": "2026-12-22", "url": "https://sec.gov/b"},
            ]

        self.kwargs = dict(price_source=prices, fundamentals_source=lambda s: _fund(),
                           filing_source=filings, news_source=news, form_d_source=form_d,
                           today="2026-12-24")

    def tearDown(self):
        self.conn.close()

    def test_run_writes_every_table(self):
        report = collect.collect(self.conn, ["AAPL"], **self.kwargs)
        entry = report["symbols"]["AAPL"]
        self.assertEqual(entry["prices"], 2)
        self.assertEqual(entry["fundamentals"], 1)
        self.assertEqual(entry["filings"], 1)
        self.assertEqual(entry["news"], 3)
        self.assertEqual(len(store.load_prices(self.conn, "AAPL")), 2)
        self.assertEqual(store.news_as_of(self.conn, "AAPL", "2026-12-24", window_days=1), 3)
        self.assertEqual(len(store.filings_as_of(self.conn, "AAPL", "2026-12-24", window_days=30)), 1)

    def test_second_run_does_not_duplicate(self):
        collect.collect(self.conn, ["AAPL"], **self.kwargs)
        collect.collect(self.conn, ["AAPL"], **self.kwargs)
        self.assertEqual(len(store.load_prices(self.conn, "AAPL")), 2)
        self.assertEqual(len(store.filings_as_of(self.conn, "AAPL", "2026-12-24", window_days=30)), 1)
        self.assertEqual(store.news_as_of(self.conn, "AAPL", "2026-12-24", window_days=1), 3)

    def test_a_failing_symbol_is_recorded_and_the_run_continues(self):
        report = collect.collect(self.conn, ["BOOM", "AAPL"], **self.kwargs)
        self.assertEqual(report["symbols"]["BOOM"]["prices"], 0)
        self.assertTrue(any("429" in note for note in report["symbols"]["BOOM"]["notes"]))
        self.assertEqual(report["symbols"]["AAPL"]["prices"], 2)
        self.assertIn("BOOM", report["failed"])
        self.assertNotIn("AAPL", report["failed"])

    def test_non_us_symbol_gets_no_borrowed_filings(self):
        report = collect.collect(self.conn, ["2222.SR"], **self.kwargs)
        entry = report["symbols"]["2222.SR"]
        self.assertEqual(entry["filings"], 0)
        self.assertTrue(any("no SEC coverage" in note for note in entry["notes"]))
        self.assertEqual(store.filings_as_of(self.conn, "2222.SR", "2026-12-24"), [])

    def test_fundamentals_are_stored_with_the_conservative_lag(self):
        collect.collect(self.conn, ["AAPL"], **self.kwargs)
        row = store.fundamentals_as_of(self.conn, "AAPL", "2026-06-01")
        self.assertIsNotNone(row)
        self.assertEqual(row["fiscal_end"], "2025-12-31")
        self.assertEqual(row["as_of"], "2026-03-31")  # 90 days after the fiscal end

    def test_missing_report_is_a_note_not_a_crash(self):
        kwargs = dict(self.kwargs)
        kwargs["fundamentals_source"] = lambda s: None
        report = collect.collect(self.conn, ["AAPL"], **kwargs)
        self.assertEqual(report["symbols"]["AAPL"]["fundamentals"], 0)
        self.assertTrue(any("no fiscal period" in note for note in report["symbols"]["AAPL"]["notes"]))

    def test_market_form_d_rounds_are_stored(self):
        report = collect.collect(self.conn, ["AAPL"], **self.kwargs)
        self.assertEqual(report["market_filings"], 2)
        rows = store.market_filings(self.conn, form="D")
        self.assertEqual(len(rows), 2)
        acme = [row for row in rows if row["company"].startswith("Acme")][0]
        self.assertEqual(acme["offering_amount"], 5_000_000.0)
        self.assertEqual(acme["industry"], "Other Technology")
        self.assertEqual(acme["filed_at"], "2026-12-23")

    def test_indefinite_offering_is_null_not_zero(self):
        collect.collect(self.conn, ["AAPL"], **self.kwargs)
        fund = [row for row in store.market_filings(self.conn) if row["company"].startswith("Pooled")][0]
        self.assertIsNone(fund["offering_amount"])
        self.assertEqual(fund["amount_sold"], 0.0)

    def test_a_broken_form_d_feed_does_not_lose_the_day(self):
        kwargs = dict(self.kwargs)
        kwargs["form_d_source"] = lambda: (_ for _ in ()).throw(RuntimeError("feed down"))
        report = collect.collect(self.conn, ["AAPL"], **kwargs)
        self.assertEqual(report["symbols"]["AAPL"]["prices"], 2)
        self.assertIn("feed down", report["market_filings_error"])

    def test_second_run_does_not_duplicate_market_filings(self):
        collect.collect(self.conn, ["AAPL"], **self.kwargs)
        collect.collect(self.conn, ["AAPL"], **self.kwargs)
        self.assertEqual(len(store.market_filings(self.conn)), 2)


if __name__ == "__main__":
    unittest.main()
