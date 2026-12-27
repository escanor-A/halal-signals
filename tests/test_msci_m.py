# -*- coding: utf-8 -*-
"""M-Series screening: same numerators, average market cap denominator.

The tests pin the three things that make this screen different from the standard
MSCI one: the denominator is an average of month-end market caps, a new entrant
is judged against the stricter Entry Buffer, and a missing market cap yields
"unknown" rather than a pass.
"""
from __future__ import annotations

import unittest

from types import SimpleNamespace

from hs import msci_m, store
from hs.fundamentals import Fundamentals


def make_fund(**fields):
    fund = Fundamentals(symbol="TEST", provider="synthetic", currency="USD")
    for key, value in fields.items():
        if value is None:
            fund.missing[key] = "not supplied"
        else:
            fund.set(key, value, "USD", "synthetic fixture")
    return fund


BASE = dict(
    total_debt=100.0,
    cash_and_interest_securities=90.0,
    receivables=200.0,
)


class DenominatorTests(unittest.TestCase):
    def test_average_uses_the_last_36_months(self):
        caps = [1_000.0] * 20 + [100.0] * 36
        average, note = msci_m.average_market_cap(caps)
        self.assertAlmostEqual(average, 100.0)  # only the last 36 months count
        self.assertIn("36", note)

    def test_average_ignores_empty_values(self):
        average, _ = msci_m.average_market_cap([0.0, 500.0, 700.0])
        self.assertAlmostEqual(average, 600.0)

    def test_no_monthly_data_is_reported(self):
        average, note = msci_m.average_market_cap(None)
        self.assertIsNone(average)
        self.assertIn("no monthly", note)


class RatioTests(unittest.TestCase):
    def test_pass_against_the_entry_buffer(self):
        fund = make_fund(**BASE)
        fund.market_cap = 1_000.0
        result = msci_m.evaluate(fund, monthly_market_caps=[1_000.0] * 36)
        self.assertEqual(result.status, "compliant")
        debt = result.ratios[0]
        self.assertAlmostEqual(debt.value, 0.10)
        self.assertAlmostEqual(debt.limit, 0.30)

    def test_receivables_ratio_uses_its_own_46_percent_buffer(self):
        fund = make_fund(total_debt=10.0, cash_and_interest_securities=10.0, receivables=480.0)
        fund.market_cap = 1_000.0
        result = msci_m.evaluate(fund, monthly_market_caps=[1_000.0] * 36)
        receivables = [r for r in result.ratios if r.rule.id == "m_series_receivables"][0]
        self.assertAlmostEqual(receivables.limit, 0.46)
        self.assertEqual(receivables.status, "fail")
        self.assertEqual(result.status, "non-compliant")

    def test_existing_constituent_gets_the_looser_threshold(self):
        # 32% debt: fails the 30% entry buffer, passes the 33.33% retention threshold.
        fund = make_fund(total_debt=320.0, cash_and_interest_securities=10.0, receivables=10.0)
        fund.market_cap = 1_000.0
        new_name = msci_m.evaluate(fund, monthly_market_caps=[1_000.0] * 36)
        held = msci_m.evaluate(fund, monthly_market_caps=[1_000.0] * 36, existing_constituent=True)
        self.assertEqual(new_name.status, "non-compliant")
        self.assertEqual(held.status, "compliant")
        self.assertAlmostEqual(held.ratios[0].limit, 0.3333)

    def test_current_market_cap_is_a_flagged_substitute(self):
        fund = make_fund(**BASE)
        fund.market_cap = 1_000.0
        result = msci_m.evaluate(fund, monthly_market_caps=None)
        self.assertIsNotNone(result.denominator)
        self.assertTrue(any("single day" in note for note in result.notes))
        self.assertIn("stand-in", result.denominator_note)

    def test_missing_market_cap_is_unknown_not_compliant(self):
        fund = make_fund(**BASE)
        result = msci_m.evaluate(fund)
        self.assertEqual(result.status, "unknown")
        self.assertIsNone(result.denominator)

    def test_missing_numerator_field_is_unknown(self):
        fund = make_fund(total_debt=None, cash_and_interest_securities=10.0, receivables=10.0)
        fund.market_cap = 1_000.0
        result = msci_m.evaluate(fund, monthly_market_caps=[1_000.0] * 36)
        self.assertEqual(result.status, "unknown")
        self.assertTrue(result.ratios[0].missing)

    def test_debt_exclusion_is_opt_in_and_said_out_loud(self):
        fund = make_fund(**BASE)
        fund.market_cap = 1_000.0
        result = msci_m.evaluate(fund, monthly_market_caps=[1_000.0] * 36, exclude_compliant_debt=True)
        self.assertTrue(any("Sharia-compliant debt was excluded" in note for note in result.notes))


class StoreCapsTests(unittest.TestCase):
    def test_month_end_caps_use_the_last_close_of_each_month(self):
        conn = store.connect(":memory:")
        bars = [SimpleNamespace(date=d, close=c, volume=1) for d, c in [
            ("2026-10-29", 10.0), ("2026-10-30", 11.0),
            ("2026-11-27", 20.0), ("2026-11-28", 22.0),
        ]]
        store.save_prices(conn, "T", bars)
        caps, note = msci_m.monthly_caps_from_store(conn, "T", shares=100.0)
        self.assertEqual(caps, [1100.0, 2200.0])
        self.assertIn("2 month-end", note)
        conn.close()

    def test_no_share_count_is_reported_not_guessed(self):
        conn = store.connect(":memory:")
        caps, note = msci_m.monthly_caps_from_store(conn, "T", shares=None)
        self.assertEqual(caps, [])
        self.assertIn("no share count", note)
        conn.close()


if __name__ == "__main__":
    unittest.main()
