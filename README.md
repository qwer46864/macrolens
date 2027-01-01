# MacroLens

**An evidence-backed macro dashboard with a local AI assistant.**

Why did the score rise by **22.22 points**? What happens if the two signals behind that increase go stale?

Compare six US macro signals, inspect the calculations and export a CSV with both observation dates. The interface and questions are in Chinese. The default demo runs locally without a model or API key.

[中文说明](README_ZH.md) · [90-second walkthrough with Chinese captions](docs/MacroLens-demo.mp4) · [Evaluation notes](docs/evaluation.md) · [Release notes](docs/release-v0.1.md) · [MIT](LICENSE)

![Chinese dashboard showing a 22.22 point increase on synthetic data](docs/dashboard.png)

## Check the numbers on GitHub

Open either CSV to compare March 31 and June 30, 2025. Both use synthetic data.

| Sample CSV | Weight covered on both dates | What to look for |
| --- | ---: | --- |
| [Complete data](docs/demo-complete.csv) | 100% | In `贡献分` (points), the credit spread adds 15.87 and VIX adds 6.35. M2 rises but stays in the same scoring band, adding 0. |
| [Stale data](docs/demo-stale.csv) | 71.43% | The latest credit spread and VIX readings are from June 10. Coverage falls below 80%, so both totals and all point contributions are blank. |

## Try it locally

Use Python 3.12 in the repository root after downloading and extracting the source. Installation requires internet access. The default session uses synthetic data and local rules, with no network requests or credentials required to answer questions.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-demo.txt
python -m streamlit run app.py
```

For the **full installation** including live feeds, AgentScope, MCP and tests, run `python -m pip install -r requirements.txt` in the same environment and restart Streamlit.

Open [localhost:8501](http://127.0.0.1:8501). To use the macOS launcher after installation, double-click **启动 MacroLens.command**. The launcher uses port 8517.

1. Select **完整样例** and click **与三个月前相比，哪些指标拉高了评分？**. The credit spread adds 15.87 points and VIX adds 6.35. M2 rises without crossing a threshold and contributes zero.
2. Ask **信用利差的数据从哪来的？** to inspect the source, dates and threshold. Expand **调用与证据** to inspect the route.
3. Select **缺数样例**. Available weight drops to 71.43%. The app withholds both scores and their difference, keeping the remaining observations visible.

**Download the evidence.** Click **导出证据 CSV** to get six rows with observation dates, quality flags, levels, weights, rules, coverage and individual contributions. Unavailable values and withheld totals stay blank. The export follows the date controls, even when a typed question sets its own dates.

## Architecture

```mermaid
flowchart LR
    UI[Streamlit] -->|dates| Core[Scoring and attribution]
    UI -->|question| Router[Rules or AgentScope model]
    Router -->|validated plan| Client[AgentScope MCP client]
    Client -->|stdio| Server[Three read-only tools]
    Server --> Core
    Router -->|offline| Core
    Core --> Frozen[(Frozen SQLite snapshot)]
    Demo[Synthetic data] --> Frozen
    Feeds[FRED and Yahoo Finance] -->|explicit refresh| Cache[(Local cache)]
    Cache -->|backup| Frozen
    Core --> Check[Verify results and references]
    Check --> UI
```

The model chooses a read, comparison, evidence lookup or refusal. An explicit indicator overrides a conflicting model selection. Code resolves ISO dates and calendar offsets, validates the plan, checks the response against the frozen data and renders numeric claims. Tool or model failures leave the date-driven dashboard available. No arbitrary SQL or write actions are exposed to the model.

| Tool | Inputs | Result |
| --- | --- | --- |
| `get_snapshot` | cutoff | Score, coverage, six signals and observation dates |
| `compare_periods` | start, end | Common coverage, point attribution, exclusions and evidence IDs |
| `get_evidence` | 1–12 IDs | Source, unit, value, observation date, state and rule |

### Optional features

- **Local model** — Start Ollama with `qwen3:4b-instruct-2507-q4_K_M` available, or set `OLLAMA_MODEL`. Choose **本机 Qwen · MCP**. The model runs at the local Ollama OpenAI-compatible endpoint. The UI sends the question and previous indicator to the model. Observations stay in the application.
- **OpenAI** — Copy `.env.example` to `.env` on a fresh checkout, configure `OPENAI_API_KEY` and `OPENAI_MODEL`, then restart. Choosing this route sends questions and the previous indicator to OpenAI and may incur charges. This optional provider was not tested here.
- **Live data** — Configure `FRED_API_KEY` and choose **本地缓存 → 数据更新 → 刷新本地数据**. VIX can refresh without a FRED key. The CLI command `python -m pipeline.scheduler` refreshes once. Add `--daily` to run a separate foreground scheduler at 08:00 local time. Reload the app to read a newly written cache. No background scheduler starts in the UI.
- **Container** — Build with `docker build -t macrolens .` and run with `docker run --rm -p 127.0.0.1:8501:8501 macrolens`. This recipe targets the offline demo. Docker execution remains unverified.

### How scoring works

Each indicator has a level of 0, 1 or 2. The weighted mean level times 50 gives a **rule-based score** from 0 to 100. It has no calibrated probability interpretation. Both dates use the intersection of eligible indicators. A signal contributes its level change times 50 times its share of common weight. Under 80% coverage, no total is shown. The bounds are design choices, not validated forecasting thresholds.

[Weights and thresholds](config.py) · [Signal quality](signals/__init__.py) · [Attribution](comparison.py) · [Sources and limitations](docs/release-v0.1.md)

### Reproduce the checks

Use the full installation. The first two commands require no keys or running model.

```sh
python -m pytest -q
python -m evals.run
# Optional local model runs
python -m evals.run --ollama
python -m evals.followups
python -m evals.snapshot_baseline
```

New runs write to `evals/local/`. The reference results in `evals/reports/` stay intact. The local model route improved from **20/30 to 30/30** on a fixed development suite of 26 regular cases and four injected failures. A separate four-dialogue check passed 8/8 turns. These small, synthetic tests check application behavior. They do not establish model accuracy in general or economic predictive power. [See failure analysis and raw records](docs/evaluation.md).


## Contributing and license

[Contributing guide](CONTRIBUTING.md) · [MIT License](LICENSE)

The license covers the project code and documentation. Third-party dependencies, models and data sources retain their own terms. The demo uses generated observations.
