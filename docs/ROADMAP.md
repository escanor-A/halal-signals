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
- [x] **M1 daily collector** (`hs/collect.py`, `python -m hs collect`): one run
      appends a day for every symbol in a basket - prices, the latest fiscal
      report, recent SEC filings and a headline count - and prints what it
      wrote per symbol plus what the store now holds. Re-running replaces a day
      instead of duplicating it (every write is keyed by symbol and date). A
      symbol that fails is recorded and the run continues; a Tadawul or EGX
      symbol records zero filings with the reason instead of borrowing someone
      else's. Cron line is in the module docstring. Measured on 25 Dec 2026 over
      the full basket (20 symbols): 24,829 price rows, 20 reports, 250 SEC
      filings (US only), 438 headlines, no failures.
- [x] **M1 Form D feed** in the collector: `python -m hs collect` now pulls the
      market-wide Form D stream (EDGAR current filings), parses each round's
      offering amount and industry with `hs/sec_forms.py`, and stores it in a
      `market_filing` table keyed by filing date, form, company and URL. Measured
      31 Dec 2026: 15 rounds stored in one run, amounts where the filing states
      them, NULL where it says "Indefinite". A broken feed is recorded
      (`market_filings_error`) and the day's prices are still written.
- [ ] Still missing for M1: history. Headline counts and the Form D stream only
      start the day the collector first runs, because neither feed has a free
      archive. Nothing is back-filled, and no model may claim a longer history
      than the rows show.

## M3 + M4 + wider universe: measured, and the answer is no

Built: `hs/ml/models.py` (logistic plus a small gradient-boosted tree ensemble in
numpy), `hs/ml/compare.py` (one pooled walk-forward, both models on the same
folds, three baselines in money terms), `hs/ml/universe.py` (the measurement
baskets), and `python -m hs mlab --market US|SA|EG|ALL`. Folds are contiguous in
time, purged by the 20-session label horizon, embargoed 5 sessions, and
standardised on training rows only.

Measured 24 Dec 2026, horizon 20 sessions, 20 bps cost in the label, 5 folds:

| basket | rows | symbols | model | median AUC | top decile | best baseline | edge |
| --- | --- | --- | --- | --- | --- | --- | --- |
| US | 9,750 | 10 | logistic | 0.607 | +3.64% | +1.30% | **+2.34%** |
| US | 9,750 | 10 | gbm | 0.581 | +3.19% | +1.30% | +1.89% |
| SA | 4,827 | 5 | logistic | 0.456 | +0.01% | -0.72% | +0.72% |
| SA | 4,827 | 5 | gbm | 0.443 | -1.12% | -0.72% | -0.41% |
| EG | 3,716 | 4 | logistic | 0.447 | -0.53% | +3.81% | -4.34% |
| EG | 3,716 | 4 | gbm | 0.453 | +4.01% | +3.81% | +0.19% |
| ALL | 18,293 | 19 | logistic | 0.565 | +3.24% | +1.42% | +1.83% |
| ALL | 18,293 | 19 | gbm | 0.531 | +1.77% | +1.42% | +0.36% |

The averages hide the thing that matters. Fold by fold on the pooled basket:

| fold | test window | AUC | top decile | best baseline | edge |
| --- | --- | --- | --- | --- | --- |
| 1 | 2023-09-06 .. 2024-04-28 | 0.586 | +3.78% | +2.27% | +1.51% |
| 2 | 2024-04-28 .. 2024-12-18 | 0.565 | +8.41% | +1.68% | +6.73% |
| 3 | 2024-12-18 .. 2025-08-14 | 0.589 | +3.93% | +0.68% | +3.24% |
| 4 | 2025-08-14 .. 2026-04-06 | 0.487 | +2.93% | +2.18% | +0.75% |
| 5 | 2026-04-07 .. 2026-11-25 | 0.479 | -2.83% | +0.71% | **-3.54%** |

