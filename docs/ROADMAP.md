# Roadmap

## Done in v0.2 (this version)

- [x] Tradability filter on real daily data (price, turnover, volume, freshness, history)
- [x] Sharia screen with two published standards, every threshold cited
- [x] Business activity proxy from the SEC SIC code, with the proxy stated in the output
- [x] Fundamentals from SEC EDGAR (full provenance) and Yahoo (global, best effort)
- [x] "Unknown" is a real outcome: a missing field never becomes a pass
- [x] Purification figures per AAOIFI 3/4/6 and the MSCI dividend adjustment factor
- [x] Multiples from reported figures; DCF only with assumptions you supply
- [x] Trend factors: momentum, filings, news headlines, US funding rounds and IPOs
- [x] A long-only trend rule with next-bar fills, costs and honest caveats
- [x] Markdown report per symbol, offline test suite, Egyptian Arabic walkthrough

## Done in v0.4

- [x] **M1 snapshot store** (`hs/store.py`): SQLite tables for a daily price row
      per symbol, one fundamentals row per fiscal report, filing events and
      daily news counts. Writes are idempotent on the natural key, so a re-run
      of a fetch never duplicates a day or a filing.
- [x] **The as-of rule is enforced and tested.** Fundamentals are keyed by the
      day the numbers were public, not the fiscal end: `fundamentals_as_of()`
      returns the newest report visible on a date and nothing later. Our
      providers do not return the filing date in the same payload, so the
      importer applies a stated 90-day lag from the fiscal end (a delay, never a
      leak) and records that reason in the row's `source`. `tests/test_store.py`
      checks that a report filed later is invisible earlier, and that a missing
      figure stays NULL instead of becoming zero.
- [x] `python -m hs store --import 2222.SR AAPL --range 1y` imports real data and
      prints what is held per symbol. Measured on 24 Dec 2026: 2222.SR 249 price
      days + FY2025 report (total debt 363.6bn, cash 243.1bn, receivables
      165.4bn, revenue 1,671.2bn SAR, interest income 8.59bn), AAPL 251 price
      days, report not stored (Yahoo did not return a fiscal end for it here).
- [x] **M2 as-of feature builder** (`hs/ml/asof.py`): the price features plus
      fundamentals, filing counts and headline counts read from the store, each
      row using only what was public that day. `tests/test_asof.py` appends
      future prices, a later report, later filings and later headlines, then
      asserts that no past row moved. Measured on 24 Dec 2026 (AAPL, 975 rows,
      4 folds, 20-session horizon): price-only features median AUC 0.769,
      +store features 0.828, top decile +6.8% vs unconditional +2.2%. The same
      features on the live 5y series score 0.838, so the store adds no leak;
      the difference against the earlier 10y run (0.582, no edge) comes from the
      window, not from the new columns. That instability is the finding: a
      window-dependent AUC on 157-row folds is not an edge and is not published
      as one.
- [ ] Still missing for M1: the daily collector (a cron that imports the
      universe and appends news counts and filings), the Form D feed, and the
      history that only starts accumulating once the collector runs. Until that
      exists the store holds what a manual import put in it, and no model may
      claim a longer history than the rows show.

## The four layers

| Layer | Status | Notes |
| --- | --- | --- |
| 1. Sharia screening | **working** | business activity proxy, seven ratios from AAOIFI + MSCI, purification |
| 2. ML trend score | planned | [ML-PLAN.md](ML-PLAN.md) |
| 3. Analysis (technical, factors, news, events, prediction) | **working** | indicators with stated periods, swing-based support/resistance, multi-timeframe agreement, filings, news tagging, earnings and macro dates, measured base rates |
| 4. Capital management | **working** | sizing from the stop, open-risk cap, daily loss limit, drawdown limit, capped allocation |

## Done in v0.3

