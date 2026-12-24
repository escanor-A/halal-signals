# US - United States (NYSE / Nasdaq) (USD)

Session: 09:30-16:00 New York time, core session (pre/post market excluded)
Tuning: trend SMA 200, breakout 20, ATR mult 3.0

**Verdict: measured edge in at least one strategy**

| Strategy | Symbols | OOS trades | Median OOS | Mean OOS | Share positive |
| --- | --- | --- | --- | --- | --- |
| trend_ma_macd | 8 | 105 | -6.1% | -7.3% | 38% |
| breakout_20d_volume | 8 | 37 | +0.4% | +2.0% | 50% |
| pullback_uptrend | 8 | 74 | +1.1% | -0.1% | 62% |
| reversion_rsi30 | 8 | 23 | +4.4% | +7.1% | 71% |

Per-symbol detail:

| Symbol | Strategy | OOS trades | OOS return | Win rate | Verdict |
| --- | --- | --- | --- | --- | --- |
| AAPL | trend_ma_macd | 14 | +8.3% | 43% | profitable out of sample |
| AAPL | breakout_20d_volume | 6 | -1.3% | 67% | losing out of sample |
| AAPL | pullback_uptrend | 11 | +3.2% | 55% | profitable out of sample |
| AAPL | reversion_rsi30 | 4 | +4.4% | 75% | profitable out of sample |
| MSFT | trend_ma_macd | 10 | -14.6% | 20% | losing out of sample |
| MSFT | breakout_20d_volume | 5 | +14.7% | 40% | profitable out of sample |
| MSFT | pullback_uptrend | 6 | -11.8% | 33% | losing out of sample |
| MSFT | reversion_rsi30 | 3 | +12.0% | 100% | profitable out of sample |
| NVDA | trend_ma_macd | 16 | -38.3% | 19% | losing out of sample |
| NVDA | breakout_20d_volume | 3 | +7.6% | 33% | profitable but with a low win rate |
| NVDA | pullback_uptrend | 13 | +0.8% | 54% | profitable out of sample |
| NVDA | reversion_rsi30 | 0 | +0.0% | n/a | no out-of-sample trades |
| JPM | trend_ma_macd | 17 | -11.9% | 35% | losing out of sample |
| JPM | breakout_20d_volume | 3 | +2.1% | 33% | profitable but with a low win rate |
| JPM | pullback_uptrend | 14 | -8.0% | 36% | losing out of sample |
| JPM | reversion_rsi30 | 2 | +24.9% | 100% | profitable out of sample |
| XOM | trend_ma_macd | 16 | +9.7% | 38% | profitable but with a low win rate |
| XOM | breakout_20d_volume | 5 | -2.7% | 20% | losing out of sample |
| XOM | pullback_uptrend | 9 | +9.6% | 67% | profitable out of sample |
| XOM | reversion_rsi30 | 4 | +3.9% | 75% | profitable out of sample |
| KO | trend_ma_macd | 17 | -19.7% | 29% | losing out of sample |
| KO | breakout_20d_volume | 5 | -6.9% | 20% | losing out of sample |
| KO | pullback_uptrend | 7 | +9.2% | 57% | profitable out of sample |
| KO | reversion_rsi30 | 2 | -5.3% | 0% | losing out of sample |
| JNJ | trend_ma_macd | 13 | +8.5% | 38% | profitable but with a low win rate |
| JNJ | breakout_20d_volume | 5 | +5.3% | 60% | profitable out of sample |
| JNJ | pullback_uptrend | 8 | +1.3% | 50% | profitable out of sample |
| JNJ | reversion_rsi30 | 4 | -0.1% | 50% | losing out of sample |
| PG | trend_ma_macd | 2 | -0.2% | 50% | losing out of sample |
| PG | breakout_20d_volume | 5 | -2.4% | 40% | losing out of sample |
| PG | pullback_uptrend | 6 | -5.1% | 17% | losing out of sample |
| PG | reversion_rsi30 | 4 | +10.1% | 100% | profitable out of sample |

- Out-of-sample = the last 30% of each symbol's history; parameters were fixed per market, not fitted per symbol.
- Small samples: a few trades per symbol. Treat the share of positive symbols as a hint, not a result.
- No shorting, no leverage, costs charged per side; a suspended or illiquid name is simply skipped.
- This is a backtest summary, not a recommendation and not a promise of profit.
