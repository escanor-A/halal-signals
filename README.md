# halal-signals

Four questions about a stock, answered from data that can be pointed at:

1. **Can I trade it at all?** Price, turnover, volume, freshness, history.
2. **Is it halal?** Business activity plus the financial ratios from
   AAOIFI Shari'ah Standard No. 21 and the MSCI Islamic Index methodology.
3. **What is it worth?** Multiples from reported figures, and a DCF that
   refuses to run without your own assumptions.
4. **What moves it, and when would I get out?** Momentum, filings, news,
   funding rounds, and a backtested entry/exit rule.

It does **not** place orders, connect to a broker, or produce a fair value out
of thin air. Every number in a report carries the filing, tag or URL it came
from, and a field nobody can supply is printed as `unknown`, never as a pass.

Arabic walkthrough, line by line: [SHARH-AR.md](SHARH-AR.md).
Every rule and its source: [docs/SOURCES.md](docs/SOURCES.md).
What the competing products do, feature by feature: [docs/COMPETITORS.md](docs/COMPETITORS.md).

## The four layers

The product is four layers, in this order. A layer never borrows authority
from the one above it: a good trend score does not make a stock halal, and a
halal verdict does not make it a good trade.

| # | Layer | Status | Where |
| --- | --- | --- | --- |
| 1 | **Sharia screening** - business activity, seven ratios from two published standards, purification | working | `hs/sharia.py`, `hs/purification.py` |
| 2 | **Machine learning trend score** - pooled walk-forward, logistic vs gradient boosting, three baselines, verdict in money terms | built, **no edge today** (measured) | `hs/ml/compare.py`, `python -m hs mlab`, [docs/ROADMAP.md](docs/ROADMAP.md) |
| 3 | **Analysis** - technical and factor analysis, news events, dated events, measured prediction | working | `hs/trend.py`, `hs/news.py`, `hs/calendar.py`, `hs/forecast.py` |
| 4 | **Capital management** - position size from risk and stop, risk per trade, daily loss limit, drawdown limit, allocation | working | `hs/risk.py` |

Layer 2 is measured, not promised: on ten US names over ten years the ranking
carried information in most folds (median AUC around 0.56-0.60) but not in the
last twelve months, and on the Saudi and Egyptian baskets it showed no rank skill
at all. The tables and the caveats are in [docs/ROADMAP.md](docs/ROADMAP.md).

An **experimental** candle forecaster (Kronos, MIT) also lives here, behind
`python -m hs kronos`, because Abdo asked for it. Measured against a persistence
baseline it loses at every horizon on AAPL and 2222.SR, and wins one cell out of
nine on COMI.CA. It is not a signal, it is not in any default path, and it does
not touch screening, purification, zakat or entry/exit: [docs/KRONOS.md](docs/KRONOS.md).

Layer 3's prediction is deliberately a **measured base rate** where layer 2 has
no edge: the historical frequency of an up move on days that looked like today,
with the sample size, a 95% interval, and the unconditional rate beside it.
When the interval overlaps the unconditional rate the report prints "no edge
measured". No probability is printed without that measurement.

---

## Install

Python 3.10 or newer. On Windows, tick **Add Python to PATH** in the installer.

```bat
git clone https://github.com/escanor-A/halal-signals.git
cd halal-signals
pip install -r requirements.txt
```

`requirements.txt` only holds `yfinance` and `pandas`. The Sharia screen, the
EDGAR client, the backtest and the report writer use the standard library
alone; `yfinance` is what makes non-US tickers (Saudi `.SR`, Egyptian `.CA`)
possible.

## Run

```bat
python -m hs screen 2222.SR
python -m hs screen AAPL MSFT COMI.CA --out reports
python -m hs trend 2222.SR
python -m hs startups
python -m hs backtest AAPL --range 10y --slow 200 --breakout 20
python -m hs technical 2222.SR
python -m hs forecast 2222.SR
python -m hs purify examples/holdings.example.json
python -m hs zakat examples/holdings.example.json --currency EGP
python -m hs batch AAPL MSFT 2222.SR --out screening.csv
python -m hs risk --account 50000 --entry 26.28 --stop 25.20
python -m hs sources
python -m hs selftest
```

