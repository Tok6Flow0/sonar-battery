# SPY market data

The backtest uses [kai zhu’s SPY minute archive on Kaggle](https://www.kaggle.com/datasets/kaizhu256/spy-1min-ohlcv-over-2yr-2024-03-11-to-2026-03-13), version 3, published March 15, 2026. The sample covers March 11, 2024 through March 13, 2026. The author does not identify the original feed or its adjustment policy. Kaggle lists the license as unknown. The repository contains a downloader and [checksums](reports/spy/data.json). The input files stay local and are outside the code license.

| Coverage | Count |
| --- | ---: |
| Full regular sessions | 498 |
| Early closes | 6 |
| Source minutes | 195,480 |
| Three-minute bars | 65,160 |

## Reproduction

Run from the repository root with Python 3.11 or later and an IANA time-zone database.

```sh
python3 download_spy.py
python3 download_spy.py --check
```

The first command downloads version 3 and builds `data/spy/bars.csv`. The second verifies the CSV offline. If the public download is unavailable, use `python3 download_spy.py --archive /path/to/archive.zip` with the same Kaggle version. The downloader checks both the uncompressed `table_spy_intraday.csv` and the output against pinned SHA-256 checksums before replacing an existing output.

## Sessions and validation

The downloader checks every expected minute in timestamp order against the [NYSE Group calendar](https://ir.theice.com/press/news-details/2023/NYSE-Group-Announces-2024-2025-and-2026-Holiday-and-Early-Closings-Calendar/default.aspx), including the [January 9, 2025 closure](https://ir.theice.com/press/news-details/2024/The-New-York-Stock-Exchange-Will-Close-Markets-on-January-9-to-Honor-the-Passing-of-Former-President-Jimmy-Carter-on-National-Day-of-Mourning/default.aspx). Sessions start at 09:30 New York time and end at 16:00 or 13:00 on early-close days. The first two sessions supply 260 warm-up bars. Missing, duplicate, out-of-order or extra minutes fail validation, as do invalid price ranges and nonpositive volume.

Every group of three consecutive minutes within one session produces the first open, maximum high, minimum low, final close and sum of reported volumes. The timestamp marks the bar open in UTC Unix milliseconds. Prices and fractional volume retain the source precision. There is no adjustment, interpolation or overnight bar.

## Feed differences

A check against [Stock Analysis](https://stockanalysis.com/etf/spy/history/) and [Yahoo Finance](https://finance.yahoo.com/quote/SPY/history/) found the same 504 dates. Every session open was within two basis points of each daily reference. The median absolute difference between the last minute's close and the daily close was 0.72 basis points. The largest difference was 95.69 basis points on April 9, 2025. A final minute close can differ from an official auction price.

Reported session volume was about 65% of the daily reference volume at the median. Volume-based signals can vary by feed. Fractional volumes appear from February 23, 2026, consistent with [FINRA’s reporting change](https://www.finra.org/sites/default/files/2026-03/FEFQ1_2026.pdf#page=2). The daily comparisons were quality checks only. All simulated bars use the same minute archive.
