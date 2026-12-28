"""Fetch and verify the fixed SPY minute archive, then build 3-minute regular-session bars."""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "spy"
REFERENCE = ROOT / "reports" / "spy" / "data.json"
DATASET = "kaizhu256/spy-1min-ohlcv-over-2yr-2024-03-11-to-2026-03-13"
URL = f"https://www.kaggle.com/api/v1/datasets/download/{DATASET}?datasetVersionNumber=3"
MEMBER = "table_spy_intraday.csv"
NEW_YORK = ZoneInfo("America/New_York")
FIRST = date(2024, 3, 11)
LAST = date(2026, 3, 13)

# NYSE Group cash equities calendar for this sample only. See SPY.md for the
# special closure on 2025-01-09 and the exchange's early-close announcements.
CLOSED = set("""
20240329 20240527 20240619 20240704 20240902 20241128 20241225
20250101 20250109 20250120 20250217 20250418 20250526 20250619 20250704 20250901 20251127 20251225
20260101 20260119 20260216
""".split())
EARLY = set("20240703 20241129 20241224 20250703 20251128 20251224".split())


def sessions():
    day = FIRST
    while day <= LAST:
        key = day.strftime("%Y%m%d")
        if day.weekday() < 5 and key not in CLOSED:
            opening = datetime.combine(day, time(9, 30), NEW_YORK).astimezone(timezone.utc)
            yield key, opening, (210 if key in EARLY else 390)
        day += timedelta(days=1)


def prices(record):
    o, h, low, c, v = (Decimal(record[k]) for k in ("popn", "phgh", "plow", "pcls", "pvol"))
    if not all(x.is_finite() for x in (o, h, low, c, v)) or not (
        0 < low <= min(o, c) <= max(o, c) <= h and v > 0
    ):
        raise ValueError(f"invalid SPY OHLCV at {record['iminu']}")
    return o, h, low, c, v


def bars(records, calendar):
    """Require every minute in the session exactly once, in timestamp order."""
    source = iter(records)
    for day, opening, count in calendar:
        if count % 3:
            raise ValueError("incomplete 3-minute interval in session calendar")
        for start in range(0, count, 3):
            block = []
            for offset in range(start, start + 3):
                record = next(source, None)
                stamp = (opening + timedelta(minutes=offset)).strftime("%Y%m%d%H%M%S")
                if (record is None or record["iminu"] != stamp or record["idte"] != day
                        or record["itick"] != str(offset + 1)):
                    raise ValueError(f"expected SPY session minute {stamp} UTC")
                block.append(prices(record))
            opens, highs, lows, closes, volumes = zip(*block)
            values = (opens[0], max(highs), min(lows), closes[-1], sum(volumes))
            timestamp = int(opening.timestamp()) * 1000 + start * 60_000
            yield (timestamp, *(format(n.normalize(), "f") for n in values))
    if next(source, None) is not None:
        raise ValueError("extra SPY rows after the final session")


def encode(raw):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["open_time", "open", "high", "low", "close", "volume"])
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    writer.writerows(bars(reader, sessions()))
    return stream.getvalue().encode("utf-8")


def extract(payload):
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if archive.getinfo(MEMBER).file_size > 20_000_000:
            raise ValueError("unexpected SPY member size")
        return archive.read(MEMBER)


def verify(payload, expected, label):
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError(f"SPY {label} differs from the pinned sample. Check the dataset version.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="verify the local bars offline")
    mode.add_argument("--archive", type=Path, help="use a local copy of the version 3 ZIP")
    args = parser.parse_args()
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    output = DATA / "bars.csv"
    if args.check:
        payload = output.read_bytes()
    else:
        if args.archive:
            zipped = args.archive.read_bytes()
        else:
            with urlopen(URL, timeout=90) as response:
                zipped = response.read(20_000_000)
        raw = extract(zipped)
        verify(raw, reference["source_csv_sha256"], "source CSV")
        payload = encode(raw)
    verify(payload, reference["bars.csv"]["sha256"], "3-minute CSV")
    if not args.check:
        DATA.mkdir(exist_ok=True, parents=True)
        temp = output.with_suffix(".tmp")
        temp.write_bytes(payload)
        temp.replace(output)
    print("SPY 3-minute bars match the pinned sample.")


if __name__ == "__main__":
    main()