Each `screen` writes `reports/<SYMBOL>.md` and prints one line per symbol:

```
2222.SR: TRADEABLE (liquidity filter passed) | COMPLIANT - on the rules that could be computed
COMI.CA: TRADEABLE (liquidity filter passed) | NON-COMPLIANT - financial ratios
```

The old single-file Aramco daily report still works: `python halal_signals.py`.

## What a verdict means

| Verdict | Meaning |
| --- | --- |
| `COMPLIANT - on the rules that could be computed` | every implemented ratio passed and the industry proxy found nothing prohibited |
| `NON-COMPLIANT - financial ratios` | at least one ratio is over its published limit; the report shows which |
| `EXCLUDED - business activity` | the industry is on the prohibited list (banks, insurance, tobacco, alcohol, casinos, hotels, cinema, defence) |
| `NEEDS REVIEW - business activity` | the industry proxy hit something that needs a human read of the segment note |
| `INCOMPLETE - data missing` | a ratio cannot be computed from what the provider gives; the missing field is named |

`INCOMPLETE` is a real answer, not a bug. A bank with no reported receivables,
or a company whose interest income is buried inside "other income", cannot be
cleared honestly, so it is not cleared.

## The Sharia screen

**Business activity.** MSCI excludes a company when more than 5% of revenue
comes from alcohol, tobacco, pork, conventional finance, defence, gambling,
music, hotels, cinema, adult entertainment or cannabis. Revenue splits are
paid data, so this tool uses the SEC SIC industry code as a proxy, labels it as
a proxy in every report, and lets you override it with the real split:

```json
{ "business": { "prohibited_revenue_pct": 0.0, "source": "10-K segment note, FY2025" } }
```

**The real revenue split.** The SIC proxy is the fallback. If you can read the
segment note, the screen uses your numbers instead:

```bat
python -m hs split my-split.json          # check the arithmetic first
python -m hs screen 2222.SR --override my-split.json
```

The file lists each activity, its revenue, whether it is prohibited, and the
source you took it from. The screen then compares the prohibited share with
MSCI's 5% limit. If the segments cover less than 95% of the reported revenue,
the answer is `review`, not `pass`: the missing part could change it.
`examples/revenue-split.example.json` is an empty template on purpose.

**Financial ratios.** Seven rules, each with the paragraph it comes from:

| Standard | Ratio | Limit |
| --- | --- | --- |
| AAOIFI 3/4/2 | interest-bearing debt / market cap | 30% |
| AAOIFI 3/4/3 | interest-taking deposits / market cap | 30% |
| AAOIFI 3/4/4 | prohibited income / total income | 5% |
| MSCI 2.2.1 | total debt / total assets | 33.33% |
| MSCI 2.2.1 | cash + interest-bearing securities / total assets | 33.33% |
| MSCI 2.2.1 | receivables + cash / total assets | 70% |
| MSCI 2.1 | non-permissible revenue incl. interest income / total income | 5% |

The two standards disagree on denominators and buffers. The report prints both
and does not blend them into a score, because a blended score hides the
disagreement.

**Purification.** Interest income as a share of total income, the MSCI
dividend adjustment factor, and the AAOIFI 3/4/6 per-share amount to give away.

## Purification and zakat

```bat
python -m hs purify holdings.json
python -m hs zakat holdings.json --method market --calendar lunar --currency EGP
```

`holdings.json` is `{"holdings": [{"symbol": "2222.SR", "shares": 1000}, ...]}`.
See `examples/holdings.example.json`.

**Purification** is the non-permissible share of income multiplied by the
dividends actually received in the last 12 months. The ratio is interest income
over total income (MSCI section 2.3); if you know the prohibited-activity
revenue share from a segment note, add it to the holding and the ratio uses it.