**Verdict: no edge today.** The rank skill is real in the first three folds
(2023-09 to 2025-08) and gone in the last two: AUC below 0.5 means the ordering
is worse than random, and in the most recent fold the top decile loses to simply
holding the basket (hit rate 41%, -2.83% against +0.71%). A model that worked
until mid-2025 and has not worked since is a documented negative result, not a
signal, and nothing here is published as a recommendation.

Also measured: horizon 10 on the US basket gives AUC 0.563 and +1.51% against
+0.60% (edge +0.91%), so the decay is not an artefact of the 20-session horizon.

What would be needed before any claim: more folds, a longer history than Yahoo
gives for free, delisted names (the current baskets are survivorship-biased and
that flatters every long-only number here), and a reason to believe the 2023-25
effect is not a regime that has ended.


### Ten years instead of five (same basket, 8 folds)

The 5-year run above says "no edge today". The 10-year run says why: the skill is
real but it fails in specific regimes. 22,330 pooled rows, 8 folds:

| fold | test window | AUC (logistic / gbm) | top decile | best baseline | edge |
| --- | --- | --- | --- | --- | --- |
| 1 | 2019-01 .. 2019-12 | 0.455 / 0.484 | +3.80% | +2.41% | +1.39% |
| 2 | 2019-12 .. 2020-12 | 0.564 / 0.576 | +3.61% | +1.95% | +1.66% |
| 3 | 2020-12 .. 2021-12 | 0.552 / 0.557 | +9.70% | +2.61% | +7.09% |
| 4 | 2021-12 .. 2022-12 | 0.504 / 0.524 | -0.59% | -0.15% | -0.44% |
| 5 | 2022-12 .. 2023-12 | 0.604 / 0.638 | +7.54% | +1.77% | +5.77% |
| 6 | 2023-12 .. 2024-12 | 0.581 / 0.568 | +5.66% | +1.96% | +3.69% |
| 7 | 2024-12 .. 2025-12 | 0.601 / 0.594 | +6.48% | +1.13% | +5.35% |
| 8 | 2025-12 .. 2026-11 | 0.462 / 0.469 | -0.49% | +1.07% | -1.56% |

Six of eight folds have a positive edge; the average is +2.88% (logistic) and
+2.34% (gbm) over the best baseline. The two failures are not random: fold 4 is
the 2022 drawdown year and fold 8 is the last twelve months, where AUC falls
below 0.5 and the top decile loses to holding.

So the honest verdict is narrower than "no edge" and much narrower than "edge":
the ranking has carried information across most of the last decade, it is weak
(AUC around 0.56-0.60), it disappears in falling or regime-changing markets, and
**it is absent in the most recent year**. That is not something to trade, and it
is not published as a recommendation. Anything stronger needs delisted names and
a longer, cleaner history than Yahoo provides.


### Cross-asset and seasonal context (`hs/ml/context.py`, `mlab --context`)

Added after the 2022 fold failed: market return (21 and 63 sessions, equal-weight
mean of every stored symbol), breadth (share of symbols above their own 200-day
average) and a smooth month pair. Same basket, same folds, US, ten years:

| | folds with a positive edge | mean edge | last fold (2025-12 .. 2026-11) |
| --- | --- | --- | --- |
| without context | 6 of 8 | +2.88% | AUC 0.462, edge -1.56% |
| with context | 8 of 8 | +3.17% | AUC 0.497, edge +0.57% |

The context columns fix the fold that failed hardest (2022: AUC 0.504 to 0.548,
edge -0.44% to +3.17%) and lift the average. They do **not** create an edge in
the last twelve months: AUC 0.497 is a coin flip and +0.57% over the baseline is
noise. Nor do they generalise: on the Saudi and Egyptian baskets, with the same
columns, AUC stays at 0.453-0.487, so neither market shows rank skill.

Read this honestly: the context features were chosen after looking at which fold
failed, so their improvement is an in-sample design decision, not an
out-of-sample result. The emerging-market failure is the evidence that it does
not travel.


