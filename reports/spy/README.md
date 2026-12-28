# SPY ETF, NYSE Arca regular sessions

2024-03-13 through 2026-03-13 UTC · 64,900 three-minute candles · 260 earlier bars for warm-up

[Signals](events.csv) · [Trade ledger](trades.csv) · [Daily equity](equity.csv) · [Metrics](summary.json) · [Input checksums](data.json) · [Method](../../README.md#method)

## Breakout direction

465 ignition warnings and 1,925 directional fires (1,033 bullish, 892 bearish). The groups below overlap. Positive moves favor the indicated direction. Each move begins at the next open, excludes costs and requires an uninterrupted window with active endpoints.

| Filter | Fires | 15m sample | 15m mean (bps) | 60m sample | 60m mean (bps) | 60m favorable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All fires | 1,925 | 1,815 | 0.30 | 1,582 | 1.29 | 50.95% |
| Aligned | 1,743 | 1,642 | 0.32 | 1,420 | 1.58 | 51.48% |
| Prior ignition | 348 | 313 | 0.75 | 255 | 2.94 | 52.94% |
| Aligned + ignition | 313 | 279 | 1.52 | 224 | 3.65 | 54.46% |

## Optional trade simulation

Each run starts with 10,000 USD and uses fixed 100 USD positions. The first four runs change the entry filter. Remaining rows change one assumption or cost scenario for **Aligned + ignition**. Trade and equity files cover this default only.

| Run | Trades | Win rate | Net USD | Return | Max drawdown | Profit factor | Net bps/trade |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All fires | 1,880 | 32.82% | −5.22 | −0.05% | −0.09% | 0.93 | −0.28 |
| Aligned | 1,702 | 32.43% | −6.62 | −0.07% | −0.09% | 0.90 | −0.39 |
| Prior ignition | 337 | 29.97% | −0.77 | −0.0077% | −0.02% | 0.94 | −0.23 |
| Aligned + ignition | 302 | 30.79% | 0.01 | 0.0001% | −0.01% | 1.00 | 0.0044 |
| 20-bar support or resistance cap | 302 | 36.42% | 0.17 | 0.0017% | −0.01% | 1.02 | 0.06 |
| 1R target | 302 | 47.68% | 1.69 | 0.02% | −0.0085% | 1.22 | 0.56 |
| Target first on ambiguous bars | 302 | 38.74% | 0.96 | 0.0096% | −0.01% | 1.10 | 0.32 |
| No fees, slippage or funding | 302 | 31.13% | 0.90 | 0.0090% | −0.01% | 1.09 | 0.30 |
| Double fees and slippage | 302 | 30.79% | −0.87 | −0.0087% | −0.02% | 0.92 | −0.29 |

The 20-bar rule moved the target closer on 63 trades. All other target levels in that run stayed at 2R.

The default assumes one tick of slippage, zero commission and no borrow fee. [Feed coverage](../../SPY.md) can affect volume signals. Both stop and target were reachable on 24 ambiguous bars. The default takes the stop first.

## Calendar returns for Aligned + ignition

Returns use the prior year-end equity or initial capital. Only dates in the indicated sample count.

| Year | Return |
| --- | ---: |
| 2024 | 0.0001% |
| 2025 | −0.0006% |
| 2026 | 0.0006% |

Historical simulation only. No live or Flusso paper orders were placed.