**Zakat** is 2.5% over a lunar year or 2.577% over a solar year (AAOIFI SS 35),
with nisab taken live from the gold or silver price and the FX rate. Two
methods, and the choice is yours: market value (shares as trade goods) or
zakatable assets (cash + receivables + inventory - short-term liabilities).
Totals stay per currency, because adding riyals to dollars needs an FX rate you
did not supply.

## Batch screening and CSV

```bat
python -m hs batch --symbols-file tickers.txt --out screening.csv
```

One row per symbol, one column per ratio, plus a `notes` column that lists
every field that could not be computed. A blank cell is never a pass: the notes
column says why it is blank.

## One strategy set, three markets

```bat
python -m hs market US
python -m hs market SA
python -m hs market EG
```

The same four strategies are not run with the same numbers everywhere. Each
market has a profile in `hs/markets.py`: session, trading week, price limit,
settlement, a liquidity floor in the local currency, and strategy parameters.

| Market | Session | Days | Price limit | Turnover floor | Trend SMA | ATR mult |
| --- | --- | --- | --- | --- | --- | --- |
| US | 09:30-16:00 New York | Mon-Fri | none (LULD bands) | 5,000,000 USD | 200 | 3.0 |
| Saudi (Tadawul) | 10:00-15:00 Riyadh | Sun-Thu | +/-10% | 1,000,000 SAR | 100 | 2.5 |
| Egypt (EGX) | 10:00-14:30 Cairo | Sun-Thu | +/-20% (lower for small caps) | 2,000,000 EGP | 100 | 2.5 |

Backtests on 6-8 real symbols per market, 10 years, in-sample 70% and
out-of-sample 30%, parameters fixed per market rather than fitted per symbol.
Full tables in `examples/market-US.md`, `market-SA.md`, `market-EG.md`.

| Market | What the out-of-sample window showed | Verdict |
| --- | --- | --- |
| US | trend -6.1% median (38% of symbols positive); reversion +4.4% median on 23 trades (71% positive) | measured edge in at least one strategy |
| Saudi | every strategy negative on the median; reversion -2.1%, trend -6.2% | **no measured edge in this market** |
| Egypt | trend +2.4% median, breakout +10.0% median, but the mean is far above the median, so one or two names carry it | measured edge in at least one strategy |

The Saudi result is reported as it is: on this basket, with these rules, there
is no measured edge. Egypt's median/mean gap is the warning that a handful of
names did the work.

## Strategies and recommendations

```bat
python -m hs strategies AAPL
python -m hs presets --detail bnf
python -m hs risk --account 50000 --entry 26.28 --stop 25.20 --preset bnf
```

Four strategies, each with its entry, exit and stop written in one sentence:
trend (price above SMA200, SMA50 above SMA200, MACD crossing up), breakout
(20-session high on 1.5x volume), pullback (uptrend, price dips below SMA20
with RSI under 45), and reversion (RSI under 30 outside a collapse).

Each is backtested on the first 70% of the history and then on the last 30%,
which the parameters never saw. The report prints both halves with the number
of trades, and the verdict says "losing out of sample" when it lost. On 10 years
of Aramco data two of the four lose out of sample; on Apple all four were
positive, on small samples of 5 to 15 trades. That is the honest picture: small
samples, and a rule that works on one symbol can lose on another.

A **recommendation** in this project is one sentence of facts: this strategy's
entry rule is true on the last bar, here are its stop and 2R/3R targets from the
rule, and here is what the rule did out of sample with the trade count. It is
analysis, not an order, and no return is promised.

## Capital rules

```bat
python -m hs risk --account 50000 --entry 26.28 --stop 25.20
python -m hs screen 2222.SR --account 50000    # adds a capital plan to the report
```

Position size = risk budget / distance to the stop, then capped by the maximum
position weight. The module also checks total open risk, the daily loss limit
and the drawdown limit before it says `ALLOWED`. Every percentage is a project
default in `config.json` and is printed with the calculation. These are
formulas, not recommendations, and nothing here places an order.

## Technical picture

Every report carries a technical section built from the price series, with the
period printed next to every number: SMA 20/50/200, RSI(14, Wilder), MACD
(12/26/9), ATR(14), and volume against its 20- and 50-session averages.

