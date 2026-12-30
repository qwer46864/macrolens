# MacroLens v0.1.0 · Compare, explain and verify

MacroLens turns the original recession dashboard into a local research assistant. It explains a change in a six-signal score, shows the observations behind it and withholds the total when there is too little common data.

## Highlights

- Run a synthetic comparison without an API key using `requirements-demo.txt`. Download six rows of evidence as CSV, including the effective dates, weights, rules and contributions.
- Ask follow-up questions in Chinese through local rules or a constrained AgentScope router. Three read-only MCP tools share the scoring code with the dashboard.
- Switch to the missing-data scenario to inspect a comparison with 71.43% coverage. Total scores and contribution fields are left blank.
- Install the full requirements for the real-data refresh, agent providers and tests. The dashboard never makes a model call on startup.

## Upgrading from recession-dashboard

Keep the existing local cache and configuration out of Git. The existing SQLite schema is supported. The previous probability label is retired and the old seven-signal scores should not be compared directly with this version. The default screen uses generated examples. Choose **本地缓存** to view cached data. To refresh every day, run `python -m pipeline.scheduler --daily` separately.

## Checks

The local release suite passed 80 tests. Both the rule-based and local Qwen routes passed the 30 fixed development cases, including two boundary cases and four simulated failures. Four additional Qwen conversations passed 8/8 turns. See the [evaluation notes](evaluation.md) for failure analysis and scope.

## License

[MIT](../LICENSE) for project code and documentation. Third-party dependencies and data have their own terms.

## Evidence and limits

- The six weighted signals are [T10Y2Y](https://fred.stlouisfed.org/series/T10Y2Y), [ICSA](https://fred.stlouisfed.org/series/ICSA), [BAMLH0A0HYM2](https://fred.stlouisfed.org/series/BAMLH0A0HYM2), [M2SL](https://fred.stlouisfed.org/series/M2SL), [MANEMP](https://fred.stlouisfed.org/series/MANEMP) and [VIX](https://finance.yahoo.com/quote/%5EVIX/). [USREC](https://fred.stlouisfed.org/series/USREC) provides historical shading only.
- [USSLIND](https://fred.stlouisfed.org/series/USSLIND) stops in February 2020. It remains in the legacy signal tests but has no active weight. M2 uses billions of dollars.
- This release uses observation dates and the values currently in the local cache. It cannot reproduce a historical publication vintage. See [FRED real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html).
- Weights, thresholds and freshness windows are illustrative. No training, calibration or predictive backtest was performed. The chat assistant is limited to these series, dates and score calculations.
- The local demo does not redistribute downloaded market data. Only generated examples, synthetic evaluation outputs and a captioned walkthrough are included.
- Tested locally on macOS with Python 3.12 and Qwen3 4B through Ollama. The Dockerfile, cloud provider and hosted CI have not been run. The app is intended for a single local user.

[Demo](MacroLens-demo.mp4) · [Evidence checks](evaluation.md) · [Chinese guide](../README_ZH.md)
