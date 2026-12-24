# -*- coding: utf-8 -*-
"""Cross-asset context must be as-of, and its arithmetic must be checkable.

The value of these columns is that they describe the market on the day, not
after it. A context row that moves when future prices are appended is look-ahead
wearing a different name, so that is the property tested first.
"""
from __future__ import annotations

import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from hs import store
from hs.ml import asof, context


def _weekdays(start: str, count: int) -> list[str]:
    out, day = [], date.fromisoformat(start)
    while len(out) < count:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day += timedelta(days=1)
    return out


def _bars(days, base=100.0, slope=0.1):
    return [SimpleNamespace(date=d, close=base + slope * i, volume=1000) for i, d in enumerate(days)]


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        self.days = _weekdays("2024-01-01", 400)
        store.save_prices(self.conn, "AAA", _bars(self.days, 100.0, 0.2))
        store.save_prices(self.conn, "BBB", _bars(self.days, 50.0, 0.1))

    def tearDown(self):
        self.conn.close()

    def test_market_return_is_the_mean_of_the_symbols(self):
        ctx = context.build_context(self.conn)
        day = self.days[-1]
        i = self.days.index(day)
        aaa = (self.days, 100.0, 0.2)
        ret_a = (aaa[1] + aaa[2] * i) / (aaa[1] + aaa[2] * (i - 21)) - 1.0
        ret_b = (50.0 + 0.1 * i) / (50.0 + 0.1 * (i - 21)) - 1.0
        self.assertAlmostEqual(ctx[day][0], (ret_a + ret_b) / 2, places=9)

    def test_breadth_counts_symbols_above_their_own_average(self):
        ctx = context.build_context(self.conn)
        self.assertAlmostEqual(ctx[self.days[-1]][2], 1.0)  # both series rise

    def test_future_prices_do_not_change_past_context(self):
        before = context.build_context(self.conn)
        cut = self.days[200]
        future = _weekdays(self.days[-1], 60)
        store.save_prices(self.conn, "AAA", _bars(future, 900.0, 5.0))
        after = context.build_context(self.conn)
        for day in self.days:
            if day <= cut:
                self.assertEqual(before[day], after[day], f"context for {day} moved")

    def test_asof_rows_carry_context_columns(self):
        ctx = context.build_context(self.conn)
        plain = asof.build(self.conn, "AAA")
        with_ctx = asof.build(self.conn, "AAA", context=ctx)
        self.assertEqual(len(with_ctx["names"]), len(plain["names"]) + len(context.CONTEXT_NAMES))
        self.assertEqual(len(with_ctx["names"]), len(with_ctx["X"][0]))
        for name in context.CONTEXT_NAMES:
            self.assertIn(name, with_ctx["names"])


if __name__ == "__main__":
    unittest.main()