**Support and resistance** come from swing points, defined once and applied
everywhere: a swing high is the highest high of the 5 bars on each side, a swing
low the mirror, and points within 0.5 x ATR(14) of each other are one zone. The
table lists each zone with its distance from the price in percent and in ATR
units, how many times it was touched, and when it was last touched. No diagonal
trendlines, no patterns that only exist in hindsight.

**Multi-timeframe**: the same four checks (price above the fast, mid and slow
average, and the mid above the slow) run on daily bars (20/50/200) and on weekly
bars built from ISO weeks (10/30/40 weeks). Each timeframe votes bullish at 3 of
4 checks, bearish at 1 or fewer, mixed in between; the report prints the two
votes and whether they agree.

**The reading** is a few sentences listing what looks constructive, what looks
tired, and where the nearest support and resistance sit. It is a description,
not a recommendation, and a test in the suite asserts that the text never says
buy, sell, target or recommend.

## News and dated events

Headlines are counted, dated, grouped by outlet and tagged with a transparent
keyword list; every tag shows the words that triggered it. There is no
sentiment score, because a keyword-based sentiment number looks like
understanding and is not. Dated events cover the earnings date and ex-dividend
date from Yahoo (flagged as an estimate), FRED macro levels, and a CSV of
events you maintain yourself - a dated economic calendar such as Forex
Factory has no free API, so the tool does not pretend to have one.

## Fair value

The tool prints market multiples that are pure arithmetic on reported figures
(P/E, P/S, EV/EBITDA, FCF yield) and then stops. A per-share fair value needs
growth, discount rate and terminal growth. Those are your calls:

```bat
python -m hs dcf --fcf 4000000000 --growth 0.06 --years 5 --terminal 0.025 ^
                 --discount 0.11 --shares 2000000000 --debt 8000000000 --cash 3000000000
```

It prints the value, the cash-flow table, and a sensitivity grid, with a
warning that a 1-point change in the discount rate moves the answer more than
most research notes do. Where each input comes from, free or paid, is in
[docs/DATA-SOURCES.md](docs/DATA-SOURCES.md) and in every report.

## Trend factors

Available now, free: price momentum, company filings (8-K, 10-Q, 10-K, 20-F,
Form 4) straight from EDGAR, news headlines from Google News RSS, and new
private fundraising rounds plus IPO registrations from the SEC Form D and S-1
feeds.

Not available, and said so in the report: analyst estimates and price targets,
options flow, short interest history, real-time quotes, MENA startup funding
rounds (MAGNiTT and Crunchbase are paid), and the economic calendar.

The startup feed is US-only because Form D is a US filing. A seed round in
Cairo or Riyadh will not appear there, and the tool says that rather than
implying coverage it does not have.

## Entry and exit

One rule, written down so it can be checked: buy when the close is above the
200-day average and above the 20-session high, stop 3x ATR(14) trailed to the
highest close, exit on a close below the 200-day average. Fills happen at the
next session's open, never on the signal bar, and costs are charged per side.

The report prints trades, win rate, average win and loss, CAGR, max drawdown,
buy-and-hold over the same window, and time in the market. Then it prints the
caveats: one symbol, one parameter set, in-sample, no walk-forward, no
survivorship correction. A backtest is a description of the past.

There is no execution path in this repository. Abdo places trades by hand on a
demo account; nothing here can send an order.

## Machine learning (planned)

The next phase turns these factors into one **trend score**: a probability that
the price is higher 20 sessions from now. It is not built yet, and the plan is
written down before the code so the leakage rules are decided in advance:
[docs/ML-PLAN.md](docs/ML-PLAN.md).

The short version:

- Features come from what already exists here: momentum, filing dates, news
  counts, Form D activity, and the fundamentals ratios.
- Every feature is computed as of a date, using only what was knowable then.
  A 10-K filed in February changes a feature in February, not in December.
- Evaluation is walk-forward with a 20-session purge and a 5-session embargo.
  No shuffling, no random splits, no tuning on the test block.
- Baselines to beat: always-up, buy and hold, and the SMA200 breakout rule in
  `hs/backtest.py`.
