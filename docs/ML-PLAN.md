# Machine learning plan (phase 2, not built yet)

Status: **planned**. Nothing in this document runs today. The code in `hs/`
is the foundation the model will read from; the model itself does not exist in
this repository yet.

What the model will be: a **trend score** - a probability that the price is
higher N sessions from now. It is not a recommendation, not a price target and
not a religious ruling. Execution stays where it is today: Abdo places trades
by hand on a demo account. There is no broker connection anywhere in this
project and there will not be one.

---

## 1. Why a model, and why later

The trend factors in `hs/trend.py` are read one at a time: momentum says one
thing, the filing calendar says another, and nothing combines them. A model
combines them into one number and, more importantly, tells you whether the
combination has any out-of-sample skill at all.

It comes second because a model trained before the data pipeline is trustworthy
just learns the pipeline's bugs. Two things must exist first:

1. a **point-in-time** feature store (what was knowable on date X), and
2. enough history of the slow-moving features (news, Form D) to train on.

News and Form D have no free historical archive. Google News RSS and the EDGAR
latest-filings feed only describe *now*. So the daily snapshot collector is the
first deliverable, and the model starts on the features that *can* be rebuilt
from history (prices, filings, fundamentals).

---

## 2. The label

Primary: binary, per symbol, per date.

```
y = 1  if  close[t + 20] / close[t] - 1 > cost_threshold   else 0
```

- Horizon: **20 sessions** (about a month). Long enough that daily noise does
  not dominate, short enough to get a usable number of independent samples.
- `cost_threshold`: 0.20% (20 bps), the assumed round-trip cost already used in
  `hs/backtest.py`. A move smaller than the cost is not a win.
- Class balance must be reported per symbol. A 70/30 split changes how you read
  every metric afterwards.

Alternatives to test later: 5-session horizon, 3-class (down / flat / up),
regression on the forward return with a Huber loss. Not first: one label, one
honest evaluation.

---

## 3. Features the model will eat

Every feature is computed **as of a date** and may only use information
available on that date. The module that will supply it is named so the
implementation has no excuse to invent a source.

### 3.1 Price and liquidity (`hs/prices.py`, rebuildable from history)

| Feature | Definition | Leakage rule |
| --- | --- | --- |
| `ret_1m`, `ret_3m`, `ret_6m`, `ret_12m` | close-to-close returns over 21/63/126/252 sessions | uses bars up to and including t |
| `dist_52w_high` | close / max(close, last 252) - 1 | same |
| `above_sma200` | close > 200-session average | same |
| `sma50_minus_sma200` | (SMA50 - SMA200) / SMA200 | same |
| `volatility_1y` | annualised stdev of daily returns | same |
| `max_drawdown_1y` | worst peak-to-trough in 252 sessions | same |
| `log_turnover_20d` | log of average close x volume, 20 sessions | same |
| `zero_volume_days_60d` | count of sessions with no volume | same |
| `gap_frequency_60d` | share of sessions opening > 2% away from the prior close | same |

### 3.2 Filings (`hs/edgar.py`, rebuildable from history)

| Feature | Definition | Leakage rule |
| --- | --- | --- |
| `days_since_8k` | t minus the most recent 8-K **filing date** | filing date, never the report period |
| `count_8k_90d` | 8-K count in the trailing 90 days | same |
| `days_since_10q` | t minus most recent 10-Q filing date | same |
| `late_filer` | 1 if the latest 10-K/10-Q was filed after its period end by more than 90 days | same |
| `form4_buys_90d`, `form4_sells_90d` | insider Form 4 counts by transaction code | needs the Form 4 XML parser (roadmap) |

A filing's `filingDate` is the only date a strategy could have acted on. Using
`reportDate` or `period_end` is look-ahead bias, and it is the single most
common way a fundamentals backtest invents returns.

### 3.3 Fundamentals (`hs/fundamentals.py`, rebuildable from history)

| Feature | Definition | Leakage rule |
| --- | --- | --- |
| `debt_to_assets` | total debt / total assets | available only from the filing date of the report that contains it |
| `cash_to_assets` | cash + short-term investments / total assets | same |
| `receivables_to_assets` | (receivables + cash) / total assets | same |
| `fcf_yield` | (operating cash flow - capex) / market cap at that date | same |
| `pe_ttm` | market cap / trailing net income | same |
| `revenue_growth_yoy` | latest annual revenue vs the prior year | same |
| `net_margin` | net income / revenue | same |

Point-in-time rule: the FY2025 10-K filed 2026-02-10 becomes a feature on
2026-02-10. Before that date the model sees the FY2024 numbers.

### 3.4 News (`hs/trend.py`, forward-only)

| Feature | Definition | Status |
| --- | --- | --- |
| `news_count_7d`, `news_count_30d` | headline count | collectable from today, no free archive |
| `news_days_since_last` | t minus most recent headline date | same |
| `news_negative_share` | share of headlines matching a negative lexicon | needs a lexicon; only if we ship one with its source |

Headlines are timestamped by the outlet, not by us. The collector stores the
`pubDate` it saw and the fetch time, and features use the **later** of the two.