### Kronos forecaster: experimental, measured, and it loses

Added as a research module (`hs/kronos_forecast.py`, `python -m hs kronos`) after
Abdo asked for it. Kronos-mini, zero-shot, on the equity markets this project
covers, scored against a persistence baseline on held-out dates with a 20 bps
cost. Measured 25 Dec 2026: on AAPL (100 evaluation dates) it loses to
persistence at every horizon (MAPE 1.79% vs 1.15% at h=1, 9.99% vs 4.02% at
h=20) with directional accuracy 45%/41%/32%; on 2222.SR (30 dates) it loses at
every horizon; on COMI.CA it wins only at h=5 (30 overlapping windows, and it
still loses at h=1 and h=20). Full tables and sources: [KRONOS.md](KRONOS.md).

It stays behind a flag: it is not imported by the screen, purification, zakat or
strategy layers, and it is not a signal. If someone wants it to be more than
that, the next honest step is fine-tuning on these markets and re-scoring, not
tuning the evaluation.


## SEC forms: the amounts are now read, not guessed

`hs/sec_forms.py` parses the two filings that carry numbers the feeds only link
to, and both are wired into commands:

- **Form D** (`python -m hs startups`): offering size, amount sold, amount
  remaining, industry group, revenue range, investor count, related persons,
  amendment flag. Measured on the live feed 26 Dec 2026: Tribexa Inc. (Other
  Technology) offered $2,000,000 and had sold $200,000; NZE, LLC (Manufacturing)
  offered $3,000,000 and had sold $2,800,000. Two pooled funds in the same batch
  declared "Indefinite" and the report says "not stated" for them, because that
  is what the filing says: an indefinite offering is not a $0 offering.
- **Form 4** (`python -m hs insiders AAPL`): owner, role, security, date, code,
  shares, price, value, shares held after. Measured 26 Dec 2026 on AAPL: three
  filings parsed, 0 purchases, 3 open-market sales worth $1,690,079, plus an
  option exercise and two tax-withholding rows whose price is genuinely absent
  (reported as n/a, not as zero).

