"""Rebuild 3-minute USD-M perpetual datasets using public Binance data."""

import argparse
import csv
import hashlib
import io
import json
import math
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
REST = "https://fapi.binance.com/fapi/v1"
VISION = "https://data.binance.vision/data/futures/um/monthly/klines"
BAR = 180_000
MARK = 14_400_000
INTERVAL = 2 * MARK
DEFAULT_END = date(2026, 12, 28)
FIRST_BAR = {"BTCUSDT": 1_567_965_420_000, "ETHUSDT": 1_574_840_700_000}
FIRST_RATE = {"BTCUSDT": 1_568_102_400_000, "ETHUSDT": 1_574_841_600_000}
FIRST_MARK = 1_577_088_000_000  # First 4-hour mark candle has just 117 samples.
USABLE_FROM = FIRST_MARK + INTERVAL
# Days with flat archived bars or 15-minute aggregation discrepancies. See DATA.md.
REVIEW_DAYS = (
    "2021-02-22", "2021-03-02", "2021-05-15", "2022-05-01", "2022-05-28",
    "2023-08-16", "2023-09-12", "2023-11-10", "2023-11-14",
    "2024-03-27", "2024-03-28", "2024-10-28", "2025-01-14", "2025-01-29", "2025-08-29",
)
REST_LOCK = Lock()
last_request = 0.0


def throttle():
    """Limit REST calls to four per second across all download workers."""
    global last_request
    with REST_LOCK:
        delay = last_request + 0.25 - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        last_request = time.monotonic()


def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat().replace("+00:00", "Z")


def midnight(day):
    return (day - date(1970, 1, 1)).days * 86_400_000


def fetch(symbol, url, filename):
    cache = ROOT / "data" / symbol.lower() / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / filename
    if path.is_file():
        return path.read_bytes()
    for attempt in range(4):
        try:
            if url.startswith(REST):
                throttle()
            with urlopen(url, timeout=30) as response:
                payload = response.read()
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(payload)
            tmp.replace(path)
            return payload
        except (URLError, TimeoutError) as exc:
            if isinstance(exc, HTTPError) and 400 <= exc.code < 500:
                raise  # Respect rate limits and regional availability.
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def rest_rows(symbol, endpoint, start, end):
    step, interval = {
        "klines": (BAR, "&interval=3m"),
        "markPriceKlines": (MARK, "&interval=4h"),
        "fundingRate": (INTERVAL, ""),
    }[endpoint]
    url = f"{REST}/{endpoint}?symbol={symbol}{interval}"
    span = 1000 * step

    def page_at(left):
        right = min(left + span, end)
        payload = fetch(symbol, f"{url}&startTime={left}&endTime={right - 1}&limit=1000",
                        f"{endpoint}-{left}-{right}.json")
        page = json.loads(payload)
        if not isinstance(page, list):
            raise ValueError(f"Invalid {endpoint} response at {utc(left)}")
        return page

    with ThreadPoolExecutor(5) as pool:
        for page in pool.map(page_at, range(start, end, span)):
            yield from page


def archive_month(symbol, month):
    name = f"{symbol}-3m-{month}.zip"
    url = f"{VISION}/{symbol}/3m/{name}"
    checksum = fetch(symbol, url + ".CHECKSUM", name + ".CHECKSUM").decode().split()[0]
    raw = fetch(symbol, url, name)
    if hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError(f"Checksum mismatch for {name}")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return archive.read(name.removesuffix(".zip") + ".csv").decode()


def archived_rows(symbol, boundary):
    months = [f"{y}-{m:02}" for y in range(2020, boundary.year + 1)
              for m in range(1, 13) if date(y, m, 1) < boundary]
    with ThreadPoolExecutor(4) as pool:
        for text in pool.map(lambda month: archive_month(symbol, month), months):
            for row in csv.reader(io.StringIO(text)):
                if row and row[0] != "open_time":
                    yield row


def reviewed_rows(symbol, start, stop):
    """Native 3m REST candles for dates with known archive issues."""
    for day in REVIEW_DAYS:
        t = midnight(date.fromisoformat(day))
        if start <= t < stop:
            rows = rest_rows(symbol, "klines", t, t + 86_400_000)
            yield from checked_candles(rows, t, t + 86_400_000)


def candles(symbol, cutoff):
    start = midnight(date(2020, 1, 1))
    boundary = cutoff.replace(day=1)
    stop = midnight(boundary)
    yield from checked_candles(rest_rows(symbol, "klines", FIRST_BAR[symbol], start),
                               FIRST_BAR[symbol], start)
    review = {r[0]: r for r in reviewed_rows(symbol, start, stop)}
    prices = volumes = total = 0
    archive = checked_candles(archived_rows(symbol, boundary), start, stop)
    for old in archive:
        row = review.pop(old[0], None)
        if row is None:
            yield old
            continue
        prices += list(map(float, row[1:5])) != list(map(float, old[1:5]))
        volumes += float(row[5]) != float(old[5])
        total += 1
        yield row
    if review:
        raise ValueError("Unmatched REST review bars")
    print(f"{symbol} compared {total} archived bars with REST. "
          f"{prices} OHLC differences, {volumes} volume differences.")
    yield from checked_candles(rest_rows(symbol, "klines", stop, midnight(cutoff)),
                               stop, midnight(cutoff))