### 3.5 Startup and IPO activity (`hs/trend.py`, forward-only)

| Feature | Definition | Status |
| --- | --- | --- |
| `formd_count_30d_sector` | Form D filings in the same SIC group, trailing 30 days | forward-only |
| `formd_offering_sum_90d_sector` | sum of offering amounts | needs the Form D XML parser |
| `s1_count_90d_sector` | new IPO registrations in the sector | forward-only |

This is the weakest block: the free feed is US-only and has no history. In the
model it starts as a small, clearly labelled sector-context block, not as a
driver.

### 3.6 Market context (FRED, rebuildable from history)

| Feature | Definition |
| --- | --- |
| `dgs10_change_20d` | change in the 10-year Treasury yield over 20 sessions |
| `vix_level`, `vix_change_5d` | VIX close and 5-session change (FRED `VIXCLS`) |

---

## 4. Splits: how the evaluation stays honest

No random shuffling. Time-series walk-forward with purge and embargo:

```
fold k:  train [T0 .. T1]   purge 20 sessions   embargo 5 sessions   test [T2 .. T3]
```

- **Purge = 20 sessions**, the label horizon. A training row at `T1` has a label
  that reaches into `T2`; keeping it would leak the test period into training.
- **Embargo = 5 sessions** after the purge, because features use trailing
  windows that overlap the test block.
- **Minimum**: 5 folds, each with at least 500 test rows. Fewer folds means a
  single lucky period decides the story.
- **Per-symbol and pooled**: report both. A pooled model trained across symbols
  has more data but mixes different volatility regimes; per-symbol models are
  starved on 5 years of daily data.

Also forbidden: tuning anything on the test block, choosing the horizon after
seeing results, and dropping the folds that looked bad.

---

## 5. Model choice

Order of attempts, each one only if the previous one shows out-of-sample skill:

1. **Logistic regression** on standardised features. Interpretable coefficients,
   works with ~1,000 rows, and shows whether there is signal at all.
2. **Gradient boosting** (`sklearn.ensemble.HistGradientBoostingClassifier` or
   LightGBM) with early stopping on a validation fold. Handles interactions.
3. **Probability calibration** (isotonic or Platt) fitted on a validation block,
   so a "0.62" means something close to 62% and not just a ranking.

Not on the list: deep learning, LSTM price predictors, and anything trained on
a single symbol's 500 rows. The sample cannot support them, and a model that
cannot be explained cannot be checked.

---

## 6. Evaluation

Baselines the model must beat, not just "beat 50%":

| Baseline | Why it is the bar |
| --- | --- |
| Always-up | shows the base rate; in a bull market it is hard to beat |
| Buy and hold the same symbol | the return you get for doing nothing |
| The SMA200 + 20-session breakout rule already in `hs/backtest.py` | the honest technical baseline |

Metrics, reported **per fold and as a spread**:

- AUC and Brier score out-of-sample.
- Calibration curve (predicted probability vs realised frequency).
- Precision in the top decile of scores, and the average forward return of that
  decile net of the 20 bps cost.
- Feature-importance stability across folds. A feature that matters in one fold
  and vanishes in the next is noise.

**Ship rule**: if the median out-of-sample AUC across folds is not above 0.55,
or if the top-decile return does not survive costs, the model is not published
as a signal. It gets documented as a negative result, which is a real result.

---

## 7. Guardrails written into the code when it is built

- Every feature function takes `as_of: date` and a data frame that has already
  been truncated to it. A test asserts that no feature changes when future rows
  are appended.
- The label builder refuses to emit a label when `t + 20` is beyond the last
  bar (no silent fill).
- The training harness refuses to run if the purge window is shorter than the
  label horizon.
- The report prints the fold table, not a single score. A single number hides
  the fold that lost money.
- The score is labelled **trend score**, with the sentence: "a probability, not
  a recommendation; execution is manual on a demo account".

---

## 8. Milestones

| # | Deliverable | Depends on | Done when |
| --- | --- | --- | --- |
| M1 | Daily snapshot collector (`hs/store.py`, SQLite) for prices, filings, news, Form D | nothing | two weeks of daily snapshots exist and reload identically |
| M2 | Point-in-time feature builder (`hs/features.py`) with as-of tests | M1, Form 4 and Form D parsers | appending future rows changes no past feature value |
| M3 | Walk-forward harness (`hs/ml/evaluate.py`) with purge and embargo | M2 | the harness refuses a purge shorter than the horizon |
| M4 | Baseline + logistic model, evaluated per fold | M3 | fold table, calibration curve, baseline comparison in a report |
| M5 | Universe support (50+ symbols) for a pooled model | M4 | survivorship caveat printed with every pooled result |

M1 and M2 are the real work. M4 is the part people think of as "the AI".

---

## 9. What this will never do

- Place an order, connect to a broker, or touch an MT5 terminal.
- Produce a target price. The score is a probability of direction.
- Replace the Sharia screen. A halal verdict and a trend score answer
  different questions and are never combined into one number.
- Claim skill from a single backtest. Negative results get published too.
