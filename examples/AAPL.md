# AAPL - Apple Inc.

Generated 2026-12-24T21:15:18 by halal-signals 0.2.0

Educational tool. It is not a recommendation, not a fatwa, and it does not place orders.

## 1. Can it be traded at all

**TRADEABLE (liquidity filter passed)**

| Check | Value | Rule | Result |
| --- | --- | --- | --- |
| history | 501 | >= 250 daily bars | pass |
| price floor | 345.67 | >= 1.0 USD | pass |
| turnover | 14,721,935,755 | >= 1,000,000 USD per session (20-session average) | pass |
| volume | 43,102,103 | >= 50,000 shares per session (20-session average) | pass |
| freshness | 0 | last bar within 5 calendar days | pass |

Last close 345.67 USD on 2026-12-24. 20-session average turnover 14,721,935,755 USD, average volume 43,102,103 shares. 1y volatility 25.40%, 1y max drawdown -12.71%.

Thresholds are project defaults, not a published standard. They live in `config.json`.

## 2. Halal screen

**Verdict: INCOMPLETE - data missing**

- AAOIFI SS 21 Income from prohibited components / total income: Cannot be computed without: interest_income: no XBRL tag found among InvestmentIncomeInterest, InterestIncomeOperating, InterestIncomeExpenseNonoperating; total_income: interest income is unknown, so total income is unknown
- MSCI Islamic Non-permissible revenue including interest income / total income: Cannot be computed without: interest_income: no XBRL tag found among InvestmentIncomeInterest, InterestIncomeOperating, InterestIncomeExpenseNonoperating; total_income: interest income is unknown, so total income is unknown

### Business activity

Status: **pass** - Electronic Computers

_Proxy screen: MSCI excludes a company when more than 5% of revenue comes from a prohibited activity, and revenue splits are not in XBRL. A match here means 'look at the segment note', not 'this is haram'._

### Financial ratios

| Standard | Ratio | Value | Limit | Result |
| --- | --- | --- | --- | --- |
| AAOIFI SS 21 | Interest-bearing debt / market capitalisation | 1.56% | 30.00% | pass |
| AAOIFI SS 21 | Interest-taking deposits / market capitalisation | 1.13% | 30.00% | pass |
| AAOIFI SS 21 | Income from prohibited components / total income | n/a | 5.00% | unknown |
| MSCI Islamic | Total debt / total assets | 19.31% | 33.33% | pass |
| MSCI Islamic | Cash and interest-bearing securities / total assets | 14.02% | 33.33% | pass |
| MSCI Islamic | Accounts receivable plus cash / total assets | 24.85% | 70.00% | pass |
| MSCI Islamic | Non-permissible revenue including interest income / total income | n/a | 5.00% | unknown |

- aaoifi_income_5: Cannot be computed without: interest_income: no XBRL tag found among InvestmentIncomeInterest, InterestIncomeOperating, InterestIncomeExpenseNonoperating; total_income: interest income is unknown, so total income is unknown
- msci_income_5: Cannot be computed without: interest_income: no XBRL tag found among InvestmentIncomeInterest, InterestIncomeOperating, InterestIncomeExpenseNonoperating; total_income: interest income is unknown, so total income is unknown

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

- Interest income as a share of total income: n/a
- MSCI dividend adjustment factor: n/a

_MSCI defines the factor as (Total Income - (Revenue from prohibited activities + Interest Income)) / Total Income (section 2.3). Only interest income is measurable from XBRL, so the figure here is an upper bound on what must be purified._

## 3. Fair value

No fair value is printed here on purpose. A number would need assumptions this tool refuses to invent.

What the reported figures do say:

| Measure | Value | How it was computed |
| --- | --- | --- |
| P/E | 38.01x | market cap / net income (both reported) |
| P/S | 10.49x | market cap / revenue (both reported) |
| EV/EBITDA | 29.42x | enterprise value / EBITDA; EBITDA = operating income + D&A when not reported directly |
| EPS (reported) | 9.10 USD | net income / shares outstanding |
| FCF (reported) | 136,056,000,000.00 USD | operating cash flow - capex |
| FCF yield | 2.71% | FCF / market cap |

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

