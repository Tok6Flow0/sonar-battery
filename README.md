# Sonar Battery

[Flusso Community](https://flusso.stream/community?repo=Tok6Flow0%2Fsonar-battery) · [Signal rules](STRATEGY.md) · [Flow chart](flow.json) · [MIT license](LICENSE)

A free three-minute volatility indicator for SPY and BTCUSDT or ETHUSDT perpetuals. Compare Bollinger and Keltner widths to detect compression. Track the direction of candle body and wick flow, then compare the last squeeze bias with the breakout.

**Ignition** is an early warning when tension and relative volume expand. **Fire** is the crossover above a tension of one. Fire can occur without an ignition. A breakout that agrees with the saved squeeze bias is Confirmed. Otherwise it is Split.

## Flusso Community

Open [Sonar Battery](https://flusso.stream/community?repo=Tok6Flow0%2Fsonar-battery) under **Community → Prompts** and review the flow before forking the prompt. The prompt reports signals by default. It requests no trading permissions, sends no external alerts and starts no schedule. SPY requires a supplied regular-session series.

## Credits

An independent implementation of [CodeFather82's indicator](https://www.tradingview.com/script/jSoHDxka-Stealth-Umbrella-Sonar-Battery/) discussed by [u/Ulysses68 on Reddit](https://www.reddit.com/r/pinescript/comments/1xuhl08/open_sourced_sonar_battery/). The optional entry filter and trade simulation are research additions. Historical results cannot establish future returns. The MIT license covers original work in this repository. The linked publications and market data retain their own terms.
