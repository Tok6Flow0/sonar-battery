"""Optional hypothetical orders. No exchange connection or live account access."""

from collections import Counter
from dataclasses import dataclass

from sonar import BAR, DAY, FUNDING, UNIT

CAPITAL = 10000.0
NOTIONAL = 100.0
BTC_CHANGE = 1_644_895_800_000  # 2022-02-15 03:30 UTC


def step(market, t):
    """Tick in millionths of a quote unit."""
    if market in ("spy", "ethusdt") or (market == "btcusdt" and t < BTC_CHANGE):
        return UNIT // 100
    if market == "btcusdt":
        return UNIT // 10
    raise ValueError("Unknown instrument")


@dataclass(frozen=True, slots=True)
class Model:
    reward: int = 2
    cap: int = 20
    fee: float = 0.0005
    slippage: int = 3
    funding: bool = True
    target_first: bool = False
    cap_at_range: bool = False


@dataclass(slots=True)
class Position:
    signal: int
    side: int
    fill: int
    stop: int
    target: int
    qty: float
    fee: float
    funding: float = 0.0
    capped: bool = False

    def pnl(self, price):
        return self.qty * self.side * (price - self.fill) / UNIT

    def execution(self, b, age, slip, model, final=False):
        if not b.volume:
            return None
        d = self.side
        if age > model.cap:
            return "deferred_time", b.open - d * slip
        if d * (b.open - self.stop) <= 0:
            return "gap_stop", b.open - d * slip
        if d * (b.open - self.target) >= 0:
            return "gap_target", self.target
        stop = b.low <= self.stop if d == 1 else b.high >= self.stop
        limit = b.high >= self.target if d == 1 else b.low <= self.target
        if stop and limit:
            if model.target_first:
                return "both_target", self.target
            return "both_stop", self.stop - d * slip
        if stop:
            return "stop", self.stop - d * slip
        if limit:
            return "target", self.target
        if age == model.cap or final:
            return "time" if age == model.cap else "end", b.close - d * slip
        return None


@dataclass(frozen=True, slots=True)
class Trade:
    position: Position
    last: int
    exit: int
    exit_fee: float
    reason: str

    @property
    def net(self):
        p = self.position
        return p.pnl(self.exit) + p.funding - p.fee - self.exit_fee


@dataclass(slots=True)
class Replay:
    trades: list[Trade]
    equity: list[float]
    skipped: Counter
    first: int


def on_grid(value, tick):
    return (value + tick // 2) // tick * tick


def enter(index, d, signal, opening, tick, model, fill_tick=None):
    # Set the bracket at signal time, before observing the size of any opening gap.
    stop = on_grid((signal.low if d == 1 else signal.high) - d * tick, tick)
    distance = d * (signal.close - stop)
    limit = on_grid(signal.close + d * distance * model.reward, tick)
    fill = opening + d * model.slippage * (fill_tick or tick)
    if distance <= 0 or d * (limit - signal.close) <= 0 or min(stop, limit, fill) <= 0:
        return None
    return Position(index, d, fill, stop, limit, NOTIONAL * UNIT / fill, NOTIONAL * model.fee)


def cap_target(position, bars, tick):
    """Cap a 2R target only at an untouched prior 20-bar high or low."""
    i, d = position.signal, position.side
    if i < 20:
        return
    prior = bars[i - 20:i]
    level = max(b.high for b in prior) if d == 1 else min(b.low for b in prior)
    level = on_grid(level, tick)
    edge = bars[i].high if d == 1 else bars[i].low
    if d * (level - edge) > 0 and d * (position.target - level) > 0:
        position.target = level
        position.capped = True


def baseline(market):
    return Model(fee=0, slippage=1, funding=False) if market == "spy" else Model()


def simulate(bars, sides, funding, market, first, model=None):
    """Apply funding before opening fills. A trade can't use the range of its signal bar."""
    model = model or baseline(market)
    regular = market == "spy"
    if not 0 <= first < len(bars) or model.cap < 1 or model.reward < 1:
        raise ValueError("Invalid replay parameters")
    cash = CAPITAL
    trades, equity = [], []
    skipped = Counter()
    p = None
    for i in range(first, len(bars)):
        b = bars[i]
        final = i == len(bars) - 1
        bell = regular and (final or bars[i + 1].t // DAY != b.t // DAY)
        if i > first and b.t != bars[i - 1].t + BAR:
            if not regular or b.t // DAY <= bars[i - 1].t // DAY or p:
                raise ValueError("Unexplained gap or overnight position")
        if model.funding and b.t % FUNDING == 0:
            rate, mark = funding[b.t]
            if p:
                payment = -p.side * p.qty * rate * mark
                cash += payment
                p.funding += payment
        tick = step(market, b.t)
        d = sides.get(i - 1) if i > first else None
        if d is not None:
            if d not in (1, -1):
                raise ValueError("A directional signal is required")
            if bars[i - 1].t + BAR != b.t:
                skipped["session"] += 1
            elif p:
                skipped["occupied"] += 1
            elif not b.volume:
                skipped["no_volume"] += 1
            elif cash < NOTIONAL * (1 + model.fee):
                skipped["capital"] += 1
            else:
                signal_tick = step(market, bars[i - 1].t)
                p = enter(i - 1, d, bars[i - 1], b.open, signal_tick, model, tick)
                if p:
                    if model.cap_at_range:
                        cap_target(p, bars, signal_tick)
                    cash -= p.fee
                else:
                    skipped["bracket"] += 1
        if p:
            execution = p.execution(b, i - p.signal, tick * model.slippage, model, final or bell)
            if execution:
                reason, price = execution
                if bell and reason == "end":
                    reason = "session"
                if price <= 0:
                    raise ValueError("Nonpositive exit")
                fee = p.qty * price / UNIT * model.fee
                cash += p.pnl(price) - fee
                trades.append(Trade(p, i, price, fee, reason))
                p = None
        equity.append(cash + (p.pnl(b.close) if p else 0))
    if len(bars) - 1 in sides:
        skipped["cutoff"] += 1
    if p:
        raise ValueError("Cannot flatten on an inactive final candle")
    if len(trades) + skipped.total() != sum(first <= i < len(bars) for i in sides):
        raise ArithmeticError("Unaccounted entry signal")
    if abs(cash - CAPITAL - sum(t.net for t in trades)) > 1e-7:
        raise ArithmeticError("Cash and trade ledger disagree")
    return Replay(trades, equity, skipped, first)
