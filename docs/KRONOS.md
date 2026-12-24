# Kronos: an experimental forecaster, measured and kept behind a flag

Kronos is an open-source foundation model for candlestick (K-line) data. Abdo asked
for it after seeing a video, so it is in the repo as a **research module** with its
result published either way. It is not a signal this project claims works, it is
not in the default path, and it does not touch the Sharia screen, purification,
zakat or any entry/exit rule.

## What it is (checked, with sources)

- Code: https://github.com/shiyu-coder/Kronos (MIT licence), accepted at AAAI 2026;
  paper https://arxiv.org/abs/2508.02739. Trained on candles from 45+ exchanges.
- Weights on Hugging Face: `NeoQuasar/Kronos-mini` (4.1M params, 2048-token context),
  `Kronos-small` (24.7M), `Kronos-base` (102.3M); `Kronos-large` (499M) is not
  released. Fine-tuning scripts shipped 2025-08-17.
- Input: a window of OHLCV candles. Output: sampled future candles, so the same
  input can give different paths run to run.

## What independent testing found before we ran it

- Out-of-sample audit, evaluated only after the June 2024 pretraining cutoff
  (https://github.com/apmoore499/kronos-oos-edge-audit): on CSI300/CSI800 a real
  positive cross-sectional signal (CSI300 h=1 rank IC +0.0355, Newey-West t +4.19,
  surviving FDR 10/10), below the paper's Table 10 magnitude. On US equities the
  transfer is weak: all-800 h=1 IC +0.0158 (t +2.27), and **no horizon survives
  multiple-testing correction (0/10)**. The US top-300 basket beats SPY gross but
  not a dollar-volume benchmark, and underperforms all three benchmarks after
  transaction costs.
- Reproducibility report on the model's own issue tracker
  (https://github.com/shiyu-coder/Kronos/issues/354, 2026-07-25): Kronos-mini on
  AAPL daily, 1,800 rolling forecasts over 100 origins and three horizons, had a
  **higher MAPE than a persistence baseline in every configuration**, with
  directional accuracy 48.5-54.3%.

Persistence means: every future close equals today's close. It is the bar a
forecaster has to clear to be worth anything.

## How to run it here

```bash
pip install torch einops huggingface_hub safetensors   # ~200 MB CPU wheel for torch
git clone https://github.com/shiyu-coder/Kronos /tmp/kronos
python -m hs kronos AAPL --dates 40 --repo /tmp/kronos
```

The command rolls over the last N trading days, forecasts the next `--horizon`
sessions from a 400-bar window each time, and scores the result against
persistence on the same dates: MAPE, directional accuracy, and a signal column
that counts only forecasts whose predicted move clears the 20 bps cost. If torch
or the weights are missing it says so and exits; it never prints a number it did
not measure.

## What we measured (25 Dec 2026, CPU, one sample per date, no seed fixed)

AAPL, 100 evaluation dates, 400-bar lookback, 20 bps cost:

| horizon | dates | Kronos MAPE | persistence MAPE | direction accuracy | signals over cost | hit rate | mean signal return |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 100 | 1.79% | 1.15% | 45.0% | 88 | 38.6% | +0.05% |
| 5 | 100 | 4.29% | 2.39% | 41.0% | 99 | 39.4% | -1.37% |
| 20 | 100 | 9.99% | 4.02% | 32.0% | 100 | 30.0% | -4.61% |

The same run on the other markets the project covers:

| symbol | dates | h=1 MAPE (K / P) | h=5 MAPE (K / P) | h=20 MAPE (K / P) | verdict |
| --- | --- | --- | --- | --- | --- |
| AAPL | 40 | 1.57% / 1.05% | 3.57% / 1.70% | 9.10% / 3.01% | loses at every horizon |
| 2222.SR | 30 | 0.82% / 0.74% | 2.00% / 1.42% | 3.49% / 2.29% | loses at every horizon |
| COMI.CA | 30 | 2.88% / 1.31% | 2.70% / 2.76% | 7.83% / 2.61% | beats persistence at h=5 only |

**Verdict: it loses to persistence.** On AAPL (100 dates) and Saudi Aramco (30
dates) the forecast is worse than assuming no change at every horizon tested, and
on AAPL the direction is wrong more often than a coin flip at every horizon (45%,
41%, 32%). COMI.CA is the one exception: it beats persistence at h=5 (2.70% vs
2.76%, direction 80%), but that is 30 overlapping windows, it still loses at h=1
and h=20, and one win in nine cells is what noise looks like. It is not evidence
of an edge, and nothing here is a recommendation.

## Limits of this measurement

- **One sample per date, no seed.** Kronos samples its paths; the reproducibility
  report averaged three samples per origin. Rerunning shifts the numbers slightly.
- **Small samples with overlapping windows.** 30-100 origins at a 20-session
  horizon overlap heavily, so the effective sample is much smaller than the count.
- **Zero-shot, no fine-tuning.** The released checkpoint was not adapted to these
  markets; the fine-tuning scripts exist and were not run here.
- **Direction is not a strategy.** The after-cost column counts signals and their
  hit rate; it does not model slippage, position sizing or exits.
- **Scope.** This project is equities (US, SA, EG). Kronos was not tested on gold
  or FX here, and prop-firm futures content is out of scope for this repo.

## Where it sits in the project

`hs/kronos_forecast.py` plus `python -m hs kronos`. It imports nothing from the
screening, purification, zakat or strategy modules, and none of them import it.
The offline test suite tests the scoring arithmetic (a forecast equal to the last
close must score exactly the persistence MAPE) and does not need torch.