- [x] Purification on real dividends, per holding, with the ratio's source
- [x] Zakat with two methods, live nisab, per-currency totals, AAOIFI SS 35 citations
- [x] Batch screening with CSV export and a notes column for missing fields
- [x] Capital rules: position sizing, open risk, daily limit, drawdown, allocation
- [x] Measured prediction: base rates with sample size, 95% interval, "no edge measured"
- [x] Technical layer: SMA 20/50/200, RSI(14), MACD(12/26/9), ATR(14), volume ratios
- [x] Support and resistance from swing points, clustered by ATR, with touch counts
- [x] Daily/weekly agreement with a fixed voting rule
- [x] News event tagging without an invented sentiment score
- [x] Dated events: earnings, ex-dividend, FRED macro levels, manual events CSV
- [x] Competitor survey: [COMPETITORS.md](COMPETITORS.md)
- [x] Four strategies with written rules, in-sample and out-of-sample backtests
- [x] Recommendations tied to the rule that fired, its stop, targets and record
- [x] Capital presets for BNF and CIS with sources and documented/anecdotal/translation labels
- [x] Market profiles (US / Tadawul / EGX): session, price limit, liquidity floor, tuning
- [x] Per-market backtests on 6-8 real symbols each, with a verdict that can be "no measured edge"
- [x] Phase 2 model: point-in-time features, purged walk-forward, logistic baseline

## Phase 2 - machine learning (planned, not built)

Full plan: [ML-PLAN.md](ML-PLAN.md).

The goal is a **trend score**: a probability that the price is higher 20
sessions from now, learned from the factors already in `hs/trend.py` plus the
fundamentals in `hs/fundamentals.py`. It is not a recommendation and it never
places an order; execution stays manual on a demo account.

The order of work matters, because a model trained before the data pipeline is
trustworthy learns the pipeline's bugs:

1. **M1 - daily snapshot store** (`hs/store.py`, SQLite) - **built, see below**:
   prices, filings, news and Form D, saved every day. News and Form D have no
   free history, so the clock only starts when this ships.
2. **M2 - point-in-time feature builder** (`hs/features.py`): every feature
   takes an `as_of` date. A test asserts that appending future rows changes no
   past feature value.
3. **M3 - walk-forward harness** with purge (20 sessions = label horizon) and
   embargo (5 sessions). No shuffling, no random splits.
4. **M4 - logistic regression first**, then gradient boosting; calibrated
   probabilities; compared against three baselines (always-up, buy and hold,
   the SMA200 breakout rule already in `hs/backtest.py`).
5. **M5 - a universe of 50+ symbols** for a pooled model, with the
   survivorship caveat printed alongside every result.

Ship rule: median out-of-sample AUC above 0.55 and a top-decile return that
survives the 20 bps cost. Otherwise the model is documented as a negative
result and not published as a signal.

The features the model will eat, with the leakage rule for each, are listed in
[ML-PLAN.md section 3](ML-PLAN.md#3-features-the-model-will-eat).

## Next (foundation work that unblocks phase 2)

- [ ] Parse Form D XML for offering size and industry (the feed only gives links today)
- [ ] Parse Form 4 XML for insider transaction amounts
- [x] Revenue-split input file: segment revenue from the 10-K, screened against the 5% rule, with a review state when coverage is incomplete
- [ ] MSCI M-Series thresholds (average market cap denominator, 49% receivables)
- [ ] Egyptian and Saudi fundamentals from the exchange filings (Tadawul, EGX) instead of Yahoo
- [ ] Dividend events from the Yahoo chart API, wired into the purification section
- [ ] Walk-forward parameter test instead of one in-sample run
- [ ] Form D and Form 4 XML parsing (amounts), which feeds both the trend report and the ML features
- [ ] A small local database so daily runs build history instead of overwriting a report

## Explicitly out of scope

- Order execution, broker connections, MT5 bridges. Signals are for Abdo to
  place on a demo account by hand. There is no code path here that can send an
  order, and there will not be one.
- A "haram/halal score". Two standards, printed side by side, is the honest
  output; a blended score hides the disagreement.
