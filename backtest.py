"""Build reproducible event studies and optional historical simulations."""

import argparse
import csv
import json
from collections import Counter
from dataclasses import asdict, replace
from math import fsum
from statistics import median

from simulation import CAPITAL, NOTIONAL, baseline, simulate
from sonar import BAR, DAY, DEFAULT, PROFILES, ROOT, STARTS, UNIT, detect, iso, load


def describe(result):
    pnl = [trade.net for trade in result.trades]
    gains = fsum(x for x in pnl if x > 0)
    losses = -fsum(x for x in pnl if x < 0)
    peak = CAPITAL
    drawdown = 0
    for value in result.equity:
        peak = max(peak, value)
        drawdown = min(drawdown, 100 * (value / peak - 1))
    return {
        "trades": len(pnl),
        "capped_targets": sum(t.position.capped for t in result.trades),
        "win_pct": 100 * sum(x > 0 for x in pnl) / len(pnl) if pnl else None,
        "net": fsum(pnl),
        "return_pct": 100 * fsum(pnl) / CAPITAL,
        "max_drawdown_pct": drawdown,
        "profit_factor": gains / losses if losses else None,
        "net_bps_per_trade": 10000 * fsum(pnl) / (NOTIONAL * len(pnl)) if pnl else None,
        "fees_paid": fsum(t.position.fee + t.exit_fee for t in result.trades),
        "funding_cashflow": fsum(t.position.funding for t in result.trades),
        "gross_after_slippage": fsum(t.position.pnl(t.exit) for t in result.trades),
        "exit_counts": dict(Counter(t.reason for t in result.trades)),
        "skipped": dict(result.skipped),
    }


def study(bars, sides, horizon):
    """Directional change to a fixed close. Do not carry a horizon across sessions."""
    observations = []
    for i, d in sides.items():
        if i + horizon >= len(bars):
            continue
        opening, last = bars[i + 1], bars[i + horizon]
        if last.t - bars[i].t != horizon * BAR or not opening.volume or not last.volume:
            continue
        observations.append(d * 10000 * (last.close - opening.open) / opening.open)
    n = len(observations)
    return {
        "n": n, "mean_bps": fsum(observations) / n if n else None,
        "median_bps": median(observations) if n else None,
        "favorable_pct": 100 * sum(x > 0 for x in observations) / n if n else None,
    }


def fmt(v):
    if v is None:
        return "—"
    digits = 4 if 0 < abs(v) < 0.01 else 2
    return f"{v:,.{digits}f}".replace("-", "−")