Last close 345.6700 USD on 2026-12-24.

| Indicator | Value | Period / rule |
| --- | --- | --- |
| SMA(20) daily | 343.42 | 20 sessions, simple |
| SMA(50) daily | 345.69 | 50 sessions, simple |
| SMA(200) daily | 312.31 | 200 sessions, simple |
| RSI | 53.0 | 14 sessions, Wilder |
| MACD | -2.0052 | EMA(12) - EMA(26) |
| MACD signal | -2.4306 | EMA(9) of MACD |
| MACD histogram | 0.4255 | MACD - signal |
| ATR | 6.6295 (1.92%) | 14 sessions, Wilder |
| Volume vs 20-session average | 0.27x | last session |
| Volume vs 50-session average | 0.25x | last session |

### Multi-timeframe

| Check | Daily | Weekly |
| --- | --- | --- |
| price above SMA(20) | pass | fail |
| price above SMA(50) | fail | pass |
| price above SMA(200) | pass | pass |
| SMA(50) above SMA(200) | pass | pass |

Daily checks: **3/4** - weekly checks: **3/4**. Agreement: **aligned bullish**.

The vote rule is fixed: each timeframe is bullish when at least 3 of its 4 checks pass, bearish when at most 1 passes, mixed otherwise.

### Support and resistance

Rule: swing high/low = the highest/lowest of 5 bars on each side; points within 0.5 x ATR(14) are one zone; last 250 sessions, 31 swing points found.

| Zone | Price | Distance | ATR units | Touches | Last touch |
| --- | --- | --- | --- | --- | --- |
| Resistance | 346.0200 | 0.10% | 0.05 | 3 | 2026-10-13 |
| Resistance | 353.2150 | 2.18% | 1.14 | 2 | 2026-12-08 |
| Resistance | 360.1650 | 4.19% | 2.19 | 2 | 2026-11-13 |
| Support | 339.6300 | -1.75% | -0.91 | 2 | 2026-11-20 |
| Support | 334.9900 | -3.09% | -1.61 | 1 | 2026-07-17 |
| Support | 324.7800 | -6.04% | -3.15 | 3 | 2026-10-01 |

### Reading

**What looks constructive**

- price is +10.68% from the daily SMA(200) at 312.31 USD
- daily SMA(50) sits above SMA(200)
- weekly SMA(30) sits above SMA(40)
- weekly checks pass 3/4 (price above SMA(30) on weekly, price above SMA(40) on weekly, SMA(30) above SMA(40) on weekly)
- MACD is above its signal line and the histogram is widening

**Neutral**

- RSI(14) at 53.0: no extreme
- last session volume is thin at 0.27x its 20-session average

- nearest support 339.63 USD (-1.75%, 2 touches, last 2026-11-20)
- nearest resistance 346.02 USD (+0.10%, 3 touches, last 2026-10-13)

_A description of what the indicators show, not a buy or sell recommendation. Every number above is arithmetic on the price series with the period stated; no chart pattern is claimed unless the rule in this module found it._

## 5. What is moving the stock

### Price

1m -2.37%, 3m 1.35%, 6m 21.81%, 12m 26.92%. Above the 200-day average: True. Distance from the 52-week high: -3.59%.

_Momentum describes the past. It is not a forecast._

### Company filings

Source: <https://data.sec.gov/submissions/CIK0000320193.json>