Two EDGAR quirks handled and documented in the module: a Form 4 link from the
submissions API points at the XSL-rendered HTML view and has to be rewritten to
the raw XML, and amount fields are sometimes text ("Indefinite", "Decline to
Disclose"), so a number is returned only when the text is a number.

Coverage limits, stated in the output: Form 4 exists for US issuers only. A
Tadawul or EGX symbol returns "no free insider feed for this listing" rather
than an empty list that reads like "no insider buying".


## MSCI M-Series: the same three ratios on an average market cap

`hs/msci_m.py` plus `python -m hs mseries SYMBOL [--from-store] [--existing] [--exclude-debt]`.
The M-Series keeps MSCI's three numerators and swaps the denominator from total
assets to the issuer's average market capitalisation over the last 36 months
(methodology section 2.2), with an Entry Buffer for a new name and a looser
Financial Ratio Threshold for an existing constituent (section 2.2.2):

| ratio | entry buffer | financial ratio threshold |
| --- | --- | --- |
| Total debt / average market cap | 30.00% | 33.33% |
| Cash and interest-bearing securities / average market cap | 30.00% | 33.33% |
| Accounts receivable plus cash / average market cap | 46.00% | 49.00% |

The 36-month average is built from real data: `--from-store` takes the last close
of each month from the snapshot store and multiplies it by the latest reported
share count, held constant through the window (free data has no share count per
month, and the output says so). Measured 27 Dec 2026:

- **2222.SR (Aramco)**: average market cap 6,482,177,580,791 SAR over 36 month-end
  closes. Debt 5.61% (limit 30%), cash 4.45% (30%), receivables plus cash 7.00%
  (46%) - **compliant** on the entry buffer.
- **AAPL**: average market cap 3,630,938,333,117 USD. Debt 2.15%, cash 1.56%,
  receivables plus cash 2.77% - **compliant**.
- **COMI.CA**: no price history in the store yet, so the denominator falls back to
  the current market cap and says so. Cash and interest-bearing securities 83.57%
  against a 30% buffer - **non-compliant**, the same conclusion the standard MSCI
  screen reaches; receivables are unknown for that issuer and stay unknown.

Two limits are stated in the output rather than smoothed over: a single-day market
cap is not an average (the module asks for month-end data and flags the
substitute), and the Sharia-compliant-debt exclusion that section 2.2 allows for
GCC countries, Egypt and others cannot be applied without a feed that labels such
debt - so the ratio is stricter than MSCI's, never looser.


## Tadawul and EGX: no free feed, so the number is typed and cited

The roadmap asked for Saudi and Egyptian fundamentals from the exchanges instead
of Yahoo. Checked on 28 Dec 2026:

- **Saudi Exchange (Tadawul)**: the site loads and serves prices and market
  summaries, but company financial statements are PDFs behind a JavaScript
  portal, and the data API needs a vendor agreement.
- **Egyptian Exchange (EGX)**: the listed-company pages do not answer an
  automated fetch, and disclosures are PDF attachments.

So the item is closed as **not available for free**, with the workaround built
rather than a scraper that turns a PDF into a number nobody can check:

- `python -m hs mena COMI.CA` prints which screening fields the provider actually
  delivered (with the exact row each came from), which are still unknown, where
  to look for them, and a ready-to-fill override template.
- `--override FILE` now works on `screen` and on `mseries`, and the source string
  carries the report name, the URL **and the page**. Measured on COMI.CA: six
  fields came from Yahoo with their rows named, `receivables` was the one gap,
  and the template asks for exactly that one field.

The rule stays: a figure is from a provider, or from a named page of a named
document, or it is unknown. A null in the override file stays unknown - it is
never read as zero.


## Dividends: purified payment by payment

The Yahoo chart API has always carried the dividend events; the purification
section only ever added them into one twelve-month figure. `hs/purification.py`
now exposes `dividend_events()` and `python -m hs purify FILE --detail` prints
each payment with its date, the non-permissible share applied on that date, and
the amount to give, plus a yearly total.

Measured 29 Dec 2026 on the example holdings:

- **2222.SR, 1,000 shares**: four payments in 2026 (24 Mar, 2 Jun, 20 Aug,
  17 Nov) of 0.3393 SAR each, 1,357.20 SAR received, **6.94 SAR to purify** at a
  0.51% non-permissible share.
- **AAPL, 20 shares**: four payments, 21.40 USD received, purification **n/a** -
  interest income is not in Apple's XBRL, so the share cannot be computed. The
  year line says "n/a" and "some payments unknown" instead of printing 0.00,
  which would read as "nothing owed".


## Walk-forward parameters: choosing them adds nothing

`hs/walkforward_params.py` plus `python -m hs wfparams SYMBOL --strategy trend_ma_macd`.
Time is cut into contiguous folds. On each training block every combination in the
grid is run (ATR stop multiple 1.5/2/3/4 for the trend rule; breakout lookback
10/20/40/60 with the same stop multiples), the best training return wins with at
least three trades required, and that choice is run untouched on the next block.
Each test block is also run with the default parameters and with buy-and-hold, so
the question is "did choosing beat not choosing", not "did it make money".

Measured 30 Dec 2026, four folds, ten years, costs on both sides:

| symbol | strategy | median chosen | median default | median buy & hold | folds choosing helped |
| --- | --- | --- | --- | --- | --- |
| AAPL | trend | +6.64% | +6.52% | +63.73% | 1 of 4 |
| AAPL | breakout | +0.49% | +1.64% | +63.73% | 1 of 4 |
| 2222.SR | trend | -1.50% | -1.81% | +2.83% | 1 of 4 |
| COMI.CA | trend | +2.20% | +1.32% | +39.98% | 2 of 4 |

**Verdict: parameter selection is not worth anything here.** In every run it
helped in one or two folds out of four, and the median moved by a fraction of a
percent over the fixed choice - well inside the noise of four folds. The rules
also lose badly to simply holding: on AAPL the trend rule returned +6.6% over the
periods tested against +63.7% for buy-and-hold. The breakout rule on AAPL is worse
with chosen parameters than with defaults.

So the parameters stay at their defaults in the report, and the earlier
per-market tuning is now documented as an in-sample choice whose out-of-sample
value is nil. This is a negative result and it is published as one.


## ML on twenty years, baseline first: no rank skill, and the money is a symbol bet

The instruction for this pass: temporal splits only, no future leakage, a simple
baseline before anything complex, and always compared with buy and hold. The
harness already does that (`hs/ml/compare.py`, `python -m hs mlab`); what changed
is the sample: ten US names with **twenty years** of daily history (48,770 pooled
rows), six contiguous folds, 20-session horizon, 20 bps cost.

| fold | test window | AUC (logistic / gbm) | top decile | best baseline | edge |
| --- | --- | --- | --- | --- | --- |
| 1 | 2010-06 .. 2013-03 | 0.506 / 0.517 | +1.16% | +1.23% | -0.06% |
| 2 | 2013-03 .. 2015-11 | 0.502 / 0.554 | +0.59% | +1.01% | -0.42% |
| 3 | 2015-11 .. 2018-08 | 0.526 / 0.548 | +3.78% | +1.77% | +2.01% |
| 4 | 2018-08 .. 2021-05 | 0.512 / 0.555 | +3.19% | +1.62% | +1.57% |
| 5 | 2021-05 .. 2024-03 | 0.540 / 0.546 | +5.59% | +1.46% | +4.13% |
| 6 | 2024-03 .. 2026-12 | 0.511 / 0.549 | +2.23% | +1.08% | +1.15% |

Median AUC 0.512 (logistic) and 0.549 (gbm): **no rank skill**, both under the
0.55 bar. Baselines over the same blocks: always-up and buy-and-hold both +1.35%
per 20 sessions, the SMA200 filter +1.17%.

So the money column says the top decile beat holding in four of six folds while
the AUC says the ordering is barely better than a coin. That disagreement has a
cause, and it is not skill: the top decile is **dominated by one or two symbols**.
In fold 3, XOM (144 rows) and NVDA (136) are 40% of the 696-row decile; in fold 5,
NVDA alone is 313 of 696, 45%. A model that ranks whole symbols high is running a
concentrated bet on those names, not predicting individual days. With ten symbols
that bet can pay for a while and then stop.

**Verdict: the baseline does not earn its place.** No rank skill on twenty years,
and the apparent money edge is symbol concentration. Nothing here is a signal and
nothing is a recommendation.

Also found and fixed while measuring: Yahoo silently downgrades `range=max` to
**monthly** bars (170 bars covering 1984-2026 for AAPL), which would have fed
monthly data into daily features. `hs/prices.py` now refuses a daily request whose
bars average more than ten days apart, with the message telling you to use 20y or
shorter. Twenty years is the longest daily history the vendor gives us.

Still missing for a real answer: delisted names. The basket is today's survivors,
which flatters every long-only number above, and no free source fixes that.


## Wider universe: thirty US names, and the edge disappears

The ten-name basket left one doubt: the top-decile money column looked good
because one or two symbols dominated it. So the basket was widened to 30 liquid
US names (same harness, same rules: contiguous folds, purge, embargo, 20-session
horizon, 20 bps cost) and the logistic baseline was run alone first.

143,496 pooled rows, six folds, twenty years:

| fold | test window | AUC | top decile | best baseline | edge |
| --- | --- | --- | --- | --- | --- |
| 1 | 2010-08 .. 2013-05 | 0.473 | +0.80% | +1.38% | -0.58% |
| 2 | 2013-05 .. 2016-01 | 0.488 | +0.55% | +0.50% | +0.04% |
| 3 | 2016-01 .. 2018-10 | 0.508 | +1.91% | +1.33% | +0.58% |
| 4 | 2018-10 .. 2021-06 | 0.492 | +2.02% | +1.36% | +0.66% |
| 5 | 2021-06 .. 2024-03 | 0.523 | +3.41% | +0.77% | +2.65% |
| 6 | 2024-03 .. 2026-12 | 0.495 | +2.58% | +1.25% | +1.33% |

**Median AUC 0.492 - below a coin flip.** Five of six folds sit under 0.52. The
top decile still edges the baseline in five folds, but the average edge is +0.78
percentage points over twenty sessions, which is inside the noise of a
20-session forward return and does not survive a fold-level sign test.

And the concentration that explained the ten-name result is gone: with 30 symbols
the top decile spreads across 29-30 names (fold 3: GE 251 of 2,049 rows, 12%;
fold 5: NVDA 358 of 2,049, 17%). What is left is not a symbol bet and not a
ranking skill - it is nothing measurable.

**Verdict: the baseline has no skill on 30 names over twenty years.** The earlier
ten-name "edge" was symbol concentration. This is the third negative ML result
in a row and it is published as one; no model goes further until the data
(survivorship-free universe) changes, not the architecture.


## Insider and Form D features: wired, measured, and honest about the history

Two new as-of feature groups in `hs/ml/asof.py`, both trailing 90 days and both
computed with a two-pointer pass so a 143k-row build does not run 143k queries:

- `insider_buy_90d`, `insider_sell_90d`, `insider_net_90d` from Form 4 totals,
  stored per symbol per collection day in a new `insider_day` table.
- `formd_count_90d`, `formd_amount_90d` from the market-wide Form D stream in
  `market_filing`.

`python -m hs collect --insiders` fills the insider table (it parses five Form 4s
per symbol, so it is opt-in: the default daily run stays fast). Measured 1 Jan
2027: AAPL produced one insider row, five filings, 3,383,982 of sales.

Two leakage tests were added: a row for a past date must not move when later
insider rows or later Form D filings are added, and the trailing window must only
count filings on or before the row's date.

**The honest part: these columns cannot be judged yet.** The store holds one
insider row and fifteen Form D rows, all from the last three weeks, against a
twenty-year backtest. So the features are zero for almost every row, and the
measured effect is nil: median AUC 0.495 (was 0.492), top decile +1.88% against
the best baseline +0.78% (was +0.78%): the same noise, moved by a rounding error.
No claim is made either way until the collector has run long enough for the
columns to mean something.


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

- [x] Parse Form D XML for offering size and industry (`hs/sec_forms.py`, wired into `startups`)
- [x] Parse Form 4 XML for insider transaction amounts (`python -m hs insiders SYMBOL`)
- [x] Revenue-split input file: segment revenue from the 10-K, screened against the 5% rule, with a review state when coverage is incomplete
- [x] MSCI M-Series thresholds (average market cap denominator, 49% receivables) - `hs/msci_m.py`, `python -m hs mseries SYMBOL`
- [x] Egyptian and Saudi fundamentals: checked, **no free structured feed** - shipped the honest path instead (`hs/mena.py`, `python -m hs mena SYMBOL`, `--override`)
- [x] Dividend events from the Yahoo chart API, wired into the purification section (`python -m hs purify --detail [--year 2026]`)
- [x] Walk-forward parameter test instead of one in-sample run (`hs/walkforward_params.py`, `python -m hs wfparams SYMBOL`)
- [x] Form D and Form 4 XML parsing (amounts), which feeds both the trend report and the ML features
- [x] A small local database so daily runs build history instead of overwriting a report (`hs/store.py` SQLite, filled by `python -m hs collect`)

## Explicitly out of scope

- Order execution, broker connections, MT5 bridges. Signals are for Abdo to
  place on a demo account by hand. There is no code path here that can send an
  order, and there will not be one.
- A "haram/halal score". Two standards, printed side by side, is the honest
  output; a blended score hides the disagreement.
