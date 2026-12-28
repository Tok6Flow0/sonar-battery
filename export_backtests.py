"""Build offline, price-free historical signal outcomes from the committed simulator outputs."""

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "backtests"
# dataset, report folder, ledger, profile, currency, equity column, starting balance
SERIES = [
    ('binance-btcusdt', 'btcusdt', 'trades.csv', 'Aligned + ignition', 'USDT', 'closing_equity', 10000),
    ('binance-ethusdt', 'ethusdt', 'trades.csv', 'Aligned + ignition', 'USDT', 'closing_equity', 10000),
    ('spy', 'spy', 'trades.csv', 'Aligned + ignition', 'USD', 'closing_equity', 10000),
]
PRIMARY = ['binance-btcusdt', 'binance-ethusdt', 'spy']
ZERO = D("0")


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def number(value):
    x = D(str(value))
    if not x.is_finite():
        raise ValueError("Nonfinite amount")
    return x


def encode(header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header.split())
    for row in rows:
        writer.writerow([format(v, "f") if isinstance(v, D) else v for v in row])
    return buf.getvalue().encode("utf-8")


def unpack(row):
    sign = 1 if row["side"] == "long" else -1
    gross = sign * number(row["quantity"]) * (number(row["exit"]) - number(row["entry"]))
    cost = number(row["fees"])
    return number(row["net"]), cost, number(row["funding_cashflow"]), gross


def scenarios(summary):
    runs = summary["runs"]
    return ((label, item["metrics"]) for label, item in runs.items())


def extract(key, folder, ledger, profile, currency, column, base, metrics):
    """Group completed legs by exit candle. The mark series includes open positions."""
    trades = read(folder / ledger)
    daily = read(folder / ("daily.csv" if base is None else "equity.csv"))
    prior = None
    balance = ZERO
    output = []
    groups = defaultdict(list)
    for ordinal, row in enumerate(trades, 1):
        entry = datetime.fromisoformat(row["entry_utc"])
        exit_end = datetime.fromisoformat(row["exit_bar_end_utc"])
        if (not entry.tzinfo or not exit_end.tzinfo or entry >= exit_end
                or (prior and prior > exit_end) or row["side"] not in ("long", "short")):
            raise ValueError(f"Invalid trade chronology in {key}, row {ordinal}")
        prior = exit_end
        net, cost, funding, gross = unpack(row)
        if cost < 0 or abs(gross + funding - cost - net) > D("0.000001"):
            raise ValueError(f"Trade cash flow mismatch in {key}, row {ordinal}")
        month = (exit_end - timedelta(microseconds=1)).strftime("%Y-%m")
        groups[month].append((row["side"], net, cost, funding))
        balance += net
        output.append(("historical_simulation", key, currency, ordinal, row["entry_utc"],
                       row["exit_bar_end_utc"], row["side"], row["reason"], cost, funding,
                       net, balance, "win" if net > 0 else "loss" if net < 0 else "flat"))
    if len(trades) != metrics["trades"] or abs(balance - metric_net(metrics)) > D("0.00001"):
        raise ValueError(f"Ledger does not reconcile with summary for {key}")
    months = defaultdict(list)
    previous_day = ""
    for row in daily:
        day = row.get("utc_day", row.get("session"))
        if not day or day <= previous_day:
            raise ValueError(f"Invalid daily series for {key}")
        previous_day = day
        months[day[:7]].append((day, number(row[column]) - number(base or 0)))
    start = ZERO
    monthly = []
    for month, marks in months.items():
        legs = groups.pop(month, [])
        end = marks[-1][1]
        monthly.append((key, profile, currency, month, marks[0][0], marks[-1][0], len(marks),
                        len(legs), sum(side == "long" for side, *_ in legs),
                        sum(side == "short" for side, *_ in legs),
                        sum(net > 0 for _, net, *_ in legs), sum(net < 0 for _, net, *_ in legs),
                        sum(net == 0 for _, net, *_ in legs), sum(t[2] for t in legs),
                        sum(t[3] for t in legs), sum(t[1] for t in legs), end - start, end))
        start = end
    if groups or abs(start - balance) > D("0.00001"):
        raise ValueError(f"Daily marks do not reconcile for {key}")
    return encode("record_type dataset currency source_row entry_utc exit_bar_end_utc side "
                  "exit_reason costs funding_cashflow net_pnl cumulative_closed_pnl outcome", output), monthly


def metric_net(metrics):
    return number(metrics["net"])


def build():
    exports = {}
    all_months, variants = [], []
    for key, subdir, ledger, profile, currency, column, base in SERIES:
        folder = ROOT / "reports" / subdir
        summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"), parse_float=D)
        runs = dict(scenarios(summary))
        exports[key + ".csv"], rows = extract(key, folder, ledger, profile, currency, column, base, runs[profile])
        all_months.extend(rows)
        if key in PRIMARY:
            for label, m in runs.items():
                variants.append((key, label, currency, m["trades"], m["win_pct"], metric_net(m),
                                 m["profit_factor"], m.get("return_pct"), m.get("max_drawdown_pct"),
                                 m.get("max_closed_drawdown_usd")))
    exports["monthly.csv"] = encode(
        "dataset profile currency month first_day last_day days closed_trades longs shorts wins losses flat "
        "costs_on_closed funding_on_closed closed_net_pnl marked_net_change cumulative_marked_net", all_months)
    exports["scenarios.csv"] = encode(
        "market_key scenario currency trades win_pct net_pnl profit_factor return_pct "
        "max_drawdown_pct max_closed_drawdown_usd", variants)
    return exports


def checksums(files):
    """Pin only the research files and the public strategy definitions. Never traverse raw data."""
    roots = [ROOT / name for name in (
        "DATA.md",
        "LICENSE",
        "README.md",
        "SPY.md",
        "STRATEGY.md",
        "backtest.py",
        "download.py",
        "download_spy.py",
        "export_backtests.py",
        "flow.json",
        "flusso.json",
        "simulation.py",
        "sonar.pine",
        "sonar.py",
        "test_download.py",
        "test_exports.py",
        "test_reports.py",
        "test_sonar.py",
        "test_spy.py",
    )]
    paths = roots + [OUT / "README.md"] + [p for p in (ROOT / "reports").rglob("*") if p.suffix in (".json", ".csv", ".md")]
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    hashes.update({"backtests/" + name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()})
    return "".join(f"{digest}  {name}\n" for name, digest in sorted(hashes.items())).encode()


def verify(files):
    expected = [{"mode": "signal", "trades": "backtests/" + k + ".csv"} for k in PRIMARY]
    manifest = json.loads((ROOT / "flusso.json").read_text())
    if manifest.get("evidence") != expected or manifest["kind"] != "prompt":
        raise ValueError("Historical simulations require self-reported signal entries")
    for key in PRIMARY:
        if len(files[key + ".csv"].splitlines()) <= 1 or len(files[key + ".csv"]) >= 2_000_000:
            raise ValueError(f"Empty or oversized Community CSV for {key}")


def main(write=False):
    files = build()
    verify(files)
    files["SHA256SUMS"] = checksums(files)
    if write:
        OUT.mkdir(exist_ok=True)
    for name, expected in files.items():
        path = OUT / name
        if write:
            path.write_bytes(expected)
        elif not path.is_file() or path.read_bytes() != expected:
            raise ValueError(f"Mismatch at {name}. Review inputs before rebuilding.")
    print("Historical simulation records and source checksums verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate exports and hashes after review")
    main(parser.parse_args().write)
