# -*- coding: utf-8 -*-
"""Command line entry point.

    python -m hs screen 2222.SR AAPL        full report per symbol
    python -m hs trend AAPL                 trend factors only
    python -m hs startups                   new Form D rounds and S-1 filings
    python -m hs backtest AAPL --slow 200   one rule on one symbol
    python -m hs dcf --help                 fair-value maths, assumptions required
    python -m hs sources                    what each source covers, and the gaps
    python -m hs selftest                   offline checks of the maths
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

from . import __version__, backtest, fundamentals, prices, report, sharia, tradability, trend, valuation

CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")


def load_config() -> dict:
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def load_override(path: str | None) -> dict:
    if not path:
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def apply_override(fund: fundamentals.Fundamentals, override: dict) -> None:
    if not override:
        return
    source_name = override.get("source_name", "manual input")
    source_url = override.get("source_url", "")
    source = source_name + (f" <{source_url}>" if source_url else "")
    for key, value in (override.get("fields") or {}).items():
        if value is None:
            continue
        fund.override(key, float(value), source, note="supplied by hand", period=override.get("period", ""))
    if override.get("market_cap"):
        fund.market_cap = float(override["market_cap"])
        fund.market_cap_source = source


def screen_one(symbol: str, args, config: dict) -> dict:
    override = load_override(getattr(args, "override", None))
    fund = fundamentals.load(symbol, offline=args.offline, prefer=args.provider)
    apply_override(fund, override)

    series = prices.fetch(symbol, range_=args.range, offline=args.offline)
    if fund.currency and series.currency and fund.currency != series.currency:
        print(
            f"warning: {symbol} fundamentals are in {fund.currency} but prices are in {series.currency}",
            file=sys.stderr,
        )
    if fund.market_cap is None:
        shares = fund.get("shares_outstanding")
        if shares:
            fund.market_cap = shares * series.last.close
            fund.market_cap_source = (
                f"shares outstanding x last close ({series.last.close} {series.currency} on {series.last.date})"
            )

    trad = tradability.evaluate(series, config.get("tradability"), today=date.today().isoformat())
    screen = sharia.screen(fund, business_override=override.get("business"))
    mult = valuation.multiples(fund, series.last.close)

    trend_block = {
        "momentum": trend.momentum(series),
        "filings": trend.filings(symbol, offline=args.offline),
        "news": {"available": False, "reason": "skipped (--no-news)"} if args.no_news else trend.news(
            f"{fund.company_name or symbol} stock", offline=args.offline
        ),
        "startups": {"available": False, "reason": "skipped (--no-news)"} if args.no_news else trend.startup_radar(limit=8, offline=args.offline),
        "unavailable": [row for row in trend.availability() if row["status"] in ("not available", "partial")],
    }

    bt_block = None
    if not args.no_backtest:
        bt = backtest.run(series, config.get("backtest"))
        bt_block = {"metrics": bt.metrics, "params": bt.params, "caveats": bt.caveats, "trades": [t.__dict__ for t in bt.trades]}

    markdown = report.build(symbol, trad, screen, mult, trend_block, bt_block)
    return {
        "symbol": symbol,
        "verdict": screen.verdict,
        "tradability": trad.verdict,
        "markdown": markdown,
        "tradability_metrics": trad.metrics,
        "ratios": [
            {"id": r.rule.id, "standard": r.rule.standard, "value": r.value, "status": r.status, "missing": r.missing}
            for r in screen.ratios
        ],
        "provider": fund.provider,
        "period": fund.period_end,
    }


def cmd_screen(args) -> int:
    config = load_config()
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    results = []
    for symbol in args.symbols:
        try:
            results.append(screen_one(symbol, args, config))
        except Exception as exc:  # a broken symbol must not kill the batch
            print(f"{symbol}: failed - {type(exc).__name__}: {exc}", file=sys.stderr)
            results.append({"symbol": symbol, "error": f"{type(exc).__name__}: {exc}"})
    for result in results:
        if result.get("error"):
            continue
        path = os.path.join(out_dir, f"{result['symbol'].replace('/', '-')}.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(result["markdown"])
        print(f"{result['symbol']}: {result['tradability']} | {result['verdict']} -> {path}")
    if args.json:
        print(json.dumps([{k: v for k, v in r.items() if k != "markdown"} for r in results], indent=2, ensure_ascii=False))
    return 0 if any(not r.get("error") for r in results) else 1


def cmd_trend(args) -> int:
    series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
    block = {
        "momentum": trend.momentum(series),
        "filings": trend.filings(args.symbol, offline=args.offline),
        "news": trend.news(args.symbol, offline=args.offline),
    }
    print(json.dumps(block, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_startups(args) -> int:
    data = trend.startup_radar(limit=args.limit, offline=args.offline)
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_backtest(args) -> int:
    series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
    params = {
        "slow_sma": args.slow,
        "breakout": args.breakout,
        "atr_period": args.atr,
        "atr_mult": args.atr_mult,
        "commission_bps": args.costs,
    }
    result = backtest.run(series, params)
    print(json.dumps(
        {
            "symbol": result.symbol,
            "params": result.params,
            "metrics": result.metrics,
            "trades": [t.__dict__ for t in result.trades],
            "caveats": result.caveats,
        },
        indent=2,
        ensure_ascii=False,
        default=str,
    ))
    return 0


def cmd_dcf(args) -> int:
    net_debt = (args.debt or 0) - (args.cash or 0)
    out = valuation.dcf(
        fcf_base=args.fcf,
        growth_rate=args.growth,
        years=args.years,
        terminal_growth=args.terminal,
        discount_rate=args.discount,
        shares=args.shares,
        net_debt=net_debt,
    )
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_sources(args) -> int:
    print("## Trend factors")
    for row in trend.availability():
        print(f"- {row['factor']}: {row['status']} ({row['source']})")
    print("\n## Valuation inputs")
    for row in valuation.INPUT_SOURCES:
        print(f"- {row['input']}: free={row['free']} | paid={row['paid'] or '-'}")
    print("\n## Sharia rules")
    for rule in sharia.RULES:
        print(f"- {rule.standard} | {rule.name} | limit {rule.threshold:.2%} | {rule.source_name}")
    return 0


def cmd_selftest(args) -> int:
    from . import selftest

    return selftest.main()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hs", description="halal-signals: trade filter, Sharia screen, trend factors and a backtest.")
    parser.add_argument("--version", action="version", version=f"halal-signals {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("screen", help="full report for one or more symbols")
    p.add_argument("symbols", nargs="+")
    p.add_argument("--out", default="reports")
    p.add_argument("--range", default="2y")
    p.add_argument("--provider", choices=["edgar", "yahoo"], default=None)
    p.add_argument("--override", default=None, help="JSON file with hand-checked fields and their source")
    p.add_argument("--no-backtest", action="store_true")
    p.add_argument("--no-news", action="store_true")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_screen)

    p = sub.add_parser("trend", help="trend factors for one symbol")
    p.add_argument("symbol")
    p.add_argument("--range", default="1y")
    p.add_argument("--offline", action="store_true")
    p.set_defaults(func=cmd_trend)

    p = sub.add_parser("startups", help="new US Form D rounds and S-1 IPO filings")
    p.add_argument("--limit", type=int, default=15)
    p.add_argument("--offline", action="store_true")
    p.set_defaults(func=cmd_startups)

    p = sub.add_parser("backtest", help="one entry/exit rule on one symbol")
    p.add_argument("symbol")
    p.add_argument("--range", default="5y")
    p.add_argument("--slow", type=int, default=200)
    p.add_argument("--breakout", type=int, default=20)
    p.add_argument("--atr", type=int, default=14)
    p.add_argument("--atr-mult", dest="atr_mult", type=float, default=3.0)
    p.add_argument("--costs", type=float, default=10.0, help="commission in basis points per side")
    p.add_argument("--offline", action="store_true")
    p.set_defaults(func=cmd_backtest)

    p = sub.add_parser("dcf", help="fair value from assumptions you supply")
    p.add_argument("--fcf", type=float, required=True)
    p.add_argument("--growth", type=float, required=True)
    p.add_argument("--years", type=int, required=True)
    p.add_argument("--terminal", type=float, required=True)
    p.add_argument("--discount", type=float, required=True)
    p.add_argument("--shares", type=float, required=True)
    p.add_argument("--debt", type=float, default=None)
    p.add_argument("--cash", type=float, default=None)
    p.set_defaults(func=cmd_dcf)

    p = sub.add_parser("sources", help="list every source, rule and known gap")
    p.set_defaults(func=cmd_sources)

    p = sub.add_parser("selftest", help="offline checks of the maths")
    p.set_defaults(func=cmd_selftest)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
