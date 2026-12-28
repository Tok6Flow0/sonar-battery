# Binance USD-M BTCUSDT perpetual

2020-01-01 through 2026-12-27 UTC · 1,225,440 three-minute candles · 54,841 earlier bars for warm-up

[Signals](events.csv) · [Trade ledger](trades.csv) · [Daily equity](equity.csv) · [Metrics](summary.json) · [Input checksums](data.json) · [Method](../../README.md#method)

## Breakout direction

5,532 ignition warnings and 36,525 directional fires (18,326 bullish, 18,199 bearish). The groups below overlap. Positive moves favor the indicated direction. Each move begins at the next open, excludes costs and requires an uninterrupted window with active endpoints.

| Filter | Fires | 15m sample | 15m mean (bps) | 60m sample | 60m mean (bps) | 60m favorable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All fires | 36,525 | 36,522 | −0.64 | 36,521 | −1.08 | 46.23% |
| Aligned | 33,449 | 33,447 | −0.67 | 33,446 | −1.14 | 46.14% |
| Prior ignition | 4,765 | 4,765 | −0.57 | 4,765 | −0.86 | 45.20% |
| Aligned + ignition | 4,571 | 4,571 | −0.68 | 4,571 | −1.27 | 45.07% |

## Optional trade simulation

Each run starts with 10,000 USDT and uses fixed 100 USDT positions. The first four runs change the entry filter. Remaining rows change one assumption or cost scenario for **Aligned + ignition**. Trade and equity files cover this default only.

| Run | Trades | Win rate | Net USDT | Return | Max drawdown | Profit factor | Net bps/trade |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All fires | 36,119 | 21.57% | −3,808.73 | −38.09% | −38.09% | 0.33 | −10.54 |
| Aligned | 33,161 | 21.45% | −3,527.56 | −35.28% | −35.28% | 0.33 | −10.64 |
| Prior ignition | 4,764 | 23.13% | −529.45 | −5.29% | −5.29% | 0.33 | −11.11 |
| Aligned + ignition | 4,570 | 22.87% | −515.42 | −5.15% | −5.15% | 0.33 | −11.28 |
| 20-bar support or resistance cap | 4,570 | 20.61% | −513.84 | −5.14% | −5.14% | 0.30 | −11.24 |
| 1R target | 4,571 | 22.73% | −516.49 | −5.16% | −5.16% | 0.22 | −11.30 |
| Target first on ambiguous bars | 4,570 | 24.16% | −482.21 | −4.82% | −4.82% | 0.35 | −10.55 |
| No fees, slippage or funding | 4,570 | 31.16% | −54.20 | −0.54% | −0.65% | 0.87 | −1.19 |
| Double fees and slippage | 4,570 | 14.55% | −976.56 | −9.77% | −9.77% | 0.14 | −21.37 |

The 20-bar rule moved the target closer on 1,036 trades. All other target levels in that run stayed at 2R.

Default fees totaled 457.01 USDT. Net funding was −0.08 USDT. Some settlement marks are [estimates](../../DATA.md). Both stop and target were reachable on 396 ambiguous bars. The default takes the stop first.

## Calendar returns for Aligned + ignition

Returns use the prior year-end equity or initial capital. Only dates in the indicated sample count.

| Year | Return |
| --- | ---: |
| 2020 | −0.88% |
| 2021 | −1.30% |
| 2022 | −1.03% |
| 2023 | −0.53% |
| 2024 | −0.53% |
| 2025 | −0.42% |
| 2026 | −0.57% |

Historical simulation only. No live or Flusso paper orders were placed.
