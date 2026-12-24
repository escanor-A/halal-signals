# -*- coding: utf-8 -*-
"""Four strategies with written rules, and a backtest behind every number.

A strategy is only allowed into this file with three things written down: the
entry condition, the exit condition, and the stop. If a rule cannot be stated
in one sentence with the parameter named, it does not belong here.

Each strategy is tested twice on the same series:

* **in-sample** - the first 70% of the bars, where the parameters were chosen.
* **out-of-sample** - the last 30%, untouched during that choice.

Both halves are printed with the number of trades. A strategy that loses money
out of sample is reported as losing; it is not quietly dropped, and it is never
presented as a recommendation.

A "recommendation" here is a sentence of the form: this strategy's entry rule
is true on the last bar, here is its stop and target from the rule, and here is
what the rule did in the out-of-sample window. It is analysis, not an order.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .prices import PriceSeries
from .technical import atr, ema_series, rsi, sma


class Context:
    """Indicator series computed once, so every strategy reads the same numbers."""

    def __init__(self, bars):
        self.bars = bars
        self.closes = [b.close for b in bars]
        self.highs = [b.high for b in bars]
        self.lows = [b.low for b in bars]
        self.volumes = [b.volume for b in bars]
        self.atr = [atr(bars[: i + 1], 14) for i in range(len(bars))]
        self.rsi = [rsi(self.closes[: i + 1], 14) for i in range(len(bars))]
        self.sma20 = [sma(self.closes[: i + 1], 20) for i in range(len(bars))]
        self.sma50 = [sma(self.closes[: i + 1], 50) for i in range(len(bars))]
        self.sma200 = [sma(self.closes[: i + 1], 200) for i in range(len(bars))]
        macd_line, signal_line = _macd_series(self.closes)
        self.macd = macd_line
        self.macd_signal = signal_line
        self.avg_vol20 = [
            (sum(self.volumes[i - 19 : i + 1]) / 20) if i >= 19 else None for i in range(len(bars))
        ]
        self.highest_high = [
            max(self.highs[i - 19 : i]) if i >= 20 else None for i in range(len(bars))
        ]  # highest high of the 20 bars BEFORE bar i
        self.lowest_low = [
            min(self.lows[i - 9 : i]) if i >= 10 else None for i in range(len(bars))
        ]  # lowest low of the 10 bars before bar i


def _macd_series(closes):
    if len(closes) < 35:
        return [None] * len(closes), [None] * len(closes)
    fast = ema_series(closes, 12)
    slow = ema_series(closes, 26)
    length = min(len(fast), len(slow))
    macd_line = [fast[-length:][i] - slow[-length:][i] for i in range(length)]
    signal = ema_series(macd_line, 9)
    pad_macd = [None] * (len(closes) - len(macd_line)) + macd_line
    pad_signal = [None] * (len(closes) - len(signal)) + signal
    return pad_macd, pad_signal


@dataclass
class Strategy:
    id: str
    name: str
    kind: str
    entry_rule: str
    exit_rule: str
    stop_rule: str
    params: dict = field(default_factory=dict)

    def warmup(self) -> int:
        return 210

    # --- the three rules, one method each -------------------------------------
    def entry(self, ctx: Context, i: int) -> bool:
        raise NotImplementedError

    def exit(self, ctx: Context, i: int) -> bool:
        raise NotImplementedError

    def stop(self, ctx: Context, i: int, entry_price: float) -> float:
        raise NotImplementedError


class TrendFollowing(Strategy):
    def __init__(self):
        super().__init__(
            id="trend_ma_macd",
            name="Trend: price above SMA(200), SMA(50) above SMA(200), MACD crossing up",
            kind="trend",
            entry_rule=(
                "close > SMA(200) AND SMA(50) > SMA(200) AND MACD crosses above its signal line "
                "on this bar"
            ),
            exit_rule="close < SMA(50) OR MACD crosses below its signal line",
            stop_rule="entry - 3 x ATR(14)",
            params={"atr_mult": 3.0},
        )

    def entry(self, ctx, i):
        if i < 2 or None in (ctx.sma50[i], ctx.sma200[i], ctx.macd[i], ctx.macd_signal[i]):
            return False
        if ctx.macd[i - 1] is None or ctx.macd_signal[i - 1] is None:
            return False
        crossed = ctx.macd[i] > ctx.macd_signal[i] and ctx.macd[i - 1] <= ctx.macd_signal[i - 1]
        return bool(crossed and ctx.closes[i] > ctx.sma200[i] and ctx.sma50[i] > ctx.sma200[i])

    def exit(self, ctx, i):
        if None in (ctx.sma50[i], ctx.macd[i], ctx.macd_signal[i]):
            return False
        below_sma = ctx.closes[i] < ctx.sma50[i]
        crossed_down = (
            ctx.macd[i - 1] is not None
            and ctx.macd_signal[i - 1] is not None
            and ctx.macd[i] < ctx.macd_signal[i]
            and ctx.macd[i - 1] >= ctx.macd_signal[i - 1]
        )
        return bool(below_sma or crossed_down)

    def stop(self, ctx, i, entry_price):
        return entry_price - self.params["atr_mult"] * (ctx.atr[i] or 0.0)


class Breakout(Strategy):
    def __init__(self):
        super().__init__(
            id="breakout_20d_volume",
            name="Breakout: 20-session high on 1.5x volume",
            kind="breakout",
            entry_rule="close > highest high of the previous 20 sessions AND volume > 1.5 x 20-session average volume",
            exit_rule="close < lowest low of the previous 10 sessions",
            stop_rule="entry - 2 x ATR(14)",
            params={"atr_mult": 2.0, "volume_mult": 1.5},
        )

    def entry(self, ctx, i):
        if ctx.highest_high[i] is None or ctx.avg_vol20[i] in (None, 0):
            return False
        return bool(ctx.closes[i] > ctx.highest_high[i] and ctx.volumes[i] > self.params["volume_mult"] * ctx.avg_vol20[i])

    def exit(self, ctx, i):
        return bool(ctx.lowest_low[i] is not None and ctx.closes[i] < ctx.lowest_low[i])

    def stop(self, ctx, i, entry_price):
        return entry_price - self.params["atr_mult"] * (ctx.atr[i] or 0.0)


class Pullback(Strategy):
    def __init__(self):
        super().__init__(
            id="pullback_uptrend",
            name="Pullback: uptrend, price dips below SMA(20) with RSI under 45",
            kind="pullback",
            entry_rule="close > SMA(200) AND close < SMA(20) AND RSI(14) < 45",
            exit_rule="RSI(14) > 60 OR close < SMA(200)",
            stop_rule="entry - 2 x ATR(14)",
            params={"atr_mult": 2.0, "rsi_entry": 45, "rsi_exit": 60},
        )

    def entry(self, ctx, i):
        if None in (ctx.sma20[i], ctx.sma200[i], ctx.rsi[i]):
            return False
        return bool(
            ctx.closes[i] > ctx.sma200[i]
            and ctx.closes[i] < ctx.sma20[i]
            and ctx.rsi[i] < self.params["rsi_entry"]
        )

    def exit(self, ctx, i):
        if None in (ctx.rsi[i], ctx.sma200[i]):
            return False
        return bool(ctx.rsi[i] > self.params["rsi_exit"] or ctx.closes[i] < ctx.sma200[i])

    def stop(self, ctx, i, entry_price):
        return entry_price - self.params["atr_mult"] * (ctx.atr[i] or 0.0)


class MeanReversion(Strategy):
    def __init__(self):
        super().__init__(
            id="reversion_rsi30",
            name="Reversion: RSI(14) below 30 in a non-crashing trend",
            kind="reversion",
            entry_rule="RSI(14) < 30 AND close > SMA(200) x 0.9 (not in a collapse)",
            exit_rule="RSI(14) > 55 OR close > SMA(20)",
            stop_rule="entry - 1.5 x ATR(14)",
            params={"atr_mult": 1.5, "rsi_entry": 30, "rsi_exit": 55, "trend_floor": 0.9},
        )

    def entry(self, ctx, i):
        if None in (ctx.rsi[i], ctx.sma200[i]):
            return False
        return bool(ctx.rsi[i] < self.params["rsi_entry"] and ctx.closes[i] > self.params["trend_floor"] * ctx.sma200[i])

    def exit(self, ctx, i):
        if None in (ctx.rsi[i], ctx.sma20[i]):
            return False
        return bool(ctx.rsi[i] > self.params["rsi_exit"] or ctx.closes[i] > ctx.sma20[i])

    def stop(self, ctx, i, entry_price):
        return entry_price - self.params["atr_mult"] * (ctx.atr[i] or 0.0)


STRATEGIES = [TrendFollowing(), Breakout(), Pullback(), MeanReversion()]


@dataclass
class Trade:
    entry_date: str
    entry_price: float
    exit_date: str
    exit_price: float
    reason: str
    return_pct: float
    r_multiple: float | None
    bars_held: int


def run(strategy: Strategy, bars, commission_bps: float = 10.0) -> dict:
    """Long-only, next-bar entries, intrabar stop, exit at the next open."""
    ctx = Context(bars)
    fee = commission_bps / 10_000.0
    trades: list[Trade] = []
    in_pos = False
    entry_price = stop_price = 0.0
    entry_index = 0

    for i in range(strategy.warmup(), len(bars) - 1):
        bar = bars[i]
        if in_pos:
            if bar.low <= stop_price:
                fill = min(stop_price, bar.open)
                gross = fill / entry_price - 1.0
                risk = entry_price - stop_price
                trades.append(
                    Trade(bars[entry_index].date, entry_price, bar.date, fill, "stop",
                          gross - 2 * fee, (fill - entry_price) / risk if risk else None, i - entry_index)
                )
                in_pos = False
            elif strategy.exit(ctx, i):
                fill = bars[i + 1].open * (1 - fee)
                gross = fill / entry_price - 1.0
                risk = entry_price - stop_price
                trades.append(
                    Trade(bars[entry_index].date, entry_price, bar.date, fill, "rule exit",
                          gross - fee, (fill - entry_price) / risk if risk else None, i - entry_index)
                )
                in_pos = False
        if not in_pos and strategy.entry(ctx, i):
            entry_price = bars[i + 1].open * (1 + fee)
            stop_price = strategy.stop(ctx, i, entry_price)
            if stop_price >= entry_price:  # a stop above the entry is not a stop
                continue
            entry_index = i + 1
            in_pos = True

    return {"trades": trades, "metrics": _metrics(trades, len(bars))}


def _metrics(trades: list[Trade], bars: int) -> dict:
    if not trades:
        return {
            "trades": 0,
            "win_rate": None,
            "avg_r": None,
            "total_return": 0.0,
            "expectancy_pct": None,
            "note": "no trades in this window",
        }
    wins = [t for t in trades if t.return_pct > 0]
    equity = 1.0
    for trade in trades:
        equity *= 1 + trade.return_pct
    r_multiples = [t.r_multiple for t in trades if t.r_multiple is not None]
    return {
        "trades": len(trades),
        "win_rate": len(wins) / len(trades),
        "avg_r": (sum(r_multiples) / len(r_multiples)) if r_multiples else None,
        "total_return": equity - 1.0,
        "expectancy_pct": sum(t.return_pct for t in trades) / len(trades),
        "avg_bars_held": sum(t.bars_held for t in trades) / len(trades),
        "bars": bars,
    }


def evaluate(strategy: Strategy, series: PriceSeries, split: float = 0.7, commission_bps: float = 10.0) -> dict:
    """Run the strategy on the in-sample and out-of-sample halves separately."""
    bars = series.bars
    cut = max(strategy.warmup() + 50, int(len(bars) * split))
    in_sample = run(strategy, bars[:cut], commission_bps)
    out_sample = run(strategy, bars[cut:], commission_bps)
    oos = out_sample["metrics"]
    verdict = "no out-of-sample trades"
    if oos["trades"]:
        if oos["total_return"] > 0 and (oos["win_rate"] or 0) >= 0.4:
            verdict = "profitable out of sample"
        elif oos["total_return"] > 0:
            verdict = "profitable but with a low win rate"
        else:
            verdict = "losing out of sample"
    return {
        "strategy": strategy,
        "in_sample": in_sample,
        "out_of_sample": out_sample,
        "split_date": bars[cut].date,
        "verdict": verdict,
        "caveats": [
            "Long only, next-bar fills, costs charged per side; the same caveats as hs/backtest.py.",
            "Parameters were chosen on the in-sample window; the out-of-sample result is the one that counts.",
            f"{oos['trades']} out-of-sample trades is a small sample: one good month can flip the sign.",
            "No execution. A recommendation is a description of a rule that fired, not an order.",
        ],
    }


def current_signal(strategy: Strategy, series: PriceSeries, account_value: float | None = None,
                   risk_pct: float = 0.01) -> dict:
    """Does the entry rule hold on the last bar, and what would the rule say next?"""
    bars = series.bars
    ctx = Context(bars)
    i = len(bars) - 1
    fired = strategy.entry(ctx, i)
    out = {
        "strategy_id": strategy.id,
        "strategy_name": strategy.name,
        "kind": strategy.kind,
        "fired": fired,
        "as_of": bars[i].date,
        "entry_rule": strategy.entry_rule,
        "exit_rule": strategy.exit_rule,
        "stop_rule": strategy.stop_rule,
    }
    if not fired:
        return out
    entry = bars[i].close
    stop = strategy.stop(ctx, i, entry)
    risk = entry - stop
    if risk <= 0:
        return {**out, "fired": False, "note": "the stop rule produced a stop above the entry; no signal"}
    out.update(
        {
            "entry": entry,
            "stop": stop,
            "risk_per_share": risk,
            "target_2r": entry + 2 * risk,
            "target_3r": entry + 3 * risk,
            "atr": ctx.atr[i],
        }
    )
    if account_value:
        shares = int(math.floor((account_value * risk_pct) / risk))
        out["shares_at_risk_pct"] = shares
        out["notional"] = shares * entry
    return out


def scan(series: PriceSeries, split: float = 0.7) -> dict:
    """Every strategy: its out-of-sample record and whether it fires today."""
    rows = []
    for strategy in STRATEGIES:
        result = evaluate(strategy, series, split=split)
        signal = current_signal(strategy, series)
        rows.append({"evaluation": result, "signal": signal})
    firing = [row for row in rows if row["signal"]["fired"]]
    return {
        "symbol": series.symbol,
        "as_of": series.bars[-1].date,
        "rows": rows,
        "firing": firing,
        "summary": (
            f"{len(firing)} of {len(rows)} strategies have their entry rule true on {series.bars[-1].date}."
            if firing
            else f"No strategy has its entry rule true on {series.bars[-1].date}."
        ),
        "note": (
            "A recommendation is a rule that fired plus its measured record. It is analysis, not an order, "
            "and no return is promised. Where a strategy lost out of sample, the table says so."
        ),
    }