| Form | Filed | Report date | Link |
| --- | --- | --- | --- |
| 8-K | 2026-11-09 | 2026-11-05 | [open](https://www.sec.gov/Archives/edgar/data/320193/000114036126042798/ef20085077_8k.htm) |
| 10-K | 2026-11-03 | 2026-09-26 | [open](https://www.sec.gov/Archives/edgar/data/320193/000032019326000026/aapl-20260926.htm) |
| 8-K | 2026-11-02 | 2026-11-02 | [open](https://www.sec.gov/Archives/edgar/data/320193/000032019326000024/aapl-20261102.htm) |

Insider Form 4 filings in the same window: 12.

### News headlines

- Thu, 24 Dec 2026 - [What's Going On With Apple Stock Thursday? - Benzinga](https://news.google.com/rss/articles/CBMipgFBVV95cUxNZWh5S1V6dUFjWTNjejdraC1VLTFpbEJiaUFLU2ttaWJ5VTdibW93TGRHcl9pZy1VR0hBYzBja2hjSHRrTzM0SlV2d2t2LVJVQVdCRnh2UklKeGVyNzl0dGVhRVl2VXN6TWdmbW1HeEZPLXEyam9HVm1fYzJLdDl6RzBmNmM4T2tVS3FhVFRjYUZrRW1TUXhuOE5XWE50emY3WTY2eXJR?oc=5)
- Tue, 22 Dec 2026 - [Apple Inc. (AAPL) is Attracting Investor Attention: Here is What You Should Know - Yahoo Finance](https://news.google.com/rss/articles/CBMioAFBVV95cUxQWkZ6WnNSdWt0aHpNOTNMZ1ZPRVBTYmNaMTg2TkdSMTdkSXVGUk1feEtjUlFQMHVJcWtVREw1MHR6Q0JKa0xZUWdnMzgzQzV3b004eDUxdXBIeWJpdUVZbUNYZkRhLVdxR21Vc0JPWXpnWlkwTzlFOUJmTHFoeXd4TUpPbGFDenlzXy1PaDRNeTZEQ0dlWi1yaXpZclVrdl9T?oc=5)
- Thu, 24 Dec 2026 - [AAPL Stock Heads For 4th Year Of Gains: Yorkville Ives Calls Apple A ‘Toll Collector’ On The ‘AI Highway’, Sees 17% Upside - TradingView](https://news.google.com/rss/articles/CBMihwJBVV95cUxNNzYySnNJTlNxUTM1U09EOUlxdHJrVFVYd1h5U2ZQdjgzc0pUb2pJd3hvZ1h6cy1EcFdEc0pXcXFNUFBOQlMwQXZRb0RGTHpMU0JsMEJYZlJ0N0NsdUYyZVlMVzI2UldCNFV2djNVN3pkRXJoWG1mUll5T204UGZiZUE3cWNMcWZqcU4yQUdMUTE3MExnNGdaQ3A5cFJRdU5HWXctTnViVzVvdEVIQURxM1h4WWNhSnNGUXR1VDVJMDIwcEZDLXRsZm5nNDFfSE5SamItaUZKM3hOX1R5Q0hoVHVGSjdsTm10LURKaFJTenVCdGU2TmIzdV9GNl9nbC1oRmk3RkRjcw?oc=5)
- Thu, 24 Dec 2026 - [AAPL Stock Heads For 4th Year Of Gains: Yorkville Ives Calls Apple A ‘Toll Collector’ On The ‘AI Highway’, Sees 17% Upside - Stocktwits](https://news.google.com/rss/articles/CBMi0AFBVV95cUxOZjdZTjdhQVJlQTlqR3ZqQXRabTF2TFZMeFV0TWE2cm4wVmpCZGNVWjlsU1JCNk1BSjg4V2xEazI1N3ZIRmFLQWxNRWotZDhCRVI3ZW5hZnAyVkV0V01DZlZIZ1M5aHZqVG51d3lkazkydTlmMGJFWVUxZ1RpQW5pUlluaDIyZnZkMkRGWWVQaHdKRjczRTZ4bmxZSDB4UTE3dDMzcWQ5b0dQSnV3cDN1NnJ2Y3pFd2stX0dXLWk5dmk4ZEZLT0I3MUtyd3hDR1BJ?oc=5)
- Thu, 24 Dec 2026 - [Apple vs. Meta Platforms: Which AI Stock Has the Edge Right Now? - The Globe and Mail](https://news.google.com/rss/articles/CBMi4gFBVV95cUxOb3ZxQ0tmMXhXNFpWOUkyMncwSHpOTDI1THc3WDJvRWRicmZqUWlSUXdzckh4bHZpN0tzcjFmZVZSR1JvS3JoTlpzWDcxbVNNXzAzVjFxdUhLRTA1a0xKbEw5NjBJdFFUSzVtR3NkbVA0Q0oxQ2V2OVRtRm43Ui1YemM2SmxWeXhsSDZwVGtsQnI2WnQyQThVTEcwdUNKX1dVYU5EU0ZJUG5qU21EY01UUFdCSzR6WWxhUWFnX2FNeTBqTnZHMExlbUM5QXhucnZqRklMbEh6VDJfQ2FPbEZkaEl3?oc=5)
- Tue, 22 Dec 2026 - [$10,000 in Apple Stock vs. $10,000 in Spotify: Which Could Be Worth More by 2030? - 24/7 Wall St.](https://news.google.com/rss/articles/CBMiugFBVV95cUxOZjRhVXBwVGM0TmZ1TE9zampqVjI5YTRUQkFIdE5DZ19LemlJeTRRWFpPUjF2RjRBdUZlazE1UEE0VXNyMENlZEVOc04xSURsU2F0TUhpMnBHUGVVQnNTTjgzZ0lpVXVjMmo1Y0p2ekFRNU05OXd3TW16MWxtOGtka1dvZThmcVhTNThRelN4SjZ2bjZfbTRsN2xkY2EydDRCdTJDVHA4ejhxd0FiQVNUUE9ncmlpdkVucFE?oc=5)
- Sat, 05 Dec 2026 - [Prediction: Apple Stock Will Be Worth This Much by the End of 2027 - Nasdaq](https://news.google.com/rss/articles/CBMiigFBVV95cUxQNmtFcDl6UUpKM2liaDFKdnpJUElkUkV5cnFSUjBDc25QVDFOckR4NEgxRVJFLXM0LWxIVTg3c1FyZldfNEVrWFpXSlpCcmg1bktmQUhzelc1X3YwWHJnZXcyblJ3MHg2U0NvalIyTlVrY21McjZpd3prcGJ3aG8xNGUwRVJyOC1pTkE?oc=5)
- Thu, 24 Dec 2026 - [Apple Stock Forecast: Top Analyst Calls AAPL the ‘Toll Collector on the AI Highway,’ Sees 17% Upside Ahead - TipRanks](https://news.google.com/rss/articles/CBMikwFBVV95cUxOTGVQdFJXWHJfdEhmLWE3NXU1Rm9ydkt5ajJlNmJJZEdnUXB2T3B4WC1qNjJRbTVWb1dXMm1LdU5DRGN4Zlh4MXVpeXhfVGdwUXRoejdlNWZZXzVMUnBaa2wzS3RuaHFLNlpaNVN2WF8zOGxsT0J4ZDBBYmpsT01Zc2FjRGZWTjJFWjhoSm5XMXJXeU0?oc=5)

_Headlines and dates only. No sentiment score is invented here._

### What the headlines are about

| Event type | Headlines | Words that triggered it |
| --- | --- | --- |
| guidance | 1 | forecast |

Outlets: Yahoo Finance, Benzinga, TradingView, Stocktwits, The Globe and Mail, 24/7 Wall St., Nasdaq, TipRanks.

_Tags come from a keyword list and show the words that triggered them. There is no sentiment score here: a number like that would look like understanding and would not be one. Headlines are also not causes - the older report in this repo makes the same point._

### Dated events

- Earnings date: 2027-01-28 (estimate)
- Ex-dividend date: 2026-11-12
- EPS estimate range: 2.84 - 3.18 (average 2.91638)

_Yahoo's earnings date is flagged as an estimate. The estimate ranges are Yahoo's numbers, not a licensed consensus feed; treat them as a hint and check the company's own investor page._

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

Condition today: close above the 200-session average.

| Horizon | Up-move probability | Cases | 95% interval | Unconditional | Verdict |
| --- | --- | --- | --- | --- | --- |
| 5 sessions | 54.7% | 296 | 49.0% - 60.3% | 54.9% | no edge measured |
| 20 sessions | 62.3% | 281 | 56.5% - 67.7% | 62.4% | no edge measured |
| 60 sessions | 73.0% | 241 | 67.1% - 78.2% | 73.1% | no edge measured |

A base rate is not a model: it is the frequency of an up move on past days that looked like today. The interval is the honest part - when it overlaps the unconditional rate, there is no edge to trade.

_This is a probability from historical frequencies, not a recommendation and not a price target. Execution is manual, on a demo account._

## 7. Entry and exit

Rule: buy when the close is above the 200-day average and above the 20-session high, stop 3.0x ATR(14), exit on a close below the average. Filled at the next session's open.

| Metric | Value |
| --- | --- |
| Trades | 6 |
| Win rate | 50.00% |
| Average win / loss | 6.64% / -4.18% |
| Total return | 6.26% |
| CAGR | 3.10% |
| Max drawdown | -6.95% |
| Buy and hold, same window | 33.45% |
| Time in the market | 35.13% |

- One symbol, one parameter set, no walk-forward. This measures what the rule did on this history, not what it will do next.
- Long only, no leverage, no shorting, no position sizing beyond one unit.
- Costs: 10.0 bps per side. Slippage beyond a gap-through stop is not modelled.
- Survivorship: the symbol exists today, so delisted failures of the same rule are not in the sample.
- No execution: this module never talks to a broker and never places an order.

## 7b. Capital plan for this setup (arithmetic, not advice)

Assumed account: 50,000. Entry 345.6700, stop 326.3543 (5.59% away), from a 3.0x ATR(14) stop.

| Item | Value |
| --- | --- |
| Risk per trade | 1.00% = 500.00 |
| Shares by risk budget | 25 |
| Shares by position cap | 28 |
| **Position** | **25 shares = 8,641.75** |
| Actual risk if the stop is hit | 482.89 (0.97%) |
| Target at 2R | 384.3014 |
| Target at 3R | 403.6171 |


Sizing comes from the stop distance, never from conviction. The percentages are project defaults in `config.json`; change them to your own and the numbers follow.

## 7c. Strategies: rules, out-of-sample record, and what fired

_1 of 4 strategies have their entry rule true on 2026-12-24._

| Strategy | Rule (entry) | In-sample | Out-of-sample | Verdict |
| --- | --- | --- | --- | --- |
| trend_ma_macd | close > SMA(200) AND SMA(50) > SMA(200) AND MACD crosses above its signal line on this bar | 41 trades, 54.66% | 14 trades, 8.26%, win 42.86% | profitable out of sample |
| breakout_20d_volume | close > highest high of the previous 20 sessions AND volume > 1.5 x 20-session average volume | 14 trades, 7.33% | 6 trades, 2.75%, win 66.67% | profitable out of sample |
| pullback_uptrend | close > SMA(200) AND close < SMA(20) AND RSI(14) < 45 | 37 trades, -10.36% | 15 trades, 6.41%, win 40.00% | profitable out of sample |
| reversion_rsi30 | RSI(14) < 30 AND close > SMA(200) x 0.9 (not in a collapse) | 8 trades, -14.37% | 5 trades, 4.27%, win 60.00% | profitable out of sample |

Stops and exits for each rule:

- **trend_ma_macd**: stop entry - 3 x ATR(14); exit close < SMA(50) OR MACD crosses below its signal line
- **breakout_20d_volume**: stop entry - 2 x ATR(14); exit close < lowest low of the previous 10 sessions
- **pullback_uptrend**: stop entry - 2 x ATR(14); exit RSI(14) > 60 OR close < SMA(200)
- **reversion_rsi30**: stop entry - 1.5 x ATR(14); exit RSI(14) > 55 OR close > SMA(20)

### What fired on the last bar

**Trend: price above SMA(200), SMA(50) above SMA(200), MACD crossing up**

- rule that fired: close > SMA(200) AND SMA(50) > SMA(200) AND MACD crosses above its signal line on this bar
- entry 345.6700 USD, stop 325.7814, 2R 385.4473, 3R 405.3359
- out-of-sample record: 14 trades, 8.26%, win rate 42.86% - profitable out of sample

A recommendation here is a rule that fired plus its measured record. It is analysis, not an order, and no return is promised. A strategy that lost out of sample is shown as losing.

- Long only, next-bar fills, costs charged per side; the same caveats as hs/backtest.py.
- Parameters were chosen on the in-sample window; the out-of-sample result is the one that counts.
- 14 out-of-sample trades is a small sample: one good month can flip the sign.
- No execution. A recommendation is a description of a rule that fired, not an order.

## 8. Where every number came from

- Provider: **edgar**, company Apple Inc., fiscal period 2026-09-26
- Currency: USD
- Market capitalisation: 5,023,339,547,074 USD - shares outstanding x last close (345.6700134277344 USD on 2026-12-24)

| Field | Value | Source |
| --- | --- | --- |
| total_assets | 404,548,000,000 | SEC XBRL us-gaap:Assets = 404,548,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| cash | 36,305,000,000 | SEC XBRL us-gaap:CashAndCashEquivalentsAtCarryingValue = 36,305,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| short_term_investments | 20,417,000,000 | SEC XBRL us-gaap:MarketableSecuritiesCurrent = 20,417,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| receivables | 43,817,000,000 | SEC XBRL us-gaap:AccountsReceivableNetCurrent = 43,817,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| revenue | 478,834,000,000 | SEC XBRL us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax = 478,834,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| net_income | 132,175,000,000 | SEC XBRL us-gaap:NetIncomeLoss = 132,175,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| operating_income | 158,063,000,000 | SEC XBRL us-gaap:OperatingIncomeLoss = 158,063,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| depreciation_amortization | 13,423,000,000 | SEC XBRL us-gaap:DepreciationDepletionAndAmortization = 13,423,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| operating_cash_flow | 145,097,000,000 | SEC XBRL us-gaap:NetCashProvidedByUsedInOperatingActivities = 145,097,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| capex | 9,041,000,000 | SEC XBRL us-gaap:PaymentsToAcquirePropertyPlantAndEquipment = 9,041,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| shares_outstanding | 14,532,182,000 | SEC XBRL dei:EntityCommonStockSharesOutstanding = 14,532,182,000 shares, 10-K period ending 2026-10-23, filed 2026-11-03 |
| current_liabilities | 169,915,000,000 | SEC XBRL us-gaap:LiabilitiesCurrent = 169,915,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| inventory | 14,541,000,000 | SEC XBRL us-gaap:InventoryNet = 14,541,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| total_debt | 78,114,000,000 | SEC XBRL us-gaap:LongTermDebt = 78,114,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 |
| cash_and_interest_securities | 56,722,000,000 | SEC XBRL us-gaap:CashAndCashEquivalentsAtCarryingValue = 36,305,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 + SEC XBRL us-gaap:MarketableSecuritiesCurrent = 20,417,000,000 USD, 10-K period ending 2026-09-26, filed 2026-11-03 - cash + short-term investments |
| interest_income | unknown | no XBRL tag found among InvestmentIncomeInterest, InterestIncomeOperating, InterestIncomeExpenseNonoperating |

Price source: https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=2y&interval=1d&includePrePost=false&events=div%2Csplit

---

Written by halal-signals. The screens follow published standards; the trading rules do not promise profit.
