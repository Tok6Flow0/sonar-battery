# Sonar Battery

**[Backtest data](backtests/README.md)** · [Download results ZIP](https://github.com/Tok6Flow0/sonar-battery/releases/download/v1.1.0/backtest-data.zip) · [Monthly P&L](backtests/monthly.csv) · [All scenarios](backtests/scenarios.csv)

The default simulations contain **10,296 closed trades** across 3 separate samples. Flusso lists these as self-reported historical signals. These runs have no signed paper or live execution record.

[Flusso Community](https://flusso.stream/community?repo=Tok6Flow0%2Fsonar-battery) · [Signal rules](STRATEGY.md) · [Pine v6](sonar.pine) · [Python replay](backtest.py) · [MIT license](LICENSE)

Sonar Battery measures volatility compression on three-minute candles. It compares Bollinger width with Keltner width and tracks whether recent candle bodies and wicks favor buyers or sellers. The original [TradingView indicator](https://www.tradingview.com/script/jSoHDxka-Stealth-Umbrella-Sonar-Battery/) supplies the signals. This independent implementation adds testable entry and exit rules.

**The filtered simulation was essentially flat on SPY and lost money on both perpetuals.** Requiring a volume warning and agreement with the squeeze bias reduced turnover. The average crypto trade still lost more after filtering. Each market below has its own starting balance of 10,000 USD or USDT and fixed positions of 100 in that currency.

| Market and report | Test dates, inclusive | All fires return | Filtered trades | Filtered net | Filtered return | Max drawdown |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [SPY](reports/spy/) | 2024-03-13 to 2026-03-13 | −0.05% | 302 | +0.01 USD | +0.0001% | −0.01% |
| [BTCUSDT](reports/btcusdt/) | 2020-01-01 to 2026-12-27 | −38.09% | 4,570 | −515.42 USDT | −5.15% | −5.15% |
| [ETHUSDT](reports/ethusdt/) | 2020-01-01 to 2026-12-27 | −39.04% | 5,424 | −606.04 USDT | −6.06% | −6.06% |

On SPY, the 224 filtered signals with a complete hour left in the session averaged **+3.65 basis points** in the indicated direction before costs. The simulation could exit at a stop, target or closing bell much sooner. Doubling slippage changed SPY net P&L to **−0.87 USD**. On BTC and ETH even the replay without fees, slippage or funding lost money.

## Read the signals

- **Squeeze** means Bollinger width is below Keltner width. Store the sign of the 20-bar EMA of body and wick flow at each squeezed close.
- **Ignition** is a warning during compression. Tension must be below 0.80, rise by more than 0.02 and coincide with relative volume above 1.20. Only the first bar of each uninterrupted warning appears in the log.
- **Fire** occurs when tension crosses above 1. A close above the 20-bar mean points long, a close below points short. A matching saved bias is **Confirmed**. A different or neutral bias is **Split**. A fire can occur without ignition.

The [Reddit discussion](https://www.reddit.com/r/pinescript/comments/1xuhl08/open_sourced_sonar_battery/) describes a volume gate and suggests a three-minute chart. In the published script the volume condition gates ignition. The replay compares **All fires**, **Aligned**, **Prior ignition** and **Aligned + ignition**. The final setting is the default for simulated trades. It requires a verified volume warning in the same squeeze and a matching saved bias.

The author also suggested using support and resistance for exits. Our optional version caps the 2R target at the prior 20-bar high for longs or low for shorts, only if the level is beyond the signal candle and nearer than 2R. This changed net P&L to +0.17 USD on SPY, −513.84 USDT on BTC and −615.68 USDT on ETH. The reports also test 1R targets, target-first ordering and different trading costs.

## Flusso Community

Open [Sonar Battery](https://flusso.stream/community?repo=Tok6Flow0%2Fsonar-battery) in **Community → Prompts**. Review the [flow](flow.json) and [prompt](STRATEGY.md) before forking. The [manifest](flusso.json) declares public Binance reads and no trading permissions. Supply regular-session candles for SPY. The prompt reports signals by default and starts no schedule. Historical simulations provide no signed Flusso paper or live record.

## TradingView

Paste [sonar.pine](sonar.pine) into Pine Editor, select **Add to chart** and use standard three-minute candles. The panel shows current and saved bias, squeeze length, charge and the four most recent events in UTC. Circles mark warnings, triangles mark confirmed fires and diamonds mark split fires. A question mark denotes an unverified warning. Enable alerts and create a TradingView alert for the script's `alert()` calls if desired.

**Simulate trades** defaults to off. For Binance perpetuals use the default settings. For SPY select regular trading hours, enable **Regular hours only · flatten at session close**, set commission to 0%, slippage to one tick, first signal to March 13, 2024 and the exclusive end to March 14, 2026 UTC. Include earlier bars for warm-up.

The [Python simulator](simulation.py) produced the reports. Pine passed a local syntax check and has not been run in TradingView. Chart history, session boundaries, tick sizes, lot rounding, zero-volume bars and TradingView's broker emulator can change fills. Pine omits funding. A 100 USD position may be below the chart's minimum quantity.

## Reproduce

Use Python 3.11 or later and an IANA time-zone database. The Python code uses the standard library. The tests run offline against synthetic cases and the committed reports. Downloading the underlying public feeds needs internet access.

```sh
git clone https://github.com/Tok6Flow0/sonar-battery.git
cd sonar-battery
python3 -W error -m unittest -q
python3 download_spy.py
python3 download.py
python3 download_spy.py --check
python3 download.py --check
python3 backtest.py --market all
python3 -W error -m unittest -q
git diff --exit-code -- reports
```

To run a subset, use `--market spy`, `--market btcusdt`, `--market ethusdt` or `--market binance`. The replay verifies the required checksums before reading prices. The input files and caches stay in the ignored `data/` directory.

- [SPY data](SPY.md) covers 504 regular sessions, including six early closes. The first two sessions provide warm-up. The public archive leaves its upstream feed and license unspecified. Reported volume differs from daily consolidated totals, which can affect ignition.
- [Binance data](DATA.md) includes 2,522,366 three-minute candles from listing through December 27, 2026 UTC. Candles before 2020 provide warm-up. The documentation identifies nine price discrepancies against coarser candles, flat zero-volume bars and estimated early settlement marks.

## Method

1. [Compute signals](sonar.py) at confirmed closes after at least 200 observations. Keep SPY indicator history across sessions. No position or order carries overnight on SPY.
2. [Measure direction](backtest.py) from the next open through the fifth and twentieth subsequent closes. These 15- and 60-minute windows can overlap. Exclude interrupted windows and inactive endpoints. The direction study has no stops, targets, position limits or costs.
3. For the separate trade replay, enter one fractional position at the next consecutive open when flat. Place a stop one tick outside the signal candle and the target twice the signal-close risk away from the close. Round bracket prices to the nearest tick, ties up. A gap can trigger an immediate exit. A stop gap fills at the worse open with slippage. Targets fill at the limit. Otherwise take the stop first when both orders are reachable. Flatten after 20 bars, at the SPY close or at sample end. A halt defers timed exits to the first active open.
4. Charge Binance 0.05% per side, three ticks of adverse slippage on market and stop fills and signed funding on positions held across settlement. Use the [BTC tick change](https://www.binance.com/en/support/announcement/detail/81e6795b0bae49828cbd52479094a987) from 0.01 to 0.10 USDT on February 15, 2022 at 03:30 UTC. ETH uses 0.01 USDT. SPY uses one cent of slippage and assumes zero commission and borrow cost.
5. Measure drawdown from the running peak of equity marked at every three-minute close. Net basis points per trade divide average net P&L by position notional. Annual returns carry forward the prior year-end equity. Fractional fills, spreads, market impact and short availability may differ in practice.

Each report includes a signal log, a default trade ledger, daily equity, input checksums and machine-readable metrics. Signal times are UTC closes. Trade entries use UTC opens and exits identify the end of the fill candle, since the precise intrabar time is unknown. Bias values are +1 for long, −1 for short and 0 for neutral. A default signal may be skipped when already in a position or outside trading hours.

## Credits and license

[CodeFather82](https://www.tradingview.com/script/jSoHDxka-Stealth-Umbrella-Sonar-Battery/) published the indicator discussed by [u/Ulysses68](https://www.reddit.com/r/pinescript/comments/1xuhl08/open_sourced_sonar_battery/). The replay builds on our [session liquidity sweep simulator](https://github.com/Tok6Flow0/session-liquidity-sweep). The [MIT license](LICENSE) covers original work in this repository. Linked publications and market data retain their own terms. Historical results cannot establish future returns.
