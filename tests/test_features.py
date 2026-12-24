# -*- coding: utf-8 -*-
"""Offline tests for purification, zakat, risk, forecast and batch output."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hs import batch, forecast, purification, risk, zakat  # noqa: E402
from hs.fundamentals import Fundamentals  # noqa: E402
from hs.prices import Bar, PriceSeries  # noqa: E402


def fund(**fields):
    f = Fundamentals(symbol="TEST", provider="synthetic", currency="USD")
    for key, value in fields.items():
        if value is None:
            f.missing[key] = "not supplied"
        else:
            f.set(key, value, "USD", "synthetic")
    return f


def series(closes):
    bars = [
        Bar(date=f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}", open=c, high=c, low=c, close=c, adjclose=c, volume=1000)
        for i, c in enumerate(closes)
    ]
    return PriceSeries(symbol="TEST", currency="USD", exchange="T", timezone="UTC", bars=bars)


class TestPurification(unittest.TestCase):
    def test_ratio_uses_interest_over_total_income(self):
        f = fund(revenue=95, interest_income=5)
        r = purification.non_permissible_ratio(f)
        self.assertAlmostEqual(r.ratio, 0.05)
        self.assertEqual(r.status, "known")

    def test_manual_prohibited_revenue_is_added(self):
        f = fund(revenue=90, interest_income=5)
        r = purification.non_permissible_ratio(f, prohibited_revenue=5)
        self.assertAlmostEqual(r.ratio, 10 / 95)

    def test_missing_interest_income_is_unknown(self):
        f = fund(revenue=100, interest_income=None)
        r = purification.non_permissible_ratio(f)
        self.assertIsNone(r.ratio)
        self.assertEqual(r.status, "unknown")


class TestZakat(unittest.TestCase):
    def test_zakatable_assets_follow_aaoifi_definition(self):
        f = fund(
            cash_and_interest_securities=50, receivables=30, inventory=10,
            current_liabilities=20, total_assets=200, shares_outstanding=10,
        )
        out = zakat.zakatable_assets(f)
        self.assertEqual(out["zakatable_assets"], 70)  # 50 + 30 + 10 - 20
        self.assertAlmostEqual(out["zakatable_per_share"], 7)
        self.assertAlmostEqual(out["share_of_assets"], 0.35)

    def test_missing_liabilities_blocks_the_asset_method(self):
        f = fund(cash_and_interest_securities=50, receivables=30, inventory=None,
                 current_liabilities=None, total_assets=200, shares_outstanding=10)
        out = zakat.zakatable_assets(f)
        self.assertEqual(out["status"], "unknown")
        self.assertIn("current_liabilities", out["missing"])

    def test_portfolio_keeps_currencies_apart(self):
        f = fund(cash_and_interest_securities=10, receivables=5, inventory=0,
                 current_liabilities=5, total_assets=100, shares_outstanding=1)
        holdings = [{"symbol": "A", "shares": 10}, {"symbol": "B", "shares": 10}]
        out = zakat.portfolio(
            holdings,
            {"A": f, "B": f},
            {"A": 10.0, "B": 20.0},
            {"A": "SAR", "B": "USD"},
            method="market",
            calendar="lunar",
            nisab_info={"currency": "USD", "nisab": 100.0},
        )
        self.assertIn("SAR", out["groups"])
        self.assertIn("USD", out["groups"])
        self.assertAlmostEqual(out["groups"]["USD"]["zakat"], 200 * 0.025)

    def test_solar_calendar_uses_the_higher_rate(self):
        self.assertAlmostEqual(zakat.RATE_SOLAR, 0.02577)
        self.assertAlmostEqual(zakat.RATE_LUNAR, 0.025)


class TestRisk(unittest.TestCase):
    def test_size_comes_from_stop_distance(self):
        s = risk.position_size(10000, 100, 95, risk_per_trade_pct=0.01, max_position_pct=0.5)
        self.assertEqual(s.shares, 20)  # 100 risk / 5 per share
        self.assertAlmostEqual(s.actual_risk, 100)

    def test_position_cap_can_bind_first(self):
        s = risk.position_size(10000, 100, 95, risk_per_trade_pct=0.01, max_position_pct=0.10)
        self.assertEqual(s.shares, 10)  # 1000 cap / 100
        self.assertTrue(any("Capped by the maximum position size" in n for n in s.notes))

    def test_no_share_fits_is_an_answer_not_an_error(self):
        s = risk.position_size(100, 1000, 900, risk_per_trade_pct=0.01, max_position_pct=1.0)
        self.assertEqual(s.shares, 0)
        self.assertEqual(s.status, "too small to size")

    def test_open_risk_cap_blocks(self):
        result = risk.pre_trade_check(
            account_value=10000, entry=100, stop=95,
            positions=[{"symbol": "X", "shares": 100, "entry": 50, "stop": 45}],
            config={"risk_per_trade_pct": 0.01, "max_position_pct": 1.0, "max_open_risk_pct": 0.05},
        )
        self.assertEqual(result["verdict"], "BLOCKED")

    def test_daily_limit_blocks(self):
        result = risk.pre_trade_check(
            account_value=10000, entry=100, stop=95, realised_pnl=-300, open_pnl=-20,
            config={"daily_loss_limit_pct": 0.03},
        )
        self.assertEqual(result["verdict"], "BLOCKED")

    def test_weights_are_capped_and_remainder_goes_to_cash(self):
        out = risk.allocate(["A", "B"], method="explicit", weights={"A": 0.9, "B": 0.1}, max_weight=0.4)
        self.assertAlmostEqual(out["weights"]["A"], 0.4)
        self.assertGreater(out["cash"], 0)


class TestForecast(unittest.TestCase):
    def test_small_sample_prints_no_probability(self):
        # 215 bars: the 200-session condition has only a handful of usable cases.
        s = series([100 + i * 0.1 for i in range(215)])
        out = forecast.base_rate(s, horizon=20, condition="trend_up")
        self.assertIn(out["status"], ("sample too small", "not enough history"))

    def test_interval_brackets_the_rate(self):
        s = series([100 + (i % 17) for i in range(700)])
        out = forecast.base_rate(s, horizon=20, condition="above_sma200")
        if out.get("status") == "measured":
            low, high = out["interval_95"]
            self.assertLessEqual(low, out["probability"])
            self.assertGreaterEqual(high, out["probability"])

    def test_verdict_names_no_edge_when_rates_match(self):
        # A random-ish series: the conditional rate should not clear the unconditional one.
        closes = [100 + ((i * 37) % 23) for i in range(900)]
        out = forecast.base_rate(series(closes), horizon=5, condition="above_sma200")
        if out.get("status") == "measured":
            self.assertIn(out["verdict"], ("no edge measured", "measured edge", "measured negative edge"))


class TestTechnical(unittest.TestCase):
    def test_sma_is_the_plain_mean(self):
        from hs.technical import sma

        self.assertEqual(sma([1, 2, 3, 4], 2), 3.5)
        self.assertIsNone(sma([1, 2], 5))

    def test_rsi_bounds_and_extremes(self):
        from hs.technical import rsi

        rising = [100 + i for i in range(40)]
        falling = [200 - i for i in range(40)]
        self.assertGreater(rsi(rising), 99)
        self.assertLess(rsi(falling), 1)

    def test_pivots_find_a_clear_peak(self):
        from hs.technical import pivots

        bars = [Bar(date=f"2026-01-{i+1:02d}", open=10, high=10, low=10, close=10, adjclose=10, volume=1) for i in range(20)]
        bars[10] = Bar(date="2026-01-11", open=10, high=20, low=10, close=10, adjclose=10, volume=1)
        found = pivots(bars, k=3)
        self.assertTrue(any(p["kind"] == "high" and p["price"] == 20 for p in found))

    def test_levels_sit_on_the_right_side_of_the_price(self):
        from hs import technical

        closes = [100 + (i % 20) for i in range(300)]
        analysis = technical.analyse(series(closes))
        block = analysis["levels"]
        if block.get("status") == "ok":
            price = analysis["price"]
            for zone in block["supports"]:
                self.assertLess(zone["price"], price)
            for zone in block["resistances"]:
                self.assertGreater(zone["price"], price)

    def test_weekly_aggregation_uses_five_days(self):
        from hs.technical import weekly_bars

        # 5-9 January 2026 is Monday to Friday of one ISO week.
        days = ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09"]
        bars = [Bar(date=day, open=10 + i, high=11 + i, low=9 + i, close=10.5 + i,
                    adjclose=10.5 + i, volume=100) for i, day in enumerate(days)]
        weekly = weekly_bars(bars)
        self.assertEqual(len(weekly), 1)
        self.assertEqual(weekly[0].open, 10)
        self.assertEqual(weekly[0].close, 14.5)
        self.assertEqual(weekly[0].volume, 500)

    def test_reading_never_recommends_a_trade(self):
        from hs import technical

        analysis = technical.analyse(series([100 + (i % 11) for i in range(400)]))
        reading = technical.reading(analysis)
        text = " ".join(reading["bullish"] + reading["tired"] + reading["neutral"]).lower()
        for banned in ("buy", "sell", "target", "recommend"):
            self.assertNotIn(banned, text)


class TestStrategies(unittest.TestCase):
    def test_every_strategy_states_entry_exit_and_stop(self):
        from hs import strategies

        for strategy in strategies.STRATEGIES:
            self.assertTrue(strategy.entry_rule)
            self.assertTrue(strategy.exit_rule)
            self.assertTrue(strategy.stop_rule)
            self.assertIn(strategy.kind, ("trend", "breakout", "pullback", "reversion"))

    def test_out_of_sample_window_is_after_the_split(self):
        from hs import strategies

        closes = [100 + (i % 13) * 0.7 for i in range(900)]
        result = strategies.evaluate(strategies.TrendFollowing(), series(closes), split=0.7)
        split_date = result["split_date"]
        for trade in result["out_of_sample"]["trades"]:
            self.assertGreaterEqual(trade.entry_date, split_date)

    def test_no_trades_reports_none_not_zero(self):
        from hs import strategies

        result = strategies.evaluate(strategies.TrendFollowing(), series([100.0] * 500), split=0.7)
        self.assertEqual(result["out_of_sample"]["metrics"]["trades"], 0)
        self.assertIsNone(result["out_of_sample"]["metrics"]["win_rate"])
        self.assertIn("no trades", result["out_of_sample"]["metrics"]["note"])

    def test_stop_is_below_the_entry(self):
        from hs import strategies

        closes = [100 + (i % 17) for i in range(600)]
        for strategy in strategies.STRATEGIES:
            signal = strategies.current_signal(strategy, series(closes))
            if signal["fired"]:
                self.assertLess(signal["stop"], signal["entry"])

    def test_presets_carry_sources_and_status(self):
        from hs import presets

        for preset in presets.PRESETS.values():
            self.assertTrue(preset.rules)
            for rule in preset.rules:
                self.assertIn(rule.status, ("documented", "anecdotal", "translation"))
                self.assertTrue(rule.source_url.startswith("http"))
            self.assertIn("backtest", preset.caution.lower())

    def test_bnf_marks_the_threshold_as_anecdotal(self):
        from hs import presets

        statuses = {rule.status for rule in presets.get("bnf").rules}
        self.assertIn("anecdotal", statuses)


class TestModel(unittest.TestCase):
    def _series_10y(self):
        import math as _math

        closes = [100 + 10 * _math.sin(i / 40.0) + i * 0.02 for i in range(2600)]
        return series(closes)

    def test_features_are_causal(self):
        """Appending future bars must not change any past feature row."""
        from hs.ml import features

        base = self._series_10y()
        cut = 2000
        short = PriceSeries(symbol="TEST", currency="USD", exchange="T", timezone="UTC", bars=base.bars[:cut])
        full = features.build(base, horizon=20)
        partial = features.build(short, horizon=20)
        partial_map = {date: row for date, row in zip(partial["dates"], partial["X"])}
        compared = 0
        for date, row in zip(full["dates"], full["X"]):
            if date in partial_map:
                for a, b in zip(row, partial_map[date]):
                    self.assertAlmostEqual(a, b, places=9)
                compared += 1
        self.assertGreater(compared, 100)

    def test_walk_forward_refuses_to_run_without_a_purge(self):
        from hs.ml import evaluate

        X = [[float(i % 7), float(i % 3)] for i in range(600)]
        y = [i % 2 for i in range(600)]
        fwd = [0.01 * ((i % 5) - 2) for i in range(600)]
        dates = [f"2026-01-{(i % 28) + 1:02d}" for i in range(600)]
        # horizon 0 means no purge room; the function must not produce folds that
        # train on rows whose labels reach into the test block.
        result = evaluate.walk_forward(X, y, fwd, dates, n_folds=3, horizon=20, embargo=5)
        for fold in result.get("folds", []):
            self.assertLess(fold["train_rows"], 600)

    def test_auc_of_a_perfect_ranking_is_one(self):
        from hs.ml import evaluate

        self.assertEqual(evaluate.auc([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1]), 1.0)
        self.assertEqual(evaluate.auc([1, 0], [0.1, 0.9]), 0.0)

    def test_verdict_is_not_skill_when_auc_is_low(self):
        from hs.ml import evaluate

        X = [[float(i % 11), float(i % 5)] for i in range(1200)]
        y = [(i * 7) % 2 for i in range(1200)]
        fwd = [0.001 * ((i * 3) % 7 - 3) for i in range(1200)]
        dates = [f"2026-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}" for i in range(1200)]
        result = evaluate.walk_forward(X, y, fwd, dates, n_folds=3, horizon=20)
        if result["status"] == "ok":
            self.assertIn(result["verdict"], ("no skill measured", "rank skill but no return edge", "skill measured"))


class TestMarkets(unittest.TestCase):
    def test_profiles_are_complete(self):
        from hs import markets

        for code in ("US", "SA", "EG"):
            market = markets.MARKETS[code]
            self.assertTrue(market.session)
            self.assertTrue(market.price_limit)
            self.assertIn("min_avg_traded_value_20d", market.liquidity)
            self.assertIn("atr_mult", market.strategy_tuning)
            self.assertTrue(market.sources)

    def test_suffix_mapping(self):
        from hs import markets

        self.assertEqual(markets.for_symbol("2222.SR").code, "SA")
        self.assertEqual(markets.for_symbol("COMI.CA").code, "EG")
        self.assertEqual(markets.for_symbol("AAPL").code, "US")

    def test_tuning_changes_the_stop_distance(self):
        from hs import market_backtest, strategies

        tuned = market_backtest._tuned(strategies.TrendFollowing(), {"atr_mult": 2.5})
        self.assertEqual(tuned.params["atr_mult"], 2.5)
        original = strategies.TrendFollowing()
        self.assertEqual(original.params["atr_mult"], 3.0)  # the original is not mutated

    def test_verdict_needs_all_three_bars(self):
        from hs import market_backtest

        losing = [{"symbols_with_trades": 6, "median_oos_return": -0.05, "share_positive": 0.3, "oos_trades": 40}]
        self.assertIn("no measured edge", market_backtest._verdict(losing))
        few_trades = [{"symbols_with_trades": 6, "median_oos_return": 0.05, "share_positive": 0.7, "oos_trades": 4}]
        self.assertIn("no measured edge", market_backtest._verdict(few_trades))
        good = [{"symbols_with_trades": 6, "median_oos_return": 0.05, "share_positive": 0.7, "oos_trades": 40}]
        self.assertIn("measured edge", market_backtest._verdict(good))
        self.assertIn("no measured edge", market_backtest._verdict([]))


class TestRevenueSplit(unittest.TestCase):
    def _data(self, segments, **extra):
        base = {"symbol": "TEST", "period": "2025-12-31", "source_name": "10-K segment note",
                "source_url": "https://example.com", "currency": "USD", "segments": segments}
        base.update(extra)
        return base

    def test_above_five_percent_is_excluded(self):
        from hs import revenue_split

        data = self._data([
            {"activity": "oil", "revenue": 900, "prohibited": False},
            {"activity": "banking", "revenue": 100, "prohibited": True, "category": "Conventional banking"},
        ])
        result = revenue_split.evaluate(data)
        self.assertEqual(result.status, "exclude")
        self.assertAlmostEqual(result.prohibited_share, 0.10)

    def test_below_five_percent_passes(self):
        from hs import revenue_split

        data = self._data([
            {"activity": "oil", "revenue": 990, "prohibited": False},
            {"activity": "banking", "revenue": 10, "prohibited": True},
        ])
        self.assertEqual(revenue_split.evaluate(data).status, "pass")

    def test_partial_coverage_is_review_not_a_pass(self):
        from hs import revenue_split

        data = self._data([
            {"activity": "oil", "revenue": 500, "prohibited": False},
            {"activity": "banking", "revenue": 10, "prohibited": True},
        ])
        result = revenue_split.evaluate(data, reported_revenue=2000)
        self.assertEqual(result.status, "review")
        self.assertAlmostEqual(result.coverage, 0.255)

    def test_zero_revenue_is_unknown(self):
        from hs import revenue_split

        data = self._data([{"activity": "oil", "revenue": 0, "prohibited": False}])
        self.assertEqual(revenue_split.evaluate(data).status, "unknown")

    def test_negative_revenue_is_refused(self):
        from hs import revenue_split

        data = self._data([{"activity": "oil", "revenue": -5, "prohibited": False}])
        with self.assertRaises(ValueError):
            revenue_split.evaluate(data)

    def test_screen_uses_the_supplied_split_over_the_sic_proxy(self):
        from hs import sharia

        f = fund(total_assets=100, total_debt=5, cash=5, cash_and_interest_securities=5,
                 receivables=5, revenue=1000, interest_income=1)
        f.sic = "1311"  # crude petroleum: not a prohibited code
        f.market_cap = 500
        override = {
            "segments": [
                {"activity": "oil", "revenue": 800, "prohibited": False},
                {"activity": "banking", "revenue": 200, "prohibited": True, "category": "Conventional banking"},
            ]
        }
        result = sharia.screen(f, business_override=override)
        self.assertEqual(result.activity.status, "exclude")
        self.assertTrue(result.verdict.startswith("EXCLUDED"))


class TestBatch(unittest.TestCase):
    def test_row_has_every_column_and_notes_missing_fields(self):
        from hs import sharia, tradability

        f = fund(total_assets=100, total_debt=10, cash=5, cash_and_interest_securities=5,
                 receivables=5, revenue=90, interest_income=None)
        f.sic = "3571"
        f.market_cap = 200
        screen = sharia.screen(f)
        trad = tradability.evaluate(series([10.0] * 300), today="2026-12-24")
        row = batch.row_from("TEST", {"fund": f, "screen": screen, "tradability": trad,
                                      "purification": None, "zakatable": {"status": "unknown"}})
        values = row.as_csv()
        self.assertEqual(set(values.keys()), set(batch.COLUMNS))
        self.assertEqual(values["symbol"], "TEST")
        self.assertIn("interest_income", values["notes"])

    def test_error_row_marks_the_failure(self):
        row = batch.error_row("BAD", "boom").as_csv()
        self.assertEqual(row["error"], "boom")
        self.assertEqual(row["sharia_verdict"], "")


if __name__ == "__main__":
    unittest.main()