def csv_file(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def event_rows(bars, events):
    for i, event in events.items():
        label = {1: "bull_fire", -1: "bear_fire", 0: "ignition"}[event.side]
        confirmation = ("confirmed" if event.aligned else "split") if event.side else ""
        relative = "" if event.relative is None else f"{event.relative:.8f}"
        yield (iso(bars[i].t + BAR), label, f"{event.tension:.8f}", f"{event.charge:.4f}",
               relative, event.current, event.saved, event.length, int(event.seen),
               int(event.verified), confirmation, int(event.selected(DEFAULT)))


def trade_rows(bars, trades):
    for trade in trades:
        p = trade.position
        yield (iso(bars[p.signal + 1].t), iso(bars[trade.last].t + BAR),
               "long" if p.side == 1 else "short", f"{p.fill / UNIT:.6f}", f"{p.stop / UNIT:.6f}",
               f"{p.target / UNIT:.6f}", f"{trade.exit / UNIT:.6f}", f"{p.qty:.12f}",
               f"{p.fee + trade.exit_fee:.8f}", f"{p.funding:.8f}", f"{trade.net:.8f}", trade.reason)


def calendar(bars, result):
    end_values, annual = {}, {}
    days = []
    for i, value in enumerate(result.equity, result.first):
        if i == len(bars) - 1 or bars[i + 1].t // DAY != bars[i].t // DAY:
            day = iso(bars[i].t)[:10]
            days.append((day, f"{value:.8f}"))
            end_values[day[:4]] = value
    previous = CAPITAL
    for year, value in end_values.items():
        annual[year] = 100 * (value / previous - 1)
        previous = value
    return days, annual


def render(data):
    currency = data["currency"]
    lines = [
        f'# {data["market"]}', "",
        f'{data["start_utc"][:10]} through {data["last_open_utc"][:10]} UTC · '
        f'{data["bars"]:,} three-minute candles · {data["warm_up"]:,} earlier bars for warm-up',
        "",
        "[Signals](events.csv) · [Trade ledger](trades.csv) · [Daily equity](equity.csv) · "
        "[Metrics](summary.json) · [Input checksums](data.json) · [Method](../../README.md#method)",
        "", "## Breakout direction", "",
        f'{data["warnings"]:,} ignition warnings and {data["bull"] + data["bear"]:,} directional fires '
        f'({data["bull"]:,} bullish, {data["bear"]:,} bearish). The groups below overlap. '
        "Positive moves favor the indicated direction. Each move begins at the next open, excludes costs "
        "and requires an uninterrupted window with active endpoints.", "",
        "| Filter | Fires | 15m sample | 15m mean (bps) | 60m sample | 60m mean (bps) | 60m favorable |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, record in data["study"].items():
        a, b = record["15m"], record["60m"]
        lines.append(f'| {label} | {record["signals"]:,} | {a["n"]:,} | {fmt(a["mean_bps"])} | '
                     f'{b["n"]:,} | {fmt(b["mean_bps"])} | {fmt(b["favorable_pct"])}% |')
    lines += [
        "", "## Optional trade simulation", "",
        f"Each run starts with {CAPITAL:,.0f} {currency} and uses fixed {NOTIONAL:.0f} {currency} positions. "
        "The first four runs change the entry filter. Remaining rows change one assumption or cost "
        f"scenario for **{DEFAULT}**. Trade and equity files cover this default only.",
        "", f"| Run | Trades | Win rate | Net {currency} | Return | Max drawdown | Profit factor | Net bps/trade |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, record in data["runs"].items():
        r = record["metrics"]
        lines.append(f'| {label} | {r["trades"]:,} | {fmt(r["win_pct"])}% | {fmt(r["net"])} | '
                     f'{fmt(r["return_pct"])}% | {fmt(r["max_drawdown_pct"])}% | {fmt(r["profit_factor"])} | '
                     f'{fmt(r["net_bps_per_trade"])} |')
    base = data["runs"][DEFAULT]["metrics"]
    costs = (f'Default fees totaled {fmt(base["fees_paid"])} USDT. '
             f'Net funding was {fmt(base["funding_cashflow"])} USDT. '
             "Some settlement marks are [estimates](../../DATA.md). " if currency == "USDT" else
             "The default assumes one tick of slippage, zero commission and no borrow fee. "
             "[Feed coverage](../../SPY.md) can affect volume signals. ")
    capped = data["runs"]["20-bar support or resistance cap"]["metrics"]["capped_targets"]
    lines += [
        "", f"The 20-bar rule moved the target closer on {capped:,} trades. All other target levels "
        "in that run stayed at 2R.", "", costs + f'Both stop and target were reachable on {base["exit_counts"].get("both_stop", 0)} '
        "ambiguous bars. The default takes the stop first.",
        "", "## Calendar returns for Aligned + ignition", "",
        "Returns use the prior year-end equity or initial capital. Only dates in the indicated sample count.", "",
        "| Year | Return |", "| --- | ---: |",
    ]
    for year, value in data["calendar_pct"].items():
        lines.append(f"| {year} | {fmt(value)}% |")
    lines += ["", "Historical simulation only. No live or Flusso paper orders were placed.", ""]
    return "\n".join(lines)


def build(market):
    bars, funding, first = load(market)
    out = ROOT / "reports" / market
    source = json.loads((out / "data.json").read_text())
    events = {i: e for i, e in detect(bars).items() if i >= first}
    counts = Counter(e.side for e in events.values())
    data = {
        "market": source["market"], "currency": "USD" if market == "spy" else "USDT",
        "start_utc": iso(bars[first].t), "last_open_utc": iso(bars[-1].t),
        "bars": len(bars) - first, "warm_up": first, "capital": CAPITAL, "notional": NOTIONAL,
        "warnings": counts[0], "bull": counts[1], "bear": counts[-1],
        "default": DEFAULT, "study": {}, "runs": {},
    }
    model = baseline(market)

    def scenario(label, profile, sides, config):
        result = simulate(bars, sides, funding, market, first, config)
        data["runs"][label] = {"filter": profile, "model": asdict(config), "metrics": describe(result)}
        return result

    for profile in PROFILES:
        sides = {i: e.side for i, e in events.items() if e.selected(profile)}
        data["study"][profile] = {
            "signals": len(sides), "15m": study(bars, sides, 5), "60m": study(bars, sides, 20),
        }
        result = scenario(profile, profile, sides, model)
        if profile == DEFAULT:
            default_sides = sides
            days, data["calendar_pct"] = calendar(bars, result)
            csv_file(out / "equity.csv", ["utc_day", "closing_equity"], days)
            csv_file(out / "trades.csv",
                     ["entry_utc", "exit_bar_end_utc", "side", "entry", "stop", "target", "exit",
                      "quantity", "fees", "funding_cashflow", "net", "reason"], trade_rows(bars, result.trades))
        del result
    for label, config in (
        ("20-bar support or resistance cap", replace(model, cap_at_range=True)),
        ("1R target", replace(model, reward=1)),
        ("Target first on ambiguous bars", replace(model, target_first=True)),
        ("No fees, slippage or funding", replace(model, fee=0, slippage=0, funding=False)),
        ("Double fees and slippage", replace(model, fee=model.fee * 2, slippage=model.slippage * 2)),
    ):
        scenario(label, DEFAULT, default_sides, config)

    csv_file(out / "events.csv",
             ["bar_close_utc", "event", "tension", "charge_pct", "relative_volume", "current_bias",
              "saved_bias", "squeeze_bars", "ignition_seen", "ignition_verified", "agreement", "default_signal"],
             event_rows(bars, events))
    clean = json.loads(json.dumps(data, allow_nan=False), parse_float=lambda x: round(float(x), 8))
    (out / "summary.json").write_text(json.dumps(clean, indent=2) + "\n", encoding="utf-8")
    (out / "README.md").write_text(render(clean), encoding="utf-8")
    print(market, data["runs"][DEFAULT]["metrics"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market", choices=[*STARTS, "binance", "all"], default="all")
    selected = parser.parse_args().market
    for key in STARTS:
        if selected in ("all", key) or (selected == "binance" and key != "spy"):
            build(key)
