# EG - Egypt (EGX) (EGP)

Session: 10:00-14:30 Cairo time, Sunday to Thursday
Tuning: trend SMA 100, breakout 20, ATR mult 2.5

**Verdict: measured edge in at least one strategy**

| Strategy | Symbols | OOS trades | Median OOS | Mean OOS | Share positive |
| --- | --- | --- | --- | --- | --- |
| trend_ma_macd | 6 | 65 | +2.4% | +25.9% | 67% |
| breakout_20d_volume | 6 | 54 | +10.0% | +25.8% | 50% |
| pullback_uptrend | 6 | 58 | -5.2% | +3.5% | 33% |
| reversion_rsi30 | 6 | 19 | -0.3% | +2.7% | 50% |

Per-symbol detail:

| Symbol | Strategy | OOS trades | OOS return | Win rate | Verdict |
| --- | --- | --- | --- | --- | --- |
| COMI.CA | trend_ma_macd | 15 | -4.1% | 13% | losing out of sample |
| COMI.CA | breakout_20d_volume | 10 | -1.9% | 30% | losing out of sample |
| COMI.CA | pullback_uptrend | 9 | +28.0% | 56% | profitable out of sample |
| COMI.CA | reversion_rsi30 | 3 | +0.2% | 67% | profitable out of sample |
| ETEL.CA | trend_ma_macd | 14 | +139.8% | 57% | profitable out of sample |
| ETEL.CA | breakout_20d_volume | 9 | +119.5% | 78% | profitable out of sample |
| ETEL.CA | pullback_uptrend | 11 | +42.6% | 55% | profitable out of sample |
| ETEL.CA | reversion_rsi30 | 2 | +16.0% | 100% | profitable out of sample |
| HRHO.CA | trend_ma_macd | 8 | -4.4% | 38% | losing out of sample |
| HRHO.CA | breakout_20d_volume | 10 | -9.8% | 40% | losing out of sample |
| HRHO.CA | pullback_uptrend | 14 | -27.6% | 14% | losing out of sample |
| HRHO.CA | reversion_rsi30 | 4 | -0.7% | 50% | losing out of sample |
| SWDY.CA | trend_ma_macd | 12 | +19.1% | 17% | profitable but with a low win rate |
| SWDY.CA | breakout_20d_volume | 8 | -2.6% | 25% | losing out of sample |
| SWDY.CA | pullback_uptrend | 11 | -3.3% | 36% | losing out of sample |
| SWDY.CA | reversion_rsi30 | 4 | +10.8% | 75% | profitable out of sample |
| ABUK.CA | trend_ma_macd | 7 | +2.4% | 29% | profitable but with a low win rate |
| ABUK.CA | breakout_20d_volume | 9 | +27.6% | 44% | profitable out of sample |
| ABUK.CA | pullback_uptrend | 7 | -11.9% | 29% | losing out of sample |
| ABUK.CA | reversion_rsi30 | 3 | -3.8% | 33% | losing out of sample |
| TMGH.CA | trend_ma_macd | 9 | +2.5% | 22% | profitable but with a low win rate |
| TMGH.CA | breakout_20d_volume | 8 | +21.9% | 38% | profitable but with a low win rate |
| TMGH.CA | pullback_uptrend | 6 | -7.1% | 33% | losing out of sample |
| TMGH.CA | reversion_rsi30 | 3 | -6.6% | 33% | losing out of sample |

- Out-of-sample = the last 30% of each symbol's history; parameters were fixed per market, not fitted per symbol.
- Small samples: a few trades per symbol. Treat the share of positive symbols as a hint, not a result.
- No shorting, no leverage, costs charged per side; a suspended or illiquid name is simply skipped.
- This is a backtest summary, not a recommendation and not a promise of profit.