- Ship rule: median out-of-sample AUC above 0.55 and a top-decile return that
  survives costs. Otherwise the result is published as a negative one.

A score is not a recommendation and not a target price. Execution stays manual,
on a demo account.

## Data sources

| Data | Source | Free | Key |
| --- | --- | --- | --- |
| Financial statements (US) | SEC EDGAR XBRL company facts | yes | no |
| Industry code and filings (US) | SEC EDGAR submissions | yes | no |
| Private placements, IPOs (US) | SEC EDGAR latest filings feed | yes | no |
| Daily prices | Yahoo Finance chart API | yes | no |
| Non-US fundamentals | Yahoo Finance via `yfinance` | yes | no |
| Risk-free rate | FRED (DGS10) | yes | no |
| Headlines | Google News RSS | yes | no |

EDGAR gives each figure with its XBRL tag, form, period and accession number.
Yahoo gives a row label and nothing else, so non-US reports are marked as the
weaker source. The report's last section lists every field, its value and where
it came from.

## When a field is missing

Supply it yourself, with a citation, and the report will carry the citation:

```json
{
  "symbol": "AAPL",
  "source_name": "Apple 10-K FY2025, Note 'Other income/(expense), net'",
  "source_url": "https://www.sec.gov/Archives/edgar/data/320193/...",
  "period": "2025-09-27",
  "fields": { "interest_income": 3750000000 }
}
```

```bat
python -m hs screen AAPL --override aapl-fy2025.json
```

## Limits, stated plainly

- Daily data only. No intraday, no order book.
- US filings are the strong path. Saudi and Egyptian tickers depend on Yahoo.
- The business screen is an industry proxy, not a revenue split.
- Interest income is missing for some filers and those ratios stay `unknown`.
- No analyst estimates, so no fair value beyond multiples and your own DCF.
- One symbol at a time; there is no portfolio view or position sizing.
- Not a fatwa. A scholar's ruling on a specific company can differ from a
  mechanical ratio screen, and when it does, the scholar wins.

## Project layout

```
halal-signals/
├── halal_signals.py      legacy single-file Aramco daily report
├── hs/                   the package
│   ├── net.py            HTTP with cache (stdlib only)
│   ├── prices.py         daily bars from Yahoo
│   ├── edgar.py          CIK lookup, XBRL facts, filing history
│   ├── fundamentals.py   EDGAR and Yahoo providers, provenance for every field
│   ├── tradability.py    liquidity and freshness filter
│   ├── sharia.py         AAOIFI + MSCI rules, activity proxy, purification
│   ├── revenue_split.py  business screen from a supplied segment split
│   ├── valuation.py      multiples, DCF, input sources
│   ├── trend.py          momentum, filings, news, startup radar
│   ├── technical.py      indicators, swing-based levels, multi-timeframe
│   ├── news.py           keyword event tagging, no sentiment score
│   ├── calendar.py       earnings, ex-dividend, FRED macro, manual events
│   ├── forecast.py       measured base rates with intervals
│   ├── purification.py   dividends x non-permissible income share
│   ├── zakat.py          two methods, live nisab, per-currency totals
│   ├── risk.py           sizing, open risk, daily and drawdown limits
│   ├── presets.py        capital presets, including BNF and CIS, with sources
│   ├── strategies.py     four strategies, in-sample and out-of-sample
│   ├── markets.py        US / Tadawul / EGX profiles
│   ├── market_backtest.py per-market baskets and verdicts
│   ├── batch.py          many symbols, one CSV row each
│   ├── backtest.py       one entry/exit rule, next-bar fills
│   ├── report.py         Markdown assembly
│   └── cli.py            command line
├── config.json           project defaults (not standards)
├── docs/                 sources, data availability, roadmap
├── examples/             real generated reports
├── tests/                offline unit tests
├── README.md
└── SHARH-AR.md           Egyptian Arabic walkthrough
```

## Disclaimer

Educational tooling. It is not investment advice, not a recommendation, and not
a religious ruling. Verify any figure against the company's own filing before
you risk money on it.
