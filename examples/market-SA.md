# SA - Saudi Arabia (Tadawul / Saudi Exchange) (SAR)

Session: 10:00-15:00 Riyadh time, Sunday to Thursday
Tuning: trend SMA 100, breakout 15, ATR mult 2.5

**Verdict: no measured edge in this market**

| Strategy | Symbols | OOS trades | Median OOS | Mean OOS | Share positive |
| --- | --- | --- | --- | --- | --- |
| trend_ma_macd | 6 | 34 | -6.2% | -5.7% | 17% |
| breakout_20d_volume | 6 | 36 | -6.9% | -7.4% | 33% |
| pullback_uptrend | 6 | 41 | -13.5% | -10.5% | 17% |
| reversion_rsi30 | 6 | 22 | -2.1% | -0.8% | 50% |

Per-symbol detail:

| Symbol | Strategy | OOS trades | OOS return | Win rate | Verdict |
| --- | --- | --- | --- | --- | --- |
| 2222.SR | trend_ma_macd | 6 | -11.3% | 17% | losing out of sample |
| 2222.SR | breakout_20d_volume | 5 | +2.0% | 40% | profitable out of sample |
| 2222.SR | pullback_uptrend | 7 | -2.3% | 29% | losing out of sample |
| 2222.SR | reversion_rsi30 | 3 | +2.9% | 67% | profitable out of sample |
| 2010.SR | trend_ma_macd | 3 | -8.6% | 0% | losing out of sample |
| 2010.SR | breakout_20d_volume | 6 | -8.3% | 33% | losing out of sample |
| 2010.SR | pullback_uptrend | 2 | +2.4% | 50% | profitable out of sample |
| 2010.SR | reversion_rsi30 | 5 | -14.4% | 0% | losing out of sample |
| 1120.SR | trend_ma_macd | 9 | +0.4% | 44% | profitable out of sample |
| 1120.SR | breakout_20d_volume | 5 | +6.2% | 80% | profitable out of sample |
| 1120.SR | pullback_uptrend | 8 | -15.1% | 25% | losing out of sample |
| 1120.SR | reversion_rsi30 | 4 | +14.5% | 100% | profitable out of sample |
| 1180.SR | trend_ma_macd | 9 | -3.7% | 44% | losing out of sample |
| 1180.SR | breakout_20d_volume | 6 | -5.4% | 33% | losing out of sample |
| 1180.SR | pullback_uptrend | 9 | -13.7% | 22% | losing out of sample |
| 1180.SR | reversion_rsi30 | 3 | +8.5% | 67% | profitable out of sample |
| 7010.SR | trend_ma_macd | 6 | -10.8% | 0% | losing out of sample |
| 7010.SR | breakout_20d_volume | 7 | -16.2% | 14% | losing out of sample |
| 7010.SR | pullback_uptrend | 11 | -20.9% | 9% | losing out of sample |
| 7010.SR | reversion_rsi30 | 6 | -9.0% | 33% | losing out of sample |
| 2350.SR | trend_ma_macd | 1 | -0.1% | 0% | losing out of sample |
| 2350.SR | breakout_20d_volume | 7 | -22.9% | 14% | losing out of sample |
| 2350.SR | pullback_uptrend | 4 | -13.4% | 0% | losing out of sample |
| 2350.SR | reversion_rsi30 | 1 | -7.2% | 0% | losing out of sample |

- Out-of-sample = the last 30% of each symbol's history; parameters were fixed per market, not fitted per symbol.
- Small samples: a few trades per symbol. Treat the share of positive symbols as a hint, not a result.
- No shorting, no leverage, costs charged per side; a suspended or illiquid name is simply skipped.
- This is a backtest summary, not a recommendation and not a promise of profit.
