"""Three-minute Sonar Battery events on the pinned input series."""

import csv
import hashlib
import json
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from math import isfinite, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BAR = 180_000
DAY = 480 * BAR
FUNDING = DAY // 3
UNIT = 1_000_000  # integer millionths preserve small fractions in the SPY feed
STARTS = {"spy": "2024-03-13", "btcusdt": "2020-01-01", "ethusdt": "2020-01-01"}
PROFILES = ("All fires", "Aligned", "Prior ignition", "Aligned + ignition")
DEFAULT = PROFILES[-1]


def iso(t):
    return datetime.fromtimestamp(t // 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def midnight(date):
    return int(datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()) * 1000


def price(text):
    value = Decimal(text) * UNIT
    if not value.is_finite() or value <= 0 or value != int(value):
        raise ValueError("Prices must be positive with at most six fractional digits")
    return int(value)


@dataclass(frozen=True, slots=True)
class Bar:
    t: int
    open: int
    high: int
    low: int
    close: int
    volume: float = 1


def check_bar(b, previous=None, regular=False):
    if b.t % BAR or (previous and b.t != previous.t + BAR
                     and not (regular and b.t // DAY > previous.t // DAY)):
        raise ValueError(f"Missing, duplicate or off-grid bar at {iso(b.t)}")
    if not (0 < b.low <= b.open <= b.high and b.low <= b.close <= b.high
            and isfinite(b.volume) and b.volume >= 0 and (b.volume or b.high == b.low)):
        raise ValueError(f"Invalid candle at {iso(b.t)}")


def load(market):
    """The published hashes also bind the SPY calendar and the replay boundaries."""
    folder = ROOT / "data" / market
    source = json.loads((ROOT / "reports" / market / "data.json").read_text())
    regular = market == "spy"
    for name in (("bars.csv",) if regular else ("bars.csv", "funding.csv")):
        with (folder / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != source[name]["sha256"]:
                raise ValueError(f"Unexpected data in {market}/{name}. Check source and dates.")
    bars = []
    start = midnight(STARTS[market])
    first = 0
    with (folder / "bars.csv").open(newline="") as f:
        rows = csv.reader(f)
        next(rows)
        for t, o, h, low, c, vol in rows:
            b = Bar(int(t), price(o), price(h), price(low), price(c), float(vol))
            check_bar(b, bars[-1] if bars else None, regular)
            bars.append(b)
            first += b.t < start
    if first < 200 or first >= len(bars) or bars[first].t // DAY != start // DAY:
        raise ValueError("Missing test history or warm-up")
    funding = {}
    if not regular:
        with (folder / "funding.csv").open(newline="") as f:
            for row in csv.DictReader(f):
                t = int(row["time"])
                if t >= start:
                    rate, mark = float(row["rate"]), float(row["mark"])
                    if t in funding or not isfinite(rate) or not (0 < mark < float("inf")):
                        raise ValueError(f"Invalid funding at {iso(t)}")
                    funding[t] = rate, mark
        if funding.keys() != set(range(start, bars[-1].t + BAR, FUNDING)):
            raise ValueError("Missing funding or unexpected settlement")
    return bars, funding, first


@dataclass(frozen=True, slots=True)
class Event:
    side: int  # zero for an ignition warning, +1 for a bull fire, -1 for a bear fire
    tension: float
    relative: float | None
    current: int
    saved: int | None
    length: int
    seen: bool
    verified: bool

    @property
    def aligned(self):
        return self.side != 0 and self.side == self.saved

    @property
    def charge(self):
        return min(100.0, max(0.0, 200 * (1 - self.tension)))

    def selected(self, profile):
        if profile not in PROFILES:
            raise ValueError("Unknown profile")
        return (self.side != 0
                and (profile not in ("Aligned", DEFAULT) or self.aligned)
                and (profile not in ("Prior ignition", DEFAULT) or self.verified))


@dataclass(slots=True)
class Battery:
    previous: float | None = None
    saved: int | None = None
    length: int = 0
    active: bool = False
    seen: bool = False
    verified: bool = False

    def update(self, tension, relative, bias, side):
        """Consume one close. 'side' is its sign relative to the current basis."""
        prev = self.previous
        inside = tension < 1
        if inside:
            if prev is None or prev >= 1:
                self.length = 0
                self.seen = self.verified = False
            self.length += 1
            self.saved = bias
        ignition = (tension < 0.8 and prev is not None and tension - prev > 0.02
                    and (relative is None or relative > 1.2))
        warning = ignition and not self.active
        self.seen |= ignition
        self.verified |= ignition and relative is not None
        self.previous = tension
        self.active = ignition
        cross = prev is not None and prev <= 1 < tension
        event = None
        if warning or (cross and side):
            event = Event(side if cross else 0, tension, relative, bias, self.saved,
                          self.length, self.seen, self.verified)
        if cross:
            self.seen = self.verified = False
        return event


def sign(value):
    return (value > 0) - (value < 0)


def detect(bars):
    """Single causal pass. Keep the rising edge of ignition and each directional fire."""
    state = Battery()
    closes, volumes = deque(), deque(maxlen=20)
    total = squares = atr = 0
    events = {}
    for i, b in enumerate(bars):
        c = b.close
        wick = (min(b.open, c) - b.low) - (b.high - max(b.open, c))
        flow = c - b.open + 0.5 * wick
        pressure = flow if i == 0 else (2 * flow + 19 * pressure) / 21
        previous = bars[i - 1].close if i else c
        tr = max(b.high, previous) - min(b.low, previous)
        if i < 14:
            atr += tr
            if i == 13:
                atr /= 14
        else:
            atr = (13 * atr + tr) / 14
        if len(closes) == 20:
            old = closes.popleft()
            total -= old
            squares -= old * old
        closes.append(c)
        volumes.append(b.volume)
        total += c
        squares += c * c
        if i < 19:
            continue
        # Exact integer variance numerator prevents cancellation on nearly flat bars.
        stdev = sqrt(20 * squares - total * total) / 20
        tension = 4 * stdev / (3 * atr) if atr else 1.0
        volume = sum(volumes)
        relative = b.volume * 20 / volume if volume else None
        event = state.update(tension, relative, sign(pressure), sign(20 * c - total))
        if i >= 199 and event:
            events[i] = event
    return events