def checked_candles(rows, first, end, step=BAR):
    expected = first
    for row in rows:
        if int(row[0]) != expected or int(row[6]) != expected + step - 1 or expected >= end:
            raise ValueError(f"Unexpected candle at {utc(expected)}")
        op, high, low, close, volume = map(float, row[1:6])
        if not (all(math.isfinite(x) for x in (op, high, low, close, volume))
                and 0 < low <= min(op, close) <= max(op, close) <= high
                and volume >= 0 and (step == MARK or volume > 0 or low == high)):
            raise ValueError(f"Invalid OHLCV at {utc(expected)}")
        yield (expected, *row[1:6])
        expected += step
    if expected != end:
        raise ValueError(f"Candle data ends early at {utc(expected)}")


def checked_funding(symbol, rows, marks, end):
    expected = FIRST_RATE[symbol]
    for row in rows:
        if not (row["symbol"] == symbol and expected < end
                and 0 <= row["fundingTime"] - expected < 1000
                and math.isfinite(float(row["fundingRate"]))):
            raise ValueError(f"Unexpected funding at {utc(expected)}")
        if expected >= USABLE_FROM:
            reported = row.get("markPrice")
            mark = marks.get(expected) if reported in ("", None) else reported
            if mark is None or not math.isfinite(float(mark)) or float(mark) <= 0:
                raise ValueError(f"Missing or invalid funding mark at {utc(expected)}")
            yield (expected, row["fundingRate"], mark, bool(reported))
        expected += INTERVAL
    if expected != end:
        raise ValueError(f"Funding data ends early at {utc(expected)}")


def encode_csv(columns, rows):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(columns)
    first = None
    count = 0
    for count, row in enumerate(rows, 1):
        if first is None:
            first = row[0]
        last = row[0]
        writer.writerow(row)
    if not count:
        raise ValueError("Empty dataset")
    payload = stream.getvalue().encode("utf-8")
    return payload, {
        "first_utc": utc(first), "last_utc": utc(last), "rows": count,
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def check_hashes(payloads, reference):
    for name, payload in payloads.items():
        if hashlib.sha256(payload).hexdigest() != reference[name]["sha256"]:
            raise ValueError(f"{name} differs from the pinned dataset. Check the cutoff, "
                             "cache and source revisions before comparing results.")


def build(symbol, cutoff):
    end = midnight(cutoff)
    bars = candles(symbol, cutoff)
    bars_csv, bar_summary = encode_csv(["open_time", "open", "high", "low", "close", "volume"], bars)
    start = midnight(date(2019, 9, 1))
    raw_marks = rest_rows(symbol, "markPriceKlines", start, end)
    marks = {r[0]: r[1] for r in checked_candles(raw_marks, FIRST_MARK, end, MARK)}
    raw_rates = list(rest_rows(symbol, "fundingRate", start, end))
    events = list(checked_funding(symbol, raw_rates, marks, end))
    rates_csv, rate_summary = encode_csv(["time", "rate", "mark"], (r[:3] for r in events))
    reported = sum(r[3] for r in events)
    return {"bars.csv": bars_csv, "funding.csv": rates_csv}, {
        "market": f"Binance USD-M {symbol} perpetual",
        "source": f"{VISION}/{symbol}/3m/ + {REST}",
        "end_exclusive_utc": utc(end),
        "bars.csv": bar_summary,
        "funding.csv": rate_summary,
        "raw_mark_bars": len(marks),
        "raw_rates": len(raw_rates),
        "rates_before_usable_marks": len(raw_rates) - len(events),
        "reported_settlement_marks": reported,
        "mark_open_estimates": len(events) - reported,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", type=date.fromisoformat, default=DEFAULT_END,
                        help="exclusive UTC date (YYYY-MM-DD)")
    parser.add_argument("--symbol", type=str.upper, choices=FIRST_BAR,
                        help="one perpetual symbol, defaults to both")
    parser.add_argument("--check", action="store_true", help="only verify local hashes offline")
    args = parser.parse_args()
    if args.check and args.end != DEFAULT_END:
        parser.error("--check requires the pinned cutoff")
    if not args.check and not date(2020, 1, 1) <= args.end <= datetime.now(timezone.utc).date():
        parser.error("Use a UTC cutoff between 2020-01-01 and today, inclusive.")
    for symbol in ([args.symbol] if args.symbol else FIRST_BAR):
        data = ROOT / "data" / symbol.lower()
        pinned = ROOT / "reports" / symbol.lower() / "data.json"
        reference = json.loads(pinned.read_text(encoding="utf-8"))
        if args.check:
            check_hashes({n: (data / n).read_bytes() for n in ("bars.csv", "funding.csv")}, reference)
            print(f"{symbol} matches both pinned CSV hashes.")
            continue
        print(f"Loading {symbol} through {args.end} exclusive", flush=True)
        payloads, report = build(symbol, args.end)
        if args.end == DEFAULT_END:
            check_hashes(payloads, reference)
        output = json.dumps(report, indent=2) + "\n"
        for name, payload in payloads.items():
            tmp = data / (name + ".tmp")
            tmp.write_bytes(payload)
            tmp.replace(data / name)
        (data / "data.json").write_text(output, encoding="utf-8")
        print(output, end="")


if __name__ == "__main__":
    main()
