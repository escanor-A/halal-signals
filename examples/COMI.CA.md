# COMI.CA - Commercial International Bank Egypt (CIB) S.A.E.

Generated 2026-12-24T21:15:31 by halal-signals 0.2.0

Educational tool. It is not a recommendation, not a fatwa, and it does not place orders.

## 1. Can it be traded at all

**TRADEABLE (liquidity filter passed)**

| Check | Value | Rule | Result |
| --- | --- | --- | --- |
| history | 484 | >= 250 daily bars | pass |
| price floor | 129.97 | >= 1.0 EGP | pass |
| turnover | 292,831,874 | >= 1,000,000 EGP per session (20-session average) | pass |
| volume | 2,330,436 | >= 50,000 shares per session (20-session average) | pass |
| freshness | 1 | last bar within 5 calendar days | pass |

Last close 129.97 EGP on 2026-12-23. 20-session average turnover 292,831,874 EGP, average volume 2,330,436 shares. 1y volatility 29.35%, 1y max drawdown -18.04%.

Thresholds are project defaults, not a published standard. They live in `config.json`.

## 2. Halal screen

**Verdict: NON-COMPLIANT - financial ratios**

- AAOIFI SS 21 Interest-taking deposits / market capitalisation: 83.57% > 30.00%
- AAOIFI SS 21 Income from prohibited components / total income: 63.68% > 5.00%
- MSCI Islamic Non-permissible revenue including interest income / total income: 63.68% > 5.00%

### Business activity

Status: **unknown** - no industry label

_No industry classification from this provider. Business activity cannot be screened from nothing; supply the revenue split manually with a JSON override file passed to --override (see README, section 'When a field is missing')._

### Financial ratios

| Standard | Ratio | Value | Limit | Result |
| --- | --- | --- | --- | --- |
| AAOIFI SS 21 | Interest-bearing debt / market capitalisation | 13.14% | 30.00% | pass |
| AAOIFI SS 21 | Interest-taking deposits / market capitalisation | 83.57% | 30.00% | fail |
| AAOIFI SS 21 | Income from prohibited components / total income | 63.68% | 5.00% | fail |
| MSCI Islamic | Total debt / total assets | 2.44% | 33.33% | pass |
| MSCI Islamic | Cash and interest-bearing securities / total assets | 15.54% | 33.33% | pass |
| MSCI Islamic | Accounts receivable plus cash / total assets | n/a | 70.00% | unknown |
| MSCI Islamic | Non-permissible revenue including interest income / total income | 63.68% | 5.00% | fail |

- msci_receivables_70: Cannot be computed without: receivables: Yahoo/yfinance has no 'Accounts Receivable' for period 2025-12-31

Thresholds and their sources:

- **AAOIFI Shari'ah Standard No. 21, para 3/4/2** - <https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds>
  > the collective amount raised as loan on interest - whether long-term or short-term debt - does not exceed 30% of the market capitalization of the corporation
- **AAOIFI Shari'ah Standard No. 21, para 3/4/3** - <https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds>
  > the total amount of interest-taking deposits, whether short-, medium- or long-term, shall not exceed 30% of the market capitalization of total equity
- **AAOIFI Shari'ah Standard No. 21, para 3/4/4** - <https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds>
  > the amount of income generated from prohibited component does not exceed 5% of the total income of the corporation
- **MSCI Islamic Index Series Methodology (Dec 2025), section 2.2.1** - <https://www.msci.com/indexes/documents/methodology/2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf>
  > Total Debt / Total Assets, Financial Ratio Threshold 33.33% (entry buffer 30.00%, exit buffer 35.00%)
- **MSCI Islamic Index Series Methodology (Dec 2025), section 2.1 footnote 4** - <https://www.msci.com/indexes/documents/methodology/2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf>
  > derive more than 5% of their revenue (cumulatively) from the following activities ... (Sum of Revenue from prohibited activities including Interest Income) / (Total Income)

### Purification

- Interest income as a share of total income: 63.685%
- MSCI dividend adjustment factor: 0.3632
- Prohibited income per share (AAOIFI 3/4/6): 64.1353 EGP

_MSCI defines the factor as (Total Income - (Revenue from prohibited activities + Interest Income)) / Total Income (section 2.3). Only interest income is measurable from XBRL, so the figure here is an upper bound on what must be purified._

## 3. Fair value

