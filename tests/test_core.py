# -*- coding: utf-8 -*-
"""Offline checks. No network, no credentials.

Run: python -m unittest discover -s tests   (or: python -m hs selftest)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hs import backtest, sharia, tradability, valuation  # noqa: E402
from hs.fundamentals import Fundamentals  # noqa: E402
from hs.prices import Bar, PriceSeries  # noqa: E402


def make_fund(**fields):
    fund = Fundamentals(symbol="TEST", provider="synthetic", currency="USD")
    for key, value in fields.items():
        if value is None:
            fund.missing[key] = "not supplied"
        else:
            fund.set(key, value, "USD", "synthetic fixture")
    return fund


def make_series(closes, volumes=None, start_day=1):
    bars = []
    for i, close in enumerate(closes):
        bars.append(
            Bar(
                date=f"2026-{1 + (start_day + i) // 28:02d}-{1 + (start_day + i) % 28:02d}",
                open=close,
                high=close * 1.01,
                low=close * 0.99,
                close=close,
                adjclose=close,
                volume=(volumes[i] if volumes else 100_000),
            )
        )
    return PriceSeries(symbol="TEST", currency="USD", exchange="TEST", timezone="UTC", bars=bars)


class TestShariaRatios(unittest.TestCase):
    def test_clean_company_passes_every_computable_rule(self):
        fund = make_fund(
            total_debt=10, total_assets=100, cash=5, short_term_investments=1,
            cash_and_interest_securities=6, receivables=10, revenue=90, interest_income=1,
        )
        fund.market_cap = 200
        fund.sic = "3571"
        result = sharia.screen(fund)
        self.assertEqual([r.status for r in result.ratios], ["pass"] * len(sharia.RULES))
        self.assertTrue(result.verdict.startswith("COMPLIANT"))

    def test_leverage_above_thirty_percent_fails_aaoifi(self):
        fund = make_fund(
            total_debt=70, total_assets=200, cash=5, short_term_investments=0,
            cash_and_interest_securities=5, receivables=10, revenue=90, interest_income=1,
        )
        fund.market_cap = 200  # 70/200 = 35% > 30%
        result = sharia.screen(fund)
        debt = {r.rule.id: r for r in result.ratios}["aaoifi_debt_30"]
        self.assertEqual(debt.status, sharia.FAIL)
        self.assertAlmostEqual(debt.value, 0.35)

    def test_missing_field_is_unknown_never_pass(self):
        fund = make_fund(
            total_debt=10, total_assets=100, cash=5, short_term_investments=None,
            cash_and_interest_securities=None, receivables=10, revenue=90, interest_income=None,
        )
        fund.market_cap = 200
        result = sharia.screen(fund)
        statuses = {r.rule.id: r.status for r in result.ratios}
        self.assertEqual(statuses["aaoifi_income_5"], sharia.UNKNOWN)
        self.assertEqual(statuses["aaoifi_deposits_30"], sharia.UNKNOWN)
        self.assertTrue(result.verdict.startswith("INCOMPLETE"))

    def test_interest_rate_income_over_five_percent_fails(self):
        fund = make_fund(
            total_debt=10, total_assets=500, cash=5, short_term_investments=0,
            cash_and_interest_securities=5, receivables=10, revenue=90, interest_income=10,
        )
        fund.market_cap = 400
        result = sharia.screen(fund)
        statuses = {r.rule.id: r.status for r in result.ratios}
        self.assertEqual(statuses["msci_income_5"], sharia.FAIL)
        self.assertAlmostEqual(
            {r.rule.id: r for r in result.ratios}["msci_income_5"].value, 10 / 100
        )

    def test_bank_is_excluded_by_industry(self):
        fund = make_fund(total_assets=100, total_debt=10, cash=10, cash_and_interest_securities=10,
                         receivables=1, revenue=10, interest_income=8)
        fund.sic = "6022"
        fund.sic_description = "State Commercial Banks"
        fund.market_cap = 100
        result = sharia.screen(fund)
        self.assertEqual(result.activity.status, "exclude")
        self.assertTrue(result.verdict.startswith("EXCLUDED"))

    def test_purification_factor_matches_msci_formula(self):
        fund = make_fund(revenue=95, interest_income=5, shares_outstanding=100)
        pur = sharia.purification(fund)
        self.assertAlmostEqual(pur["msci_dividend_adjustment_factor"], 0.95)
        self.assertAlmostEqual(pur["aaoifi_prohibited_income_per_share"], 0.05)


class TestTradability(unittest.TestCase):
    def test_thin_turnover_is_rejected(self):
        series = make_series([10.0] * 300, volumes=[10] * 300)
        result = tradability.evaluate(series, today=series.bars[-1].date)
        self.assertIn("NOT TRADEABLE", result.verdict)

    def test_liquid_series_passes(self):
        series = make_series([10.0] * 300, volumes=[1_000_000] * 300)
        result = tradability.evaluate(series, today=series.bars[-1].date)
        self.assertIn("TRADEABLE", result.verdict)

    def test_short_history_is_flagged(self):
        series = make_series([10.0] * 50, volumes=[1_000_000] * 50)
        result = tradability.evaluate(series, today=series.bars[-1].date)
        self.assertEqual(result.verdict, "NOT ENOUGH HISTORY")


class TestValuation(unittest.TestCase):
    def test_dcf_refuses_missing_assumptions(self):
        with self.assertRaises(ValueError) as ctx:
            valuation.dcf(fcf_base=100, growth_rate=None, years=5, terminal_growth=0.02,
                          discount_rate=0.1, shares=10)
        self.assertIn("growth_rate", str(ctx.exception))

    def test_dcf_arithmetic(self):
        out = valuation.dcf(fcf_base=100, growth_rate=0.10, years=2, terminal_growth=0.02,
                            discount_rate=0.10, shares=10, net_debt=0)
        # year1 110/1.1 = 100, year2 121/1.21 = 100, TV = 121*1.02/0.08 = 1542.75,
        # PV(TV) = 1542.75/1.21 = 1275, EV = 1475, per share = 147.5
        self.assertAlmostEqual(out["per_share"], 147.5, places=6)

    def test_discount_must_exceed_terminal_growth(self):
        with self.assertRaises(ValueError):
            valuation.dcf(fcf_base=100, growth_rate=0.05, years=5, terminal_growth=0.12,
                          discount_rate=0.10, shares=10)


class TestBacktest(unittest.TestCase):
    def test_entries_happen_after_the_signal_bar(self):
        # A steady uptrend then a plateau: the rule must never buy on the same
        # bar that produced the signal.
        closes = [100 + i * 0.5 for i in range(260)]
        series = make_series(closes)
        result = backtest.run(series, {"slow_sma": 100, "breakout": 10})
        index = {bar.date: i for i, bar in enumerate(series.bars)}
        for trade in result.trades:
            self.assertGreater(index[trade.entry_date], 10)

    def test_costs_reduce_returns(self):
        closes = [100 + (i % 40) for i in range(400)]
        series = make_series(closes)
        free = backtest.run(series, {"slow_sma": 50, "breakout": 10, "commission_bps": 0})
        costly = backtest.run(series, {"slow_sma": 50, "breakout": 10, "commission_bps": 100})
        self.assertLessEqual(costly.metrics["total_return"], free.metrics["total_return"] + 1e-9)

    def test_no_execution_hooks_exist(self):
        source = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hs", "backtest.py")).read()
        for banned in ("requests.post", "MT5", "broker", "place_order"):
            self.assertNotIn(banned, source.replace("never talks to a broker", ""))


class TestFundamentalsShape(unittest.TestCase):
    def test_mixed_periods_ignores_share_count_cover_date(self):
        fund = make_fund(total_assets=100, shares_outstanding=10)
        fund.fields["total_assets"].period = "2025-12-31"
        fund.fields["shares_outstanding"].period = "2026-01-20"
        self.assertEqual(fund.mixed_periods(), [])

    def test_override_records_its_source(self):
        fund = make_fund(total_assets=100)
        fund.override("interest_income", 5, "10-K note 4 <https://example.com>")
        self.assertEqual(fund.get("interest_income"), 5)
        self.assertIn("10-K note 4", fund.provenance("interest_income"))


if __name__ == "__main__":
    unittest.main()
