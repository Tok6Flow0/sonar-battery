# Sonar Battery · Historical backtest data

[Download results ZIP](https://github.com/Tok6Flow0/sonar-battery/releases/download/v1.1.0/backtest-data.zip) · [Monthly P&L](monthly.csv) · [Scenario comparison](scenarios.csv) · [Checksums](SHA256SUMS) · [Method](../README.md)

These files describe hypothetical trades selected by the replay. They include losses and flat outcomes. Each row corresponds to a filled entry with a simulated exit. Signals skipped by position limits or a session boundary do not count. The Flusso Community entries use the self-reported **Signals** category. No order was sent to an exchange or a Flusso paper account.

| Historical simulation | Profile | Closed trades | Outcomes | Original ledger |
| --- | --- | ---: | --- | --- |
| Binance BTCUSDT | Aligned + ignition | 4,570 | [CSV](binance-btcusdt.csv) | [Ledger](../reports/btcusdt/trades.csv) |
| Binance ETHUSDT | Aligned + ignition | 5,424 | [CSV](binance-ethusdt.csv) | [Ledger](../reports/ethusdt/trades.csv) |
| SPY | Aligned + ignition | 302 | [CSV](spy.csv) | [Ledger](../reports/spy/trades.csv) |

Fees are explicit execution costs. Simulated fill prices already reflect the slippage assumptions. Positive funding is a credit and negative funding a debit. The entry filter requires alignment and verified ignition. USD applies to SPY, USDT to both perpetuals. SPY assumes zero commission and funding. Each run begins with 10,000 in the quote currency.

## How to read the files

- **Outcome files.** Follow `source_row` to the original ledger in the table, counting the first data row as 1. Times are UTC. The exit timestamp marks the end of the fill candle. Each row includes direction, reason, explicit costs, signed funding, net P&L and cumulative closed P&L in the stated currency. Rows follow the ledger's exit order. Cumulative values exclude open positions.
- **[Monthly results](monthly.csv).** A close belongs to the UTC month of the exit candle, so a candle ending at midnight belongs to the preceding day. Counts, closed P&L, costs and funding apply to trades closed in that month. Marked changes instead use the original daily series and include open positions where applicable. They can differ from closed P&L. Zero-trade months remain visible. First and last dates show actual coverage.
- **[Scenarios](scenarios.csv).** Each row represents a separate run. The market key identifies its default outcome file. The scenario column identifies the rules or evaluation window. Full configurations and precise dates are in the corresponding report's `summary.json`. Empty fields indicate unavailable or inapplicable measurements. Do not combine overlapping tests into one return.
- **Precision.** The ledger carries the simulator's exported precision. Summing its rounded rows can differ from an unrounded simulation by a few millionths of a currency unit. The exporter requires totals to agree within 0.00001.

## Verify without downloading market data

From a source checkout, use Python 3.11 or later. The first command rebuilds the tables in memory from the original reports, reconciles each leg and ending balance, and checks the committed files. The second runs the tests.

```sh
python3 export_backtests.py
python3 -W error -m unittest -q
```

The release ZIP contains this source, the original reports and the exports. The adjacent `backtest-data.zip.sha256` covers the ZIP. Inside it, `shasum -a 256 -c backtests/SHA256SUMS` verifies the research files. The digests identify exact bytes. They provide no Flusso attestation.

For a full price replay, follow the [repository instructions](../README.md), then rerun the checks. Use `python3 export_backtests.py --write` only to regenerate outputs after reviewing input changes. The release contains no raw quote archives or private account data.

## Sources

[Binance and Binance Vision](../DATA.md) · [SPY](../SPY.md)

Credit to Binance and Binance Vision where used. The code license does not relicense third-party data. For derivatives of Binance data, follow the applicable [API terms](https://www.binance.com/en/about-legal/terms-market-data), [Vision terms](https://github.com/binance/binance-public-data/blob/master/FAQ.md) and [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). No endorsement is implied.
