> Historical design for recession-dashboard. For MacroLens, use the [current guide](../../../README.md).

# Recession Dashboard — Design Spec
**Date:** 2026-05-16  
**Status:** Approved

---

## Overview

A Streamlit dashboard that monitors 7 categories of recession signals in real time, using Yahoo Finance (market data) and FRED (liquidity/macro data). Displays a top-level recession probability score plus per-indicator traffic lights and historical charts.

---

## Architecture

```
recession-dashboard/
├── app.py                    # Streamlit entry point
├── pipeline/
│   ├── __init__.py
│   ├── fetch_market.py       # Yahoo Finance: ^VIX, ^GSPC, ^TNX, ^IRX, HYG, LQD
│   ├── fetch_fred.py         # FRED: T10Y2Y, ICSA, BAMLH0A0HYM2, M2SL, WALCL, MANEMP, USSLIND, UMCSENT
│   └── scheduler.py          # APScheduler daily job at 08:00 local time
├── signals/
│   ├── __init__.py           # compute_all() → dict[str, SignalResult]
│   ├── yield_curve.py
│   ├── labor.py
│   ├── credit.py
│   ├── liquidity.py
│   ├── real_economy.py
│   ├── leading.py
│   └── equity.py
├── cache/
│   └── data.db               # SQLite — raw time series + last_updated timestamps
├── ui/
│   ├── overview.py           # Recession probability bar + 7 indicator cards
│   └── detail.py             # Expandable per-indicator chart with NBER shading
├── config.py                 # API keys, thresholds, weights
└── requirements.txt
```

---

## Data Sources

| Category | Source | Series / Ticker |
|----------|--------|-----------------|
| Yield curve | FRED | T10Y2Y (10Y-2Y spread) |
| Labor | FRED | ICSA (initial claims), UNRATE |
| Credit | FRED | BAMLH0A0HYM2 (HY spread), BAMLC0A0CM (IG spread) |
| Liquidity | FRED | M2SL, WALCL (Fed balance sheet), RRPONTSYD |
| Real economy | FRED | MANEMP (manufacturing employment), INDPRO, RSXFS |
| Leading | FRED | USSLIND (LEI), UMCSENT (consumer sentiment) |
| Equity | Yahoo Finance | ^GSPC, ^VIX |

---

## Data Flow

1. `scheduler.py` triggers daily at 08:00 via APScheduler
2. `fetch_fred.py` and `fetch_market.py` pull latest data, upsert into `cache/data.db`
3. On page load, `signals/` modules read from SQLite cache and compute signal states
4. `app.py` calls `compute_all()` and passes results to UI modules

SQLite schema per series:
```sql
CREATE TABLE series (
    name TEXT,
    date TEXT,
    value REAL,
    PRIMARY KEY (name, date)
);
CREATE TABLE metadata (
    name TEXT PRIMARY KEY,
    last_updated TEXT
);
```

---

## Signal Scoring

Each indicator returns a `SignalResult(status: int, value: float, label: str)` where status is 0/1/2.

| Indicator | 🔴 Trigger Condition | Weight |
|-----------|---------------------|--------|
| 2Y-10Y spread | Inverted > 10 weeks | 1.5× |
| Initial claims | 4-week MA YoY > +20% | 1.0× |
| HY credit spread | > 500 bps | 1.0× |
| M2 growth | YoY < −2% | 1.0× |
| Manufacturing PMI proxy | MANEMP MoM < −0.3% × 2 months | 1.0× |
| LEI (Conference Board) | YoY < −4% | 1.2× |
| VIX | > 30 for > 2 weeks | 0.8× |

🟡 warning = halfway to 🔴 threshold (configurable in `config.py`)

**Recession probability** = weighted sum / max possible weighted sum × 100%  
Thresholds: 🟢 0–30% · 🟡 30–60% · 🔴 60%+

---

## UI Layout

```
┌─────────────────────────────────────────────────────┐
│  Recession Probability                               │
│  🔴 67%  ████████████░░░░░░  Updated: 2026-05-16    │
├──────┬──────┬──────┬──────┬──────┬──────┬───────────┤
│Yield │Labor │Credit│Liqd. │Real  │Lead. │ Equity    │
│ 🔴  │  🟡  │  🔴  │  🟢  │  🟡  │  🔴  │   🟡      │
├─────────────────────────────────────────────────────┤
│ ▼ Yield Curve                                        │
│   [time series, grey NBER recession bands]           │
│   Current: −0.42%   Historical median: +1.2%         │
├─────────────────────────────────────────────────────┤
│ ▼ Labor Market  ...                                  │
└─────────────────────────────────────────────────────┘
```

- **Sidebar:** date range selector (default 5Y, options: 2Y / 5Y / 10Y / Max)
- **Each detail section:** Plotly line chart + NBER recession shading (USREC series) + current value vs historical median annotation
- Expandable/collapsible sections via `st.expander`

---

## Update & Caching

- APScheduler `BackgroundScheduler` starts with the Streamlit process
- Job runs daily at 08:00; on first run fetches 10 years of history
- Subsequent runs fetch only last 30 days and upsert
- If fetch fails, stale cache is used and a warning banner is shown in UI
- FRED API key required (free at fred.stlouisfed.org); Yahoo Finance via `yfinance` (no key needed)

---

## Error Handling

| Scenario | Behavior |
|----------|----------|
| FRED API down | Use cached data, show "⚠ Data may be stale" banner |
| Yahoo Finance rate limit | Retry with 5s backoff × 3, then use cache |
| Missing series in cache | Card shows 🔘 (no data) instead of signal |
| SQLite locked | Read-only fallback — scheduler skips write, UI reads last snapshot |

---

## Dependencies

```
streamlit
yfinance
fredapi
pandas
plotly
apscheduler
sqlalchemy
```

---

## Out of Scope

- User authentication
- Email/push alerts
- Deployment to cloud (local-only for now)
- Backtesting signal accuracy
