# Binance USD-M ETHUSDT perpetual

2020-01-01 through 2026-12-27 UTC · 1,225,440 three-minute candles · 16,645 earlier bars for warm-up

[Signals](events.csv) · [Trade ledger](trades.csv) · [Daily equity](equity.csv) · [Metrics](summary.json) · [Input checksums](data.json) · [Method](../../README.md#method)

## Breakout direction

6,787 ignition warnings and 37,890 directional fires (19,036 bullish, 18,854 bearish). The groups below overlap. Positive moves favor the indicated direction. Each move begins at the next open, excludes costs and requires an uninterrupted window with active endpoints.

| Filter | Fires | 15m sample | 15m mean (bps) | 60m sample | 60m mean (bps) | 60m favorable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All fires | 37,890 | 37,887 | −0.28 | 37,887 | −0.62 | 46.68% |
| Aligned | 34,886 | 34,883 | −0.48 | 34,883 | −0.80 | 46.56% |
| Prior ignition | 5,654 | 5,654 | −0.97 | 5,654 | −1.70 | 45.21% |
| Aligned + ignition | 5,424 | 5,424 | −1.37 | 5,424 | −2.06 | 45.22% |

## Optional trade simulation

Each run starts with 10,000 USDT and uses fixed 100 USDT positions. The first four runs change the entry filter. Remaining rows change one assumption or cost scenario for **Aligned + ignition**. Trade and equity files cover this default only.

| Run | Trades | Win rate | Net USDT | Return | Max drawdown | Profit factor | Net bps/trade |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All fires | 37,440 | 25.07% | −3,903.96 | −39.04% | −39.04% | 0.43 | −10.43 |
| Aligned | 34,564 | 24.81% | −3,639.16 | −36.39% | −36.39% | 0.42 | −10.53 |
| Prior ignition | 5,654 | 25.96% | −619.11 | −6.19% | −6.19% | 0.42 | −10.95 |
| Aligned + ignition | 5,424 | 25.83% | −606.04 | −6.06% | −6.06% | 0.41 | −11.17 |
| 20-bar support or resistance cap | 5,424 | 23.62% | −615.68 | −6.16% | −6.16% | 0.38 | −11.35 |
| 1R target | 5,424 | 26.81% | −595.58 | −5.96% | −5.96% | 0.32 | −10.98 |
| Target first on ambiguous bars | 5,424 | 27.25% | −566.90 | −5.67% | −5.67% | 0.43 | −10.45 |
| No fees, slippage or funding | 5,424 | 32.34% | −37.94 | −0.38% | −0.86% | 0.94 | −0.70 |
| Double fees and slippage | 5,424 | 18.29% | −1,174.51 | −11.75% | −11.75% | 0.20 | −21.65 |

The 20-bar rule moved the target closer on 1,142 trades. All other target levels in that run stayed at 2R.

Default fees totaled 542.38 USDT. Net funding was 0.37 USDT. Some settlement marks are [estimates](../../DATA.md). Both stop and target were reachable on 431 ambiguous bars. The default takes the stop first.

## Calendar returns for Aligned + ignition

Returns use the prior year-end equity or initial capital. Only dates in the indicated sample count.

| Year | Return |
| --- | ---: |
| 2020 | −1.05% |
| 2021 | −1.43% |
| 2022 | −0.93% |
| 2023 | −0.70% |
| 2024 | −0.85% |
| 2025 | −0.47% |
| 2026 | −0.80% |

Historical simulation only. No live or Flusso paper orders were placed.