No fair value is printed here on purpose. A number would need assumptions this tool refuses to invent.

What the reported figures do say:

| Measure | Value | How it was computed |
| --- | --- | --- |
| P/E | 3.26x | market cap / net income (both reported) |
| P/S | 2.22x | market cap / revenue (both reported) |
| EPS (reported) | 24.93 EGP | net income / shares outstanding |

What a fair value would still need, and where to get it:

| Input | Free source | Paid source |
| --- | --- | --- |
| Revenue, net income, operating income | SEC EDGAR XBRL company facts (this tool) <https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json> | Financial Modeling Prep, EODHD, Alpha Vantage <https://site.financialmodelingprep.com/developer/docs> |
| Free cash flow (operating cash flow - capex) | SEC EDGAR XBRL: NetCashProvidedByUsedInOperatingActivities - PaymentsToAcquirePropertyPlantAndEquipment <https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json> | same as above |
| Shares outstanding and market capitalisation | EDGAR dei:EntityCommonStockSharesOutstanding x last close (Yahoo chart) <https://www.sec.gov/edgar/sec-api-documentation> | - |
| Risk-free rate | FRED DGS10 (10-year US Treasury yield), CSV, no key <https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10> | - |
| Equity risk premium | Damodaran's published ERP table (NYU Stern), updated yearly <https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ctryprem.html> | - |
| Forward EPS / consensus growth | not available | Financial Modeling Prep, EODHD, Zacks, Refinitiv <https://eodhd.com/financial-apis/> |
| Dividends per share | Yahoo chart API dividend events; EDGAR CommonStockDividendsPerShareDeclared <https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=5y&interval=1d&events=div> | - |

Run `python -m hs dcf --help` to compute a DCF once you have chosen the assumptions yourself.

## 4. Technical picture

Last close 129.9700 EGP on 2026-12-23.

| Indicator | Value | Period / rule |
| --- | --- | --- |
| SMA(20) daily | 125.68 | 20 sessions, simple |
| SMA(50) daily | 125.50 | 50 sessions, simple |
| SMA(200) daily | 131.22 | 200 sessions, simple |
| RSI | 62.2 | 14 sessions, Wilder |
| MACD | 0.3275 | EMA(12) - EMA(26) |
| MACD signal | -0.1294 | EMA(9) of MACD |
| MACD histogram | 0.4568 | MACD - signal |
| ATR | 2.2881 (1.76%) | 14 sessions, Wilder |
| Volume vs 20-session average | 0.94x | last session |
| Volume vs 50-session average | 0.68x | last session |

### Multi-timeframe

| Check | Daily | Weekly |
| --- | --- | --- |
| price above SMA(20) | pass | pass |
| price above SMA(50) | pass | fail |
| price above SMA(200) | fail | fail |
| SMA(50) above SMA(200) | fail | fail |

Daily checks: **2/4** - weekly checks: **1/4**. Agreement: **conflict (mixed daily vs bearish weekly)**.

The vote rule is fixed: each timeframe is bullish when at least 3 of its 4 checks pass, bearish when at most 1 passes, mixed otherwise.

### Support and resistance

Rule: swing high/low = the highest/lowest of 5 bars on each side; points within 0.5 x ATR(14) are one zone; last 250 sessions, 32 swing points found.

| Zone | Price | Distance | ATR units | Touches | Last touch |
| --- | --- | --- | --- | --- | --- |
| Resistance | 131.4300 | 1.12% | 0.64 | 2 | 2026-05-21 |
| Resistance | 133.4700 | 2.69% | 1.53 | 3 | 2026-02-12 |
| Resistance | 135.3500 | 4.14% | 2.35 | 1 | 2026-08-20 |
| Support | 129.5967 | -0.29% | -0.16 | 3 | 2026-03-11 |
| Support | 127.0300 | -2.26% | -1.28 | 4 | 2026-12-07 |
| Support | 123.8600 | -4.70% | -2.67 | 1 | 2026-11-26 |

### Reading

**What looks constructive**

- MACD is above its signal line and the histogram is widening

**What looks tired**

- price is -0.95% from the daily SMA(200) at 131.22 EGP
- daily SMA(50) sits below SMA(200)
- weekly SMA(30) sits below SMA(40)
- weekly checks pass only 1/4

**Neutral**

- RSI(14) at 62.2: no extreme

