# Binance perpetual market data

The [BTCUSDT](reports/btcusdt/data.json) and [ETHUSDT](reports/ethusdt/data.json) manifests pin the CSV hashes, row counts and coverage for the published run. The downloader uses Python 3.11 or newer and the [Binance USDⓈ-M Futures public API](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data). It requires no credentials or third-party packages. Access depends on local availability.

```sh
python3 download.py
python3 download.py --check
```

The first command downloads both markets, verifies the [Binance Vision monthly archive](https://github.com/binance/binance-public-data) checksums and checks the pinned CSV hashes before writing each pair of files. The second checks local files offline. Append `--symbol BTCUSDT` or `--symbol ETHUSDT` to work with one market.

CSV files, the local summary and cached responses stay in `data/btcusdt/` and `data/ethusdt/`. The downloader limits REST requests to four per second and reuses cached pages after interruptions. To repeat a fresh download, move each market's `cache/` directory aside first.

## Coverage and units

All times are UTC. Both samples end just before 2026-12-28 00:00. The last candle opened at 23:57 on December 27. The funding event at midnight on December 28 falls outside the sample.

| Market | First 3m candle | Candles | First funding rate | Raw rates | Usable events |
| --- | --- | ---: | --- | ---: | ---: |
| BTCUSDT | 2019-09-08 17:57 | 1,280,281 | 2019-09-10 08:00 | 7,997 | 7,684 |
| ETHUSDT | 2019-11-27 07:45 | 1,242,085 | 2019-11-27 08:00 | 7,763 | 7,684 |

- `bars.csv` contains the open time in Unix milliseconds, open, high, low, close in USDT per base coin, and volume in BTC or ETH. The first day is partial.
- `funding.csv` contains the scheduled time in Unix milliseconds, signed rate as a fraction and funding mark in USDT per base coin. A positive rate costs a long position. Binance recorded delays up to 47 ms in this sample. The downloader accepts only timestamps within the first second of each scheduled eight-hour interval.
- Each market has 15,370 four-hour mark candles starting on 2019-12-23 at 08:00. The first contains only 117 observations. The earliest 313 BTC rates and 79 ETH rates lack a reliable boundary mark, so they remain in the raw cache. Use candles before 2019-12-23 16:00 for indicator history only.
- For each market, 3,461 events have a reported settlement mark starting on 2023-10-31 at 08:00. For the 4,223 earlier usable events, the opening mark of the four-hour candle at the funding boundary estimates the settlement mark. Funding amounts for that period are approximate.

## Sources and validation

The downloader rejects missing, duplicate or misaligned timestamps and invalid prices. It retains 152 BTC and 127 ETH flat candles published with zero volume, including 54 per market after 2019. No synthetic candles or forward-filled rates are added.

- The pinned sample uses 166 checksum-verified three-minute archives covering January 2020 through November 2026. The public REST API supplies the earlier candles, December 2026, funding and marks.
- During preparation, we aggregated each five consecutive archive candles and compared those bars to Binance's native 15-minute REST candles. This covered 242,496 intervals per market. We flagged every UTC date with any price or volume difference or any zero-volume archive candle in either market.
- For the 15 dates listed in `REVIEW_DAYS` in [download.py](download.py), the downloader compares all 7,200 archived bars per market with the native three-minute REST data and uses the REST bars for the full days in both markets. The published run found differences in OHLC prices for 72 BTC and 43 ETH bars, and in volume for 75 BTC and 45 ETH bars. The same dates apply to every strategy setting.

After these replacements, the three-minute series and the native 15-minute series still disagreed on five BTC and four ETH intervals by price and six intervals per market by volume. Price discrepancies occurred on 2022-05-01, 2023-11-10, 2024-10-28 and 2025-08-29 across the two markets. The replay keeps three-minute prices. Fills near those intervals are uncertain.

For separate experiments, `python3 download.py --end YYYY-MM-DD` replaces the local CSVs through the day before that UTC date. Only the published cutoff has pinned hashes. Run `python3 download.py` to restore the published sample. If the exchange revises historical data, investigate a hash mismatch before comparing results.
