# -*- coding: utf-8 -*-
"""Entry/exit rules tested on history. Analysis only - no execution.

Rules implemented (long only, because a demo account with no margin is the
assumption behind the whole project):

  entry : close > SMA(slow)  AND  close > highest close of the previous
          `breakout` sessions   -> buy at the next session's open
  stop  : entry price - atr_mult * ATR(atr_period), trailed up to the highest
          close since entry
  exit  : close < SMA(slow)  OR  the stop is hit intrabar -> sell at the
          stop price (or the next open when the bar gaps through it)

Why next-bar execution: a signal computed from today's close cannot be
executed at today's close. Doing that is the most common way a backtest
manufactures returns that never existed.

Costs: `commission_bps` on each side (default 10 bps = 0.10%, a retail
assumption, configurable) plus the gap between the stop and the fill when the
market opens below the stop.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .prices import PriceSeries

DEFAULT_PARAMS = {
    "slow_sma": 200,
    "breakout": 20,
    "atr_period": 14,
    "atr_mult": 3.0,
    "commission_bps": 10.0,
}


@dataclass
class Trade:
    entry_date: str
    entry_price: float
    exit_date: str
    exit_price: float
    reason: str
    return_pct: float
    bars_held: int


@dataclass
class BacktestResult:
    symbol: str
    params: dict
    trades: list[Trade] = field(default_factory=list)
    equity: list[tuple[str, float]] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    caveats: list[str] = field(default_factory=list)


def _sma(values: list[float], n: int, i: int):
    if i + 1 < n:
        return None
    return sum(values[i - n + 1 : i + 1]) / n


def _atr(bars, n: int, i: int):
    if i < n:
        return None
    total = 0.0
    for j in range(i - n + 1, i + 1):
        prev_close = bars[j - 1].close
        total += max(bars[j].high - bars[j].low, abs(bars[j].high - prev_close), abs(bars[j].low - prev_close))
    return total / n


def run(series: PriceSeries, params: dict | None = None) -> BacktestResult:
    cfg = dict(DEFAULT_PARAMS)
    if params:
        cfg.update({k: v for k, v in params.items() if k in DEFAULT_PARAMS})

    bars = series.bars
    closes = [b.close for b in bars]
    fee = cfg["commission_bps"] / 10_000.0
    result = BacktestResult(symbol=series.symbol, params=cfg)

    in_position = False
    entry_price = 0.0
    entry_index = 0
    stop = 0.0
    highest = 0.0
    equity = 1.0
    curve = []

    for i in range(len(bars)):
        bar = bars[i]
        slow = _sma(closes, cfg["slow_sma"], i)
        atr = _atr(bars, cfg["atr_period"], i)

        if in_position:
            # intrabar stop first: conservative ordering
            if bar.low <= stop:
                fill = min(stop, bar.open)  # a gap down fills at the open
                gross = fill / entry_price - 1.0
                equity *= 1 + gross - 2 * fee
                result.trades.append(
                    Trade(bars[entry_index].date, entry_price, bar.date, fill, "stop", gross - 2 * fee, i - entry_index)
                )
                in_position = False
            elif slow is not None and bar.close < slow:
                gross = bar.close / entry_price - 1.0
                equity *= 1 + gross - 2 * fee
                result.trades.append(
                    Trade(bars[entry_index].date, entry_price, bar.date, bar.close, "sma exit", gross - 2 * fee, i - entry_index)
                )
                in_position = False
            else:
                highest = max(highest, bar.close)
                if atr is not None:
                    stop = max(stop, highest - cfg["atr_mult"] * atr)

        if not in_position and slow is not None and atr is not None and i + 1 < len(bars):
            window = closes[max(0, i - cfg["breakout"] + 1) : i]
            breakout_level = max(window) if window else None
            if bar.close > slow and breakout_level and bar.close > breakout_level:
                entry_price = bars[i + 1].open * (1 + fee)
                entry_index = i + 1
                stop = entry_price - cfg["atr_mult"] * atr
                highest = bars[i + 1].open
                in_position = True

        curve.append((bar.date, equity))

    result.equity = curve
    result.metrics = _metrics(curve, result.trades, closes, cfg)
    result.caveats = [
        "One symbol, one parameter set, no walk-forward. This measures what the rule did on this history, not what it will do next.",
        "Long only, no leverage, no shorting, no position sizing beyond one unit.",
        f"Costs: {cfg['commission_bps']} bps per side. Slippage beyond a gap-through stop is not modelled.",
        "Survivorship: the symbol exists today, so delisted failures of the same rule are not in the sample.",
        "No execution: this module never talks to a broker and never places an order.",
    ]
    return result


def _metrics(curve, trades, closes, cfg) -> dict:
    if not curve:
        return {}
    start_equity = curve[0][1]
    end_equity = curve[-1][1]
    days = max(1, len(curve))
    total_return = end_equity / start_equity - 1.0
    years = days / 252.0
    cagr = (end_equity / start_equity) ** (1 / years) - 1.0 if years > 0 and end_equity > 0 else None

    peak = curve[0][1]
    max_dd = 0.0
    for _, value in curve:
        peak = max(peak, value)
        max_dd = min(max_dd, value / peak - 1.0)

    wins = [t for t in trades if t.return_pct > 0]
    losses = [t for t in trades if t.return_pct <= 0]
    buy_hold = closes[-1] / closes[0] - 1.0
    return {
        "bars": len(curve),
        "trades": len(trades),
        "win_rate": (len(wins) / len(trades)) if trades else None,
        "avg_win": (sum(t.return_pct for t in wins) / len(wins)) if wins else None,
        "avg_loss": (sum(t.return_pct for t in losses) / len(losses)) if losses else None,
        "total_return": total_return,
        "cagr": cagr,
        "max_drawdown": max_dd,
        "buy_and_hold_return": buy_hold,
        "exposure": (sum(t.bars_held for t in trades) / len(curve)) if trades else 0.0,
        "params": cfg,
    }