- nearest support 129.60 EGP (-0.29%, 3 touches, last 2026-03-11)
- nearest resistance 131.43 EGP (+1.12%, 2 touches, last 2026-05-21)

_A description of what the indicators show, not a buy or sell recommendation. Every number above is arithmetic on the price series with the period stated; no chart pattern is claimed unless the rule in this module found it._

## 5. What is moving the stock

### Price

1m 2.77%, 3m 1.46%, 6m -2.64%, 12m 21.81%. Above the 200-day average: False. Distance from the 52-week high: -9.43%.

_Momentum describes the past. It is not a forecast._

### Company filings

No SEC CIK: this listing does not file with the SEC, so there is no filing feed here.

### News headlines

- Wed, 23 Dec 2026 - [Commercial International Bank - Egypt (CIB) S.A.E. Market Cap – EGX:COMI - TradingView](https://news.google.com/rss/articles/CBMidkFVX3lxTFBhaGxRQU4yVmFFU05YMVp6MC1waXNBSHg4YW1tOE44YzNZMXg3U290QW5WdGJoTUxBMXp1VF9tSG1jVVhMbHRlSW1jRHptTUZyaTlzbnJGelROQ2xuaFY0YTBLR2RaMThEWmVGT1R3S0N1NDVSdXc?oc=5)
- Fri, 23 Oct 2026 - [COMMERCIAL INTERNATIONAL BANK EGYPT S A E (CBKD) Equity Price and Quote - London Stock Exchange](https://news.google.com/rss/articles/CBMinwFBVV95cUxNZ2sxVnhtalJDS0JWUHVMNzZRUERhT2dJT1BnYkIwS0k3SEVSdlAwZjBzSV9BUFpzY2p1R1VKY250RGlaZmRIdTFlSXVuVEVGdnZZWUhXT2dreC1iVUlhUmhsbERkX1BZNjczWkQ4bHdsWUlTdjVHMi1WRnNFZ216dUVmVmhkdVVFN3NMZ3gydE9yc21RYk5TS0hQSE82bFk?oc=5)
- Mon, 14 Dec 2026 - [ETFs Investing in Commercial International Bank - Egypt (CIB) S.A.E. Sponsored GDR RegS Stocks - TradingView](https://news.google.com/rss/articles/CBMiXkFVX3lxTE1kZmlxN3N4OUZzR2xxc1Iyd2pPT3JDSG16ekFVYUZWejlnTDZpTGl5OEk2TG0wd0ZGLTFNb2MxUk14Zm0wYkNGQ0x3TEZZckdYaE00dWRhSVFhNVlXelE?oc=5)
- Mon, 05 Oct 2026 - [CIB signs a cornerstone investment agreement for an investment of up to EGP 2bln in MNT-Halan’s proposed offering - Zawya](https://news.google.com/rss/articles/CBMihAJBVV95cUxOeEZhYzU4TFYxTjhtV1lFUDdqQjdzMTNBRGFGUjFZSEJ6eFZGa3FGLUl0bkJQNm5Oamg2dGZjUVliNi10eDRCSG1uaTNCd1NFajFaVGlyMUJwWFBHSUNVSTZOZXhpejRlTGc5UVFGcDQ2eW4xQlk3cW0xT2xaSFI0cmp5eEpDRjFHWk51V3ByRlBQS29IWjcxUXNrbXB2YjJnR3VmSkp1QjEzdTQ0YjNoMUNDb3BSM3JUTGhqSkFqdmZfNjhCT0JLTTdnNk94UlV5ZU9lSExraEZNclR1UGJ3MkhpS1h2dFFCbkFDeDBMNW5LX0hfdXdIallrWnIyU0Jsa0tCTQ?oc=5)
- Thu, 08 Jun 2017 - [Commercial International Bank Egypt (CIB) S.A.E. (CIBEY) Stock Price, News, Quote & History - Yahoo! Finance Canada](https://news.google.com/rss/articles/CBMiU0FVX3lxTE5IakxvQmQxWU8wTW5DSlNpTmp0bnZGdnNVZktCWnE0SkJsZWNIQmJQUXo2TmRJcU9oWTAzUHZXXy1BRzI3TS1JSHhWMGRGTVJaT3dJ?oc=5)
- Mon, 05 Oct 2026 - [Egypt’s CIB to invest up to EGP 2bn in MNT-Halan share offering - Daily News Egypt](https://news.google.com/rss/articles/CBMiowFBVV95cUxOZTJYbnhwa1ZmdU9Ya0FpSF9XVHQ0dkxVZzMyZmlfRGJfYW5ocW5sOEVheEtYTGVZTjI2c0RSWVJ0cnczd2ZiOENXWS0wR0Rfck9HNDNSU0ZFTG1YOEtqS0tWMU5NZ050MEhlTUxsODIxS0R2MXRhVl9KUDZRLVd0R2x2UEpUT1hJdnEwUW1CQmpZeGttZGNTR3RyQTJCWk81NTNB?oc=5)
- Tue, 21 Jul 2026 - [CIB 2Q26 Earnings Release – Company Announcement - Financial Times](https://news.google.com/rss/articles/CBMilgFBVV95cUxNeS04dnJfallUSS1pN01IZ3lIQUh1ZmduYlJPT0ZrMVdpdzVleU9nYnpGNVlMc0Q1NHpUMXduR0E4U3k0REt4cEZla1I1NDFTd2Qtc0wwT2JXVXQ0Vk9aRzdGeXlOOHlrM01oeHhmdVdtdGJlZXdUU1NCQ2haUUZNTlhlUnNQQXpaZ09vOGptbURHSmdyWHc?oc=5)
- Thu, 25 Jun 2026 - [COMI Forecast — Price Target — Prediction for 2027 - TradingView](https://news.google.com/rss/articles/CBMidkFVX3lxTFB2LVRZTVN2YjAxY19wNFAtU2pyVHpjQ3FrWGk4YXhyV2REU0VycjFFVGN4QzhIVno3cVFJbnpQTnFWUWVlM1hOUjR3QzM0SVRCTUpvY0xCNGpKQlE5Yll3aTY0U3BpWkIxWjlQTTJuWURud1NsSHc?oc=5)

_Headlines and dates only. No sentiment score is invented here._

### What the headlines are about

| Event type | Headlines | Words that triggered it |
| --- | --- | --- |
| deal / contract | 1 | agreement, signs |
| earnings | 1 | earnings, q2 |
| guidance | 1 | forecast |
| analyst action | 1 | price target |

Outlets: TradingView, London Stock Exchange, Zawya, Yahoo! Finance Canada, Daily News Egypt, Financial Times, Barron's, Simply Wall St.

_Tags come from a keyword list and show the words that triggered them. There is no sentiment score here: a number like that would look like understanding and would not be one. Headlines are also not causes - the older report in this repo makes the same point._

### Dated events

- Company calendar: Yahoo returned no calendar for this symbol

| Macro series | Date | Level |
| --- | --- | --- |
| 10-year US Treasury yield (%) | 2026-12-22 | 5.02 |
| CBOE volatility index | 2026-12-23 | 15.68 |
| Brent crude, USD per barrel | 2026-12-22 | 93.05 |

_Levels today, not a release schedule._

no events file supplied. A dated economic calendar (Forex Factory and similar) has no free API, so the tool does not invent one: keep a small CSV and pass it with --events.

### Startups and new listings

Private fundraising rounds (SEC Form D) and IPO registrations (S-1) filed recently:

- 2026-12-23 - [D - CFPE Mosaic SPV, L.P. (0002172076) (Filer)](https://www.sec.gov/Archives/edgar/data/2172076/000217207626000001/0002172076-26-000001-index.htm)
- 2026-12-23 - [D - JREF II-A IOS POV, LP (0002166919) (Filer)](https://www.sec.gov/Archives/edgar/data/2166919/000216691926000001/0002166919-26-000001-index.htm)
- 2026-12-23 - [D - Tribexa Inc. (0001932687) (Filer)](https://www.sec.gov/Archives/edgar/data/1932687/000193268726000007/0001932687-26-000007-index.htm)
- 2026-12-23 - [D - NZE, LLC (0002171369) (Filer)](https://www.sec.gov/Archives/edgar/data/2171369/000217136926000001/0002171369-26-000001-index.htm)
- 2026-12-23 - [D/A - Actions Flagship Fund IV LP (0002092980) (Filer)](https://www.sec.gov/Archives/edgar/data/2092980/000209298026000002/0002092980-26-000002-index.htm)
- 2026-12-23 - [D - JREF II IOS POV, LP (0002166924) (Filer)](https://www.sec.gov/Archives/edgar/data/2166924/000216692426000001/0002166924-26-000001-index.htm)
- IPO: 2026-12-23 - [S-1/A - Fly-E Group, Inc. (0001975940) (Filer)](https://www.sec.gov/Archives/edgar/data/1975940/000121390026132627/0001213900-26-132627-index.htm)
- IPO: 2026-12-23 - [S-1/A - Nauticus Robotics, Inc. (0001849820) (Filer)](https://www.sec.gov/Archives/edgar/data/1849820/000121390026132622/0001213900-26-132622-index.htm)
- IPO: 2026-12-23 - [S-1/A - Rafex Gold Corp. (0002152921) (Filer)](https://www.sec.gov/Archives/edgar/data/2152921/000168316826009778/0001683168-26-009778-index.htm)
- IPO: 2026-12-23 - [S-1/A - Rezera Inc. (0002141583) (Filer)](https://www.sec.gov/Archives/edgar/data/2141583/000110465926140673/0001104659-26-140673-index.htm)

_US filings only. Form D covers private placements by US issuers; it does not cover seed rounds in Egypt or the Gulf. For MENA startup funding there is no free structured source: MAGNiTT and Crunchbase are paid subscriptions._

### Not available from this tool

- Startup funding rounds (Egypt / Gulf): MAGNiTT, Crunchbase (paid)
- Analyst estimates, price targets, consensus growth: FMP, EODHD, Zacks (paid)
- Options flow / short interest history: exchange data feeds (paid)
- Insider buying/selling amounts: Form 4 filings exist on EDGAR; the amounts are inside the XML and are not parsed yet
- Real-time quotes / order book: broker feed; this tool is end-of-day only
- Economic calendar / rates decisions: Forex Factory calendar (scrape or paid API)

## 6. Prediction, measured

**No edge measured: the conditional rate is not better than the unconditional one.**

Condition today: close below the 200-session average.

| Horizon | Up-move probability | Cases | 95% interval | Unconditional | Verdict |
| --- | --- | --- | --- | --- | --- |
| 5 sessions | 39.0% | 59 | 27.6% - 51.7% | 46.8% | no edge measured |
| 20 sessions | 47.7% | 44 | 33.8% - 62.1% | 46.0% | no edge measured |
| 60 sessions | n/a | 4 | - | - | only 4 historical days matched this condition; a rate from that is noise |

A base rate is not a model: it is the frequency of an up move on past days that looked like today. The interval is the honest part - when it overlaps the unconditional rate, there is no edge to trade.

_This is a probability from historical frequencies, not a recommendation and not a price target. Execution is manual, on a demo account._

## 7. Entry and exit

Rule: buy when the close is above the 200-day average and above the 20-session high, stop 3.0x ATR(14), exit on a close below the average. Filled at the next session's open.

| Metric | Value |
| --- | --- |
| Trades | 8 |
| Win rate | 12.50% |
| Average win / loss | 20.92% / -3.75% |
| Total return | -7.72% |
| CAGR | -4.10% |
| Max drawdown | -15.22% |
| Buy and hold, same window | 59.57% |
| Time in the market | 20.87% |

- One symbol, one parameter set, no walk-forward. This measures what the rule did on this history, not what it will do next.
- Long only, no leverage, no shorting, no position sizing beyond one unit.
- Costs: 10.0 bps per side. Slippage beyond a gap-through stop is not modelled.
- Survivorship: the symbol exists today, so delisted failures of the same rule are not in the sample.
- No execution: this module never talks to a broker and never places an order.

## 7b. Capital plan for this setup (arithmetic, not advice)

Assumed account: 50,000. Entry 129.9700, stop 123.5457 (4.94% away), from a 3.0x ATR(14) stop.

| Item | Value |
| --- | --- |
| Risk per trade | 1.00% = 500.00 |
| Shares by risk budget | 77 |
| Shares by position cap | 76 |
| **Position** | **76 shares = 9,877.72** |
| Actual risk if the stop is hit | 488.25 (0.98%) |
| Target at 2R | 142.8186 |
| Target at 3R | 149.2429 |

- Capped by the maximum position size, not by the risk budget.

Sizing comes from the stop distance, never from conviction. The percentages are project defaults in `config.json`; change them to your own and the numbers follow.

## 7c. Strategies: rules, out-of-sample record, and what fired

_No strategy has its entry rule true on 2026-12-23._

| Strategy | Rule (entry) | In-sample | Out-of-sample | Verdict |
| --- | --- | --- | --- | --- |
| trend_ma_macd | close > SMA(200) AND SMA(50) > SMA(200) AND MACD crosses above its signal line on this bar | 25 trades, 5.22% | 15 trades, -4.09%, win 13.33% | losing out of sample |
| breakout_20d_volume | close > highest high of the previous 20 sessions AND volume > 1.5 x 20-session average volume | 13 trades, 75.20% | 10 trades, -0.29%, win 30.00% | losing out of sample |
| pullback_uptrend | close > SMA(200) AND close < SMA(20) AND RSI(14) < 45 | 23 trades, 9.73% | 9 trades, 32.82%, win 55.56% | profitable out of sample |
| reversion_rsi30 | RSI(14) < 30 AND close > SMA(200) x 0.9 (not in a collapse) | 16 trades, -12.24% | 5 trades, -0.64%, win 40.00% | losing out of sample |

Stops and exits for each rule:

- **trend_ma_macd**: stop entry - 3 x ATR(14); exit close < SMA(50) OR MACD crosses below its signal line
- **breakout_20d_volume**: stop entry - 2 x ATR(14); exit close < lowest low of the previous 10 sessions
- **pullback_uptrend**: stop entry - 2 x ATR(14); exit RSI(14) > 60 OR close < SMA(200)
- **reversion_rsi30**: stop entry - 1.5 x ATR(14); exit RSI(14) > 55 OR close > SMA(20)

No strategy's entry rule is true on the last bar.

A recommendation here is a rule that fired plus its measured record. It is analysis, not an order, and no return is promised. A strategy that lost out of sample is shown as losing.

- Long only, next-bar fills, costs charged per side; the same caveats as hs/backtest.py.
- Parameters were chosen on the in-sample window; the out-of-sample result is the one that counts.
- 15 out-of-sample trades is a small sample: one good month can flip the sign.
- No execution. A recommendation is a description of a rule that fired, not an order.

## 8. Where every number came from

- Provider: **yahoo**, company Commercial International Bank Egypt (CIB) S.A.E., fiscal period 2025-12-31
- Currency: EGP
- Market capitalisation: 268,172,574,720 EGP - Yahoo Finance quote field marketCap = 268,172,574,720 EGP

| Field | Value | Source |
| --- | --- | --- |
| total_assets | 1,442,494,120,000 | Yahoo Finance balance sheet row 'Total Assets' (period 2025-12-31) |
| total_debt | 35,233,057,000 | Yahoo Finance balance sheet row 'Total Debt' (period 2025-12-31) |
| cash | 224,113,001,000 | Yahoo Finance balance sheet row 'Cash And Cash Equivalents' (period 2025-12-31) |
| shares_outstanding | 3,299,278,100 | Yahoo Finance balance sheet row 'Ordinary Shares Number' (period 2025-12-31) |
| revenue | 120,662,550,000 | Yahoo Finance income statement row 'Operating Revenue' (period 2025-12-31) |
| interest_income | 211,600,177,000 | Yahoo Finance income statement row 'Interest Income' (period 2025-12-31) |
| net_income | 82,238,852,000 | Yahoo Finance income statement row 'Net Income' (period 2025-12-31) |
| depreciation_amortization | 2,202,940,000 | Yahoo Finance income statement row 'Reconciled Depreciation' (period 2025-12-31) |
| cash_and_interest_securities | 224,113,001,000 | Yahoo Finance cash row + short-term investments row - no short-term investment row; cash only |
| receivables | unknown | Yahoo/yfinance has no 'Accounts Receivable' for period 2025-12-31 |
| inventory | unknown | Yahoo/yfinance has no 'Inventory' for period 2025-12-31 |
| current_liabilities | unknown | Yahoo/yfinance has no 'Current Liabilities' for period 2025-12-31 |
| operating_income | unknown | Yahoo/yfinance has no 'Operating Income' for period 2025-12-31 |
| ebitda | unknown | Yahoo/yfinance has no 'Normalized EBITDA' for period 2025-12-31 |

Price source: https://query1.finance.yahoo.com/v8/finance/chart/COMI.CA?range=2y&interval=1d&includePrePost=false&events=div%2Csplit

---

Written by halal-signals. The screens follow published standards; the trading rules do not promise profit.
