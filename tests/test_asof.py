# -*- coding: utf-8 -*-
"""The leakage test for the as-of feature builder (hs/ml/asof.py).

If adding rows that did not exist on a past date changes that date's features,
the whole backtest is look-ahead and the numbers mean nothing. That is the one
property these tests exist to protect.
"""
from __future__ import annotations

import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from hs import store
from hs.ml import asof


def _weekdays(start: str, count: int) -> list[str]:
    out, day = [], date.fromisoformat(start)
    while len(out) < count:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day += timedelta(days=1)
    return out


def _bars(days: list[str]) -> list[SimpleNamespace]:
    # A gentle up-trend with a wobble, so the price features have something real.
    return [SimpleNamespace(date=d, close=100.0 + 0.05 * i + (2.0 if i % 7 == 0 else 0.0), volume=1_000 + i)
            for i, d in enumerate(days)]


class AsOfLeakageTests(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        self.days = _weekdays("2024-01-01", 400)
        store.save_prices(self.conn, "TEST", _bars(self.days))
        self.cut = self.days[330]
        # One report public before the cut, one filing and some headlines.
        store.save_fundamentals(self.conn, "TEST", self.days[300],
                                {"fiscal_end": "2023-12-31", "total_debt": 500.0, "cash": 250.0,
                                 "revenue": 1000.0, "interest_income": 40.0}, source="test")
        store.save_filing(self.conn, "TEST", self.days[320], "8-K")

    def tearDown(self):
        self.conn.close()

    def _rows_until(self, cut):
        data = asof.build(self.conn, "TEST")
        self.assertEqual(data["status"], "ok")
        return {d: row for d, row in zip(data["dates"], data["X"]) if d <= cut}, data

    def test_features_include_the_store_columns(self):
        _, data = self._rows_until(self.cut)
        for name in asof.EXTRA_NAMES:
            self.assertIn(name, data["names"])
        self.assertEqual(len(data["names"]), len(data["X"][0]))

    def test_report_is_visible_only_from_its_publication_day(self):
        before, data = self._rows_until(self.days[299])
        on_or_after, _ = self._rows_until(self.cut)
        idx = data["names"].index("has_report")
        self.assertEqual(before[self.days[290]][idx], 0.0)
        self.assertEqual(on_or_after[self.days[310]][idx], 1.0)

    def test_appending_the_future_changes_no_past_row(self):
        before, _ = self._rows_until(self.cut)
        # Everything below did not exist on the cut date.
        future_days = _weekdays(self.days[-1], 60)
        store.save_prices(self.conn, "TEST", _bars(future_days))
        store.save_fundamentals(self.conn, "TEST", future_days[10],
                                {"fiscal_end": "2024-12-31", "total_debt": 900.0, "cash": 100.0,
                                 "revenue": 2000.0, "interest_income": 300.0}, source="test-later")
        store.save_filing(self.conn, "TEST", future_days[20], "8-K")
        store.save_news_count(self.conn, "TEST", future_days[25], 50)
        after, _ = self._rows_until(self.cut)
        self.assertEqual(sorted(before), sorted(after))
        for day in before:
            self.assertEqual(before[day], after[day], f"feature row for {day} moved after future rows were added")

    def test_news_count_uses_only_the_trailing_window(self):
        days = self.days
        store.save_news_count(self.conn, "TEST", days[300], 4)
        store.save_news_count(self.conn, "TEST", days[310], 6)
        store.save_news_count(self.conn, "TEST", days[200], 99)  # outside 30 days
        _, data = self._rows_until(self.cut)
        idx = data["names"].index("news_30d")
        self.assertEqual(data["X"][data["dates"].index(days[310])][idx], 10.0)

    def test_insider_and_form_d_features_are_trailing_only(self):
        days = self.days
        store.save_insider_day(self.conn, "TEST", days[300], buy_value=1_000.0, sell_value=0.0, filings=1)
        store.save_insider_day(self.conn, "TEST", days[320], buy_value=0.0, sell_value=5_000.0, filings=1)
        store.save_market_filing(self.conn, filed_at=days[305], form="D", company="Acme",
                                 industry="Other Technology", offering_amount=2_000_000.0)
        _, data = self._rows_until(self.cut)
        buy = data["names"].index("insider_buy_90d")
        sell = data["names"].index("insider_sell_90d")
        net = data["names"].index("insider_net_90d")
        rounds = data["names"].index("formd_count_90d")
        amount = data["names"].index("formd_amount_90d")
        before = data["X"][data["dates"].index(days[299])]
        after = data["X"][data["dates"].index(days[321])]
        self.assertEqual(before[buy], 0.0)
        self.assertAlmostEqual(after[buy], 1_000.0)
        self.assertAlmostEqual(after[sell], 5_000.0)
        self.assertAlmostEqual(after[net], -4_000.0)
        self.assertEqual(after[rounds], 1.0)
        self.assertAlmostEqual(after[amount], 2_000_000.0)

    def test_insider_rows_added_later_do_not_move_past_features(self):
        before, _ = self._rows_until(self.cut)
        store.save_insider_day(self.conn, "TEST", self.days[-1], buy_value=9_999.0, sell_value=0.0, filings=1)
        store.save_market_filing(self.conn, filed_at=self.days[-1], form="D", company="Later Inc",
                                 offering_amount=7.0)
        after, _ = self._rows_until(self.cut)
        for day in before:
            self.assertEqual(before[day], after[day], f"row for {day} moved after later filings were added")

    def test_empty_store_raises_instead_of_inventing(self):
        conn = store.connect(":memory:")
        with self.assertRaises(LookupError):
            asof.build(conn, "NONE")
        conn.close()


if __name__ == "__main__":
    unittest.main()
