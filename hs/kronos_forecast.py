# -*- coding: utf-8 -*-
"""Kronos candle forecaster: an EXPERIMENTAL research module, nothing else.

What it is: Kronos (github.com/shiyu-coder/Kronos, MIT, AAAI 2026) is a
foundation model for OHLCV candles. Given a window of history it samples the
next candles. This module runs Kronos-mini on the markets the project already
covers and scores it against the dumbest possible baseline: persistence, which
says every future close equals today's close.

Why persistence is the bar: on daily equity data it is hard to beat, and a
forecaster that loses to it has no information worth the compute. Two outside
checks say Kronos-mini may lose to it on single names, and both are cited in
docs/KRONOS.md rather than hidden here.

What this module will not do:
  * it does not feed the screening, purification or zakat layers, and it is not
    part of the entry/exit path. It is a measurement, kept behind a CLI command.
  * it does not report a number it did not measure. If torch or the model is
    missing, it says so and stops.
  * it does not tune on the evaluation window: the lookback is fixed, the dates
    are the last N trading days, and nothing is chosen by looking at the score.

Metrics per horizon h, on the same evaluation dates:
  * MAPE for Kronos and for persistence (lower is better)
  * directional accuracy: how often the sign of the predicted change matches
    the sign of the realised change
  * after-cost: signals whose predicted move clears the cost, how many of those
    were right, and their mean realised return. Persistence issues no signals,
    so this column is the only place a forecaster can earn its keep.
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

DEFAULT_MODEL = "NeoQuasar/Kronos-mini"
DEFAULT_TOKENIZER = "NeoQuasar/Kronos-Tokenizer-2k"
HORIZONS = (1, 5, 20)


def available() -> tuple[bool, str]:
    """Is the research stack installed? Returns (ok, message)."""
    try:
        import torch  # noqa: F401
    except Exception:
        return False, ("torch is not installed. This module needs the research stack: "
                       "pip install torch einops huggingface_hub safetensors")
    try:
        import pandas  # noqa: F401
        import huggingface_hub  # noqa: F401
    except Exception as exc:
        return False, f"missing dependency: {exc}. pip install einops huggingface_hub safetensors"
    return True, "ok"


def _pct_error(predicted: float, actual: float) -> float:
    if actual == 0:
        return 0.0 if predicted == 0 else float("inf")
    return abs(predicted - actual) / abs(actual)


def score(actual: Sequence[Sequence[float]], forecast: Sequence[Sequence[float]],
          last_close: Sequence[float], horizons: Sequence[int] = HORIZONS,
          cost: float = 0.002) -> dict:
    """Compare a forecaster against persistence on the same dates.

    `actual[d][h-1]` is the close h sessions after evaluation date d, and
    `forecast[d][h-1]` is what the model said it would be. `last_close[d]` is the
    close on date d, which is exactly what persistence predicts for every h.
    """
    n = len(actual)
    if n == 0:
        return {"status": "no dates", "horizons": {}}
    rows: dict[int, dict] = {}
    for h in horizons:
        k_err, p_err, hits, signals, trade_returns = [], [], 0, 0, []
        for d in range(n):
            if len(actual[d]) < h or len(forecast[d]) < h:
                continue
            realised = actual[d][h - 1]
            predicted = forecast[d][h - 1]
            base = last_close[d]
            k_err.append(_pct_error(predicted, realised))
            p_err.append(_pct_error(base, realised))
            change = realised - base
            if (predicted - base) * change > 0:
                hits += 1
            if base and abs(predicted / base - 1.0) > cost:
                signals += 1
                if (predicted - base) * change > 0 and abs(change / base) > cost:
                    trade_returns.append(change / base)
        counted = len(k_err)
        rows[h] = {
            "dates": counted,
            "kronos_mape": (sum(k_err) / counted) if counted else None,
            "persistence_mape": (sum(p_err) / counted) if counted else None,
            "direction_accuracy": (hits / counted) if counted else None,
            "signals_over_cost": signals,
            "signal_hit_rate": (len(trade_returns) / signals) if signals else None,
            "mean_signal_return": (sum(trade_returns) / len(trade_returns)) if trade_returns else None,
        }

    beaten = [h for h, row in rows.items()
              if row["kronos_mape"] is not None and row["persistence_mape"] is not None
              and row["kronos_mape"] < row["persistence_mape"]]
    if not beaten:
        verdict = "loses to persistence at every horizon"
    elif len(beaten) == len(rows):
        verdict = "beats persistence at every horizon"
    else:
        verdict = "beats persistence at " + ", ".join(f"h={h}" for h in beaten)

    return {
        "status": "ok",
        "horizons": rows,
        "beaten_horizons": beaten,
        "verdict": verdict,
        "cost": cost,
        "rule": ("Persistence predicts the last close for every horizon. A forecaster earns its place only by "
                 "a lower MAPE than that, and a signal column that clears the cost."),
    }


def _frame(bars):
    import pandas as pd

    return pd.DataFrame({
        "open": [b.open for b in bars],
        "high": [b.high for b in bars],
        "low": [b.low for b in bars],
        "close": [b.close for b in bars],
        "volume": [b.volume for b in bars],
        "amount": [b.close * b.volume for b in bars],
    }, index=pd.to_datetime([b.date for b in bars]))


def load_predictor(model_name: str = DEFAULT_MODEL, tokenizer_name: str = DEFAULT_TOKENIZER,
                   device: str = "cpu", repo_path: str | None = None):
    """Load Kronos-mini from the Hugging Face hub (downloads once, then cached).

    `repo_path` points at a local clone of github.com/shiyu-coder/Kronos when its
    `model` package is not installed; the hub only serves the weights.
    """
    import sys

    if repo_path and repo_path not in sys.path:
        sys.path.insert(0, repo_path)
    try:
        from model import Kronos, KronosPredictor, KronosTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "the Kronos code is not on the path. Clone it once and pass its folder:\n"
            "  git clone https://github.com/shiyu-coder/Kronos /tmp/kronos\n"
            "  python -m hs kronos AAPL --dates 40 --repo /tmp/kronos"
        ) from exc

    tokenizer = KronosTokenizer.from_pretrained(tokenizer_name)
    model = Kronos.from_pretrained(model_name)
    return KronosPredictor(model, tokenizer, device=device, max_context=2048)


def evaluate(symbol: str, dates: int = 60, horizon: int = 20, lookback: int = 400,
             range_: str = "3y", cost: float = 0.002, predictor=None,
             fetch: Callable | None = None, progress: Callable[[int, int], None] | None = None) -> dict:
    """Roll the model over the last `dates` trading days and score it."""
    import pandas as pd

    if predictor is None:
        ok, why = available()
        if not ok:
            return {"status": "unavailable", "detail": why}
        predictor = load_predictor()
    if fetch is None:
        from . import prices as prices_mod
        fetch = lambda s, r: prices_mod.fetch(s, range_=r)  # noqa: E731

    bars = fetch(symbol, range_).bars
    if len(bars) < lookback + dates + horizon:
        return {"status": "not enough history",
                "detail": f"{len(bars)} bars; need {lookback + dates + horizon}"}

    frame = _frame(bars)
    actual, forecast, last = [], [], []
    for step in range(dates):
        end = len(frame) - horizon - step
        window = frame.iloc[end - lookback:end]
        x_ts = pd.Series(window.index)
        y_ts = pd.Series(pd.bdate_range(window.index[-1] + pd.Timedelta(days=1), periods=horizon))
        out = predictor.predict(window, x_ts, y_ts, pred_len=horizon, T=1.0, top_p=0.9,
                                sample_count=1, verbose=False)
        predicted = [float(v) for v in out["close"].tolist()]
        realised = [float(v) for v in frame["close"].iloc[end:end + horizon].tolist()]
        forecast.append(predicted)
        actual.append(realised)
        last.append(float(window["close"].iloc[-1]))
        if progress:
            progress(step + 1, dates)

    result = score(actual, forecast, last, horizons=(1, min(5, horizon), horizon), cost=cost)
    result.update({
        "symbol": symbol.upper(),
        "dates": len(actual),
        "lookback": lookback,
        "horizon": horizon,
        "note": ("Kronos samples its paths, so two runs differ slightly. One sample per date, no seed fixed, "
                 "exactly as the reproducibility report did it."),
    })
    return result
