> Historical design for recession-dashboard. For MacroLens, use the [current guide](../../../README.md).

# Recession Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Streamlit dashboard monitoring 7 recession signal categories with daily auto-refresh, traffic-light scoring, and NBER-shaded historical charts.

**Architecture:** APScheduler pipeline fetches FRED + Yahoo Finance data daily into SQLite cache. Signal modules read cache and compute 0/1/2 status. Streamlit renders overview scorecard + expandable per-indicator Plotly charts.

**Tech Stack:** Python 3.10+, Streamlit, yfinance, fredapi, pandas, plotly, apscheduler, sqlite3 (stdlib), pytest, python-dotenv

---

## File Map

| File | Responsibility |
|------|---------------|
| `config.py` | API keys, thresholds, weights, paths |
| `cache/db.py` | SQLite init, upsert, read, metadata |
| `pipeline/fetch_fred.py` | Fetch FRED series via fredapi |
| `pipeline/fetch_market.py` | Fetch Yahoo Finance tickers via yfinance |
| `pipeline/scheduler.py` | APScheduler daily job + run_pipeline() |
| `signals/base.py` | SignalResult dataclass |
| `signals/yield_curve.py` | T10Y2Y inversion streak → status 0/1/2 |
| `signals/labor.py` | ICSA 4-week MA YoY → status |
| `signals/credit.py` | BAMLH0A0HYM2 level → status |
| `signals/liquidity.py` | M2SL YoY → status |
| `signals/real_economy.py` | MANEMP MoM → status |
| `signals/leading.py` | USSLIND YoY → status |
| `signals/equity.py` | ^VIX streak → status |
| `signals/__init__.py` | compute_all() + recession_probability() |
| `ui/overview.py` | Probability bar + 7 metric cards |
| `ui/detail.py` | Expandable Plotly charts with NBER shading |
| `app.py` | Streamlit entry point, wires everything |

---

### Task 1: Project scaffold & config

**Files:** `requirements.txt`, `.env.example`, `pytest.ini`, `config.py`, `cache/__init__.py`, `pipeline/__init__.py`, `ui/__init__.py`, `tests/__init__.py`

- [ ] **Step 1: Create requirements.txt**

```
streamlit>=1.35
yfinance>=0.2.40
fredapi>=0.5.1
pandas>=2.2
plotly>=5.22
apscheduler>=3.10
pytest>=8.0
pytest-mock>=3.14
python-dotenv>=1.0
```

- [ ] **Step 2: Create .env.example**

```
FRED_API_KEY=your_key_here
```

- [ ] **Step 3: Create pytest.ini**

```ini
[pytest]
testpaths = tests
```

- [ ] **Step 4: Create config.py**

```python
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).parent
DB_PATH = ROOT_DIR / "cache" / "data.db"
FRED_API_KEY: str = os.environ.get("FRED_API_KEY", "")
LOOKBACK_YEARS = 10
INCREMENTAL_DAYS = 30
UPDATE_HOUR = 8

FRED_SERIES = [
    "T10Y2Y", "ICSA", "UNRATE",
    "BAMLH0A0HYM2", "BAMLC0A0CM",
    "M2SL", "WALCL", "RRPONTSYD",
    "MANEMP", "INDPRO", "RSXFS",
    "USSLIND", "UMCSENT",
    "USREC",
]

YF_TICKERS = ["^GSPC", "^VIX"]

WEIGHTS = {
    "yield_curve":  1.5,
    "labor":        1.0,
    "credit":       1.0,
    "liquidity":    1.0,
    "real_economy": 1.0,
    "leading":      1.2,
    "equity":       0.8,
}

# All thresholds in native series units
THRESHOLDS = {
    "yield_curve":  {"red_weeks": 10,   "yellow_weeks": 2},
    "labor":        {"red_yoy": 20.0,   "yellow_yoy": 10.0},   # % YoY in 4w MA
    "credit":       {"red": 5.0,        "yellow": 3.5},         # % (5.0 = 500 bps)
    "liquidity":    {"red_yoy": -2.0,   "yellow_yoy": 0.0},    # % M2 YoY
    "real_economy": {"red_mom": -0.3,   "yellow_mom": 0.0},    # % MANEMP MoM
    "leading":      {"red_yoy": -4.0,   "yellow_yoy": -1.0},   # % LEI YoY
    "equity":       {"red_vix": 30.0,   "yellow_vix": 25.0, "red_weeks": 2},
}

RECESSION_PROB_YELLOW = 30.0
RECESSION_PROB_RED    = 60.0
```

- [ ] **Step 5: Create empty __init__ files**

```bash
touch cache/__init__.py pipeline/__init__.py ui/__init__.py tests/__init__.py
```

- [ ] **Step 6: Install dependencies**

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Expected: all packages install without error.

- [ ] **Step 7: Commit**

```bash
git add requirements.txt .env.example pytest.ini config.py cache/__init__.py pipeline/__init__.py ui/__init__.py tests/__init__.py
git commit -m "feat: project scaffold and config"
```

---

### Task 2: Cache layer

**Files:** `cache/db.py`, `tests/test_cache.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_cache.py
import sqlite3
import pandas as pd
import pytest
from cache.db import init_db, upsert_series, read_series, get_last_updated


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.db"
    init_db(path)
    return path


def test_init_creates_tables(db):
    conn = sqlite3.connect(db)
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    conn.close()
    assert "series" in tables
    assert "metadata" in tables


def test_upsert_and_read(db):
    s = pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]),
        name="T",
    )
    upsert_series(db, "T", s)
    result = read_series(db, "T")
    assert len(result) == 3
    assert float(result.iloc[-1]) == 3.0


def test_read_missing_returns_empty(db):
    assert read_series(db, "MISSING").empty


def test_upsert_idempotent(db):
    s = pd.Series([1.0], index=pd.to_datetime(["2024-01-01"]), name="T")
    upsert_series(db, "T", s)
    upsert_series(db, "T", s)
    assert len(read_series(db, "T")) == 1


def test_get_last_updated_none_when_missing(db):
    assert get_last_updated(db, "X") is None


def test_get_last_updated_iso_string(db):
    s = pd.Series([1.0], index=pd.to_datetime(["2024-01-01"]), name="T")
    upsert_series(db, "T", s)
    ts = get_last_updated(db, "T")
    assert ts is not None and "T" in ts


def test_read_with_start_date(db):
    s = pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.to_datetime(["2024-01-01", "2024-02-01", "2024-03-01"]),
        name="X",
    )
    upsert_series(db, "X", s)
    result = read_series(db, "X", start_date="2024-02-01")
    assert len(result) == 2
    assert float(result.iloc[0]) == 2.0
```

- [ ] **Step 2: Run — expect ModuleNotFoundError**

```bash
pytest tests/test_cache.py -v
```

- [ ] **Step 3: Implement cache/db.py**

```python
# cache/db.py
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd


def init_db(db_path: Path) -> None:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS series (
            name  TEXT,
            date  TEXT,
            value REAL,
            PRIMARY KEY (name, date)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS metadata (
            name         TEXT PRIMARY KEY,
            last_updated TEXT
        )
    """)
    conn.commit()
    conn.close()


def upsert_series(db_path: Path, name: str, s: pd.Series) -> None:
    rows = [
        (name, idx.strftime("%Y-%m-%d"), float(val))
        for idx, val in s.items()
        if not pd.isna(val)
    ]
    conn = sqlite3.connect(str(db_path))
    conn.executemany(
        "INSERT OR REPLACE INTO series (name, date, value) VALUES (?, ?, ?)",
        rows,
    )
    conn.execute(
        "INSERT OR REPLACE INTO metadata (name, last_updated) VALUES (?, ?)",
        (name, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()


def read_series(db_path: Path, name: str, start_date: Optional[str] = None) -> pd.Series:
    conn = sqlite3.connect(str(db_path))
    if start_date:
        rows = conn.execute(
            "SELECT date, value FROM series WHERE name=? AND date>=? ORDER BY date",
            (name, start_date),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT date, value FROM series WHERE name=? ORDER BY date",
            (name,),
        ).fetchall()
    conn.close()
    if not rows:
        return pd.Series(dtype=float, name=name)
    dates, values = zip(*rows)
    return pd.Series(list(values), index=pd.to_datetime(list(dates)), name=name)


def get_last_updated(db_path: Path, name: str) -> Optional[str]:
    conn = sqlite3.connect(str(db_path))
    row = conn.execute(
        "SELECT last_updated FROM metadata WHERE name=?", (name,)
    ).fetchone()
    conn.close()
    return row[0] if row else None
```

- [ ] **Step 4: Run — expect 7 PASSED**

```bash
pytest tests/test_cache.py -v
```

- [ ] **Step 5: Commit**

```bash
git add cache/db.py tests/test_cache.py
git commit -m "feat: SQLite cache layer"
```

---

### Task 3: FRED fetcher

**Files:** `pipeline/fetch_fred.py`, `tests/test_fetch_fred.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_fetch_fred.py
import pandas as pd
import pytest
from unittest.mock import MagicMock, patch
from pipeline.fetch_fred import fetch_fred_series, fetch_all_fred


def _series(values, dates):
    return pd.Series(values, index=pd.to_datetime(dates))


def test_returns_series():
    mock = MagicMock()
    mock.get_series.return_value = _series([1.0, 2.0], ["2024-01-01", "2024-01-02"])
    with patch("pipeline.fetch_fred.Fred", return_value=mock):
        result = fetch_fred_series("T", api_key="x", start_date="2024-01-01")
    assert isinstance(result, pd.Series)
    assert len(result) == 2


def test_drops_nan():
    mock = MagicMock()
    mock.get_series.return_value = _series([1.0, float("nan"), 3.0],
                                           ["2024-01-01", "2024-01-02", "2024-01-03"])
    with patch("pipeline.fetch_fred.Fred", return_value=mock):
        result = fetch_fred_series("T", api_key="x", start_date="2024-01-01")
    assert len(result) == 2


def test_propagates_api_error():
    mock = MagicMock()
    mock.get_series.side_effect = Exception("API down")
    with patch("pipeline.fetch_fred.Fred", return_value=mock):
        with pytest.raises(Exception, match="API down"):
            fetch_fred_series("T", api_key="x", start_date="2024-01-01")


def test_fetch_all_returns_dict():
    mock = MagicMock()
    mock.get_series.return_value = _series([1.0], ["2024-01-01"])
    with patch("pipeline.fetch_fred.Fred", return_value=mock):
        result = fetch_all_fred(["A", "B"], api_key="x", start_date="2024-01-01")
    assert set(result.keys()) == {"A", "B"}
```

- [ ] **Step 2: Run — expect ModuleNotFoundError**

```bash
pytest tests/test_fetch_fred.py -v
```

- [ ] **Step 3: Implement pipeline/fetch_fred.py**

```python
# pipeline/fetch_fred.py
import pandas as pd
from fredapi import Fred


def fetch_fred_series(series_id: str, api_key: str, start_date: str) -> pd.Series:
    fred = Fred(api_key=api_key)
    s = fred.get_series(series_id, observation_start=start_date)
    s = s.dropna()
    s.name = series_id
    return s


def fetch_all_fred(series_ids: list[str], api_key: str, start_date: str) -> dict[str, pd.Series]:
    fred = Fred(api_key=api_key)
    results: dict[str, pd.Series] = {}
    for sid in series_ids:
        s = fred.get_series(sid, observation_start=start_date).dropna()
        s.name = sid
        results[sid] = s
    return results
```

- [ ] **Step 4: Run — expect 4 PASSED**

```bash
pytest tests/test_fetch_fred.py -v
```

- [ ] **Step 5: Commit**

```bash
git add pipeline/fetch_fred.py tests/test_fetch_fred.py
git commit -m "feat: FRED fetcher"
```

---

### Task 4: Yahoo Finance fetcher

**Files:** `pipeline/fetch_market.py`, `tests/test_fetch_market.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_fetch_market.py
import pandas as pd
import pytest
from unittest.mock import patch
from pipeline.fetch_market import fetch_yf_series, fetch_all_yf


def _df(values, dates):
    return pd.DataFrame({"Close": values}, index=pd.to_datetime(dates))


def test_returns_series():
    with patch("pipeline.fetch_market.yf.download",
               return_value=_df([100.0, 101.0], ["2024-01-02", "2024-01-03"])):
        result = fetch_yf_series("^GSPC", start_date="2024-01-01")
    assert isinstance(result, pd.Series)
    assert result.name == "^GSPC"


def test_retries_on_empty(mocker):
    calls = {"n": 0}
    def flaky(*a, **kw):
        calls["n"] += 1
        if calls["n"] < 3:
            return pd.DataFrame()
        return _df([100.0], ["2024-01-02"])
    mocker.patch("pipeline.fetch_market.yf.download", side_effect=flaky)
    mocker.patch("pipeline.fetch_market.time.sleep")
    result = fetch_yf_series("^GSPC", start_date="2024-01-01")
    assert len(result) == 1
    assert calls["n"] == 3


def test_returns_empty_after_all_retries(mocker):
    mocker.patch("pipeline.fetch_market.yf.download", return_value=pd.DataFrame())
    mocker.patch("pipeline.fetch_market.time.sleep")
    result = fetch_yf_series("^GSPC", start_date="2024-01-01")
    assert result.empty


def test_fetch_all_returns_dict():
    with patch("pipeline.fetch_market.yf.download",
               return_value=_df([100.0], ["2024-01-02"])):
        result = fetch_all_yf(["^GSPC", "^VIX"], start_date="2024-01-01")
    assert set(result.keys()) == {"^GSPC", "^VIX"}
```

- [ ] **Step 2: Run — expect ModuleNotFoundError**

```bash
pytest tests/test_fetch_market.py -v
```

- [ ] **Step 3: Implement pipeline/fetch_market.py**

```python
# pipeline/fetch_market.py
import time
import pandas as pd
import yfinance as yf

_MAX_RETRIES = 3
_RETRY_SLEEP = 5


def fetch_yf_series(ticker: str, start_date: str) -> pd.Series:
    for attempt in range(_MAX_RETRIES):
        df = yf.download(ticker, start=start_date, auto_adjust=True, progress=False)
        if not df.empty:
            s = df["Close"].dropna()
            s.name = ticker
            return s
        if attempt < _MAX_RETRIES - 1:
            time.sleep(_RETRY_SLEEP)
    return pd.Series(dtype=float, name=ticker)


def fetch_all_yf(tickers: list[str], start_date: str) -> dict[str, pd.Series]:
    return {ticker: fetch_yf_series(ticker, start_date=start_date) for ticker in tickers}
```

- [ ] **Step 4: Run — expect 4 PASSED**

```bash
pytest tests/test_fetch_market.py -v
```

- [ ] **Step 5: Commit**

```bash
git add pipeline/fetch_market.py tests/test_fetch_market.py
git commit -m "feat: Yahoo Finance fetcher with retry"
```

---

### Task 5: Signal base + all 7 signal modules

**Files:** `signals/base.py`, `signals/yield_curve.py`, `signals/labor.py`, `signals/credit.py`, `signals/liquidity.py`, `signals/real_economy.py`, `signals/leading.py`, `signals/equity.py`, `tests/test_signals.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_signals.py
import pandas as pd
import pytest
from cache.db import init_db, upsert_series
from signals.base import SignalResult


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "t.db"
    init_db(p)
    return p


def _load(db, name, dates, values):
    s = pd.Series(values, index=pd.to_datetime(dates), name=name)
    upsert_series(db, name, s)


def bdays(n, start="2024-01-01"):
    return pd.date_range(start, periods=n, freq="B").strftime("%Y-%m-%d").tolist()


def months(n, start="2020-01-01"):
    return pd.date_range(start, periods=n, freq="MS").strftime("%Y-%m-%d").tolist()


def weeks(n, start="2020-01-03"):
    return pd.date_range(start, periods=n, freq="W-FRI").strftime("%Y-%m-%d").tolist()


# ---- yield curve ----
def test_yield_curve_green(db):
    from signals.yield_curve import compute
    _load(db, "T10Y2Y", bdays(10), [0.5] * 10)
    assert compute(db).status == 0

def test_yield_curve_yellow(db):
    from signals.yield_curve import compute
    _load(db, "T10Y2Y", bdays(30), [0.5]*25 + [-0.1]*5)
    assert compute(db).status == 1

def test_yield_curve_red(db):
    from signals.yield_curve import compute
    _load(db, "T10Y2Y", bdays(100), [0.5]*50 + [-0.2]*50)
    assert compute(db).status == 2

def test_yield_curve_no_data(db):
    from signals.yield_curve import compute
    assert compute(db).status == -1


# ---- labor ----
def test_labor_green(db):
    from signals.labor import compute
    _load(db, "ICSA", weeks(60), [200_000.0] * 60)
    assert compute(db).status == 0

def test_labor_yellow(db):
    from signals.labor import compute
    _load(db, "ICSA", weeks(60), [200_000.0]*56 + [220_000.0]*4)
    assert compute(db).status == 1

def test_labor_red(db):
    from signals.labor import compute
    _load(db, "ICSA", weeks(60), [200_000.0]*56 + [250_000.0]*4)
    assert compute(db).status == 2

def test_labor_no_data(db):
    from signals.labor import compute
    assert compute(db).status == -1


# ---- credit ----
def test_credit_green(db):
    from signals.credit import compute
    _load(db, "BAMLH0A0HYM2", bdays(10), [3.0]*10)
    assert compute(db).status == 0

def test_credit_yellow(db):
    from signals.credit import compute
    _load(db, "BAMLH0A0HYM2", bdays(10), [4.0]*10)
    assert compute(db).status == 1

def test_credit_red(db):
    from signals.credit import compute
    _load(db, "BAMLH0A0HYM2", bdays(10), [5.5]*10)
    assert compute(db).status == 2

def test_credit_no_data(db):
    from signals.credit import compute
    assert compute(db).status == -1


# ---- liquidity ----
def test_liquidity_green(db):
    from signals.liquidity import compute
    _load(db, "M2SL", months(25), [20_000.0]*13 + [21_000.0]*12)
    assert compute(db).status == 0

def test_liquidity_yellow(db):
    from signals.liquidity import compute
    _load(db, "M2SL", months(25), [20_000.0]*13 + [19_800.0]*12)
    assert compute(db).status == 1

def test_liquidity_red(db):
    from signals.liquidity import compute
    _load(db, "M2SL", months(25), [20_000.0]*13 + [19_400.0]*12)
    assert compute(db).status == 2

def test_liquidity_no_data(db):
    from signals.liquidity import compute
    assert compute(db).status == -1


# ---- real economy ----
def test_real_economy_green(db):
    from signals.real_economy import compute
    _load(db, "MANEMP", months(10), [13_000.0]*10)
    assert compute(db).status == 0

def test_real_economy_yellow(db):
    from signals.real_economy import compute
    _load(db, "MANEMP", months(10), [13_000.0]*9 + [12_900.0])
    assert compute(db).status == 1

def test_real_economy_red(db):
    from signals.real_economy import compute
    _load(db, "MANEMP", months(10), [13_000.0]*8 + [12_950.0, 12_900.0])
    assert compute(db).status == 2

def test_real_economy_no_data(db):
    from signals.real_economy import compute
    assert compute(db).status == -1


# ---- leading ----
def test_leading_green(db):
    from signals.leading import compute
    _load(db, "USSLIND", months(25), [100.0]*13 + [103.0]*12)
    assert compute(db).status == 0

def test_leading_yellow(db):
    from signals.leading import compute
    _load(db, "USSLIND", months(25), [100.0]*13 + [97.5]*12)
    assert compute(db).status == 1

def test_leading_red(db):
    from signals.leading import compute
    _load(db, "USSLIND", months(25), [100.0]*13 + [95.0]*12)
    assert compute(db).status == 2

def test_leading_no_data(db):
    from signals.leading import compute
    assert compute(db).status == -1


# ---- equity ----
def test_equity_green(db):
    from signals.equity import compute
    _load(db, "^VIX", bdays(30), [18.0]*30)
    assert compute(db).status == 0

def test_equity_yellow_vix_25(db):
    from signals.equity import compute
    _load(db, "^VIX", bdays(30), [18.0]*25 + [28.0]*5)
    assert compute(db).status == 1

def test_equity_red(db):
    from signals.equity import compute
    _load(db, "^VIX", bdays(40), [18.0]*26 + [35.0]*14)
    assert compute(db).status == 2

def test_equity_no_data(db):
    from signals.equity import compute
    assert compute(db).status == -1
```

- [ ] **Step 2: Run — expect ModuleNotFoundError**

```bash
pytest tests/test_signals.py -v
```

- [ ] **Step 3: Implement signals/base.py**

```python
# signals/base.py
from dataclasses import dataclass


@dataclass
class SignalResult:
    status: int        # -1=no data, 0=green, 1=yellow, 2=red
    value: float
    label: str
    description: str

    @property
    def emoji(self) -> str:
        return {-1: "🔘", 0: "🟢", 1: "🟡", 2: "🔴"}.get(self.status, "🔘")
```

- [ ] **Step 4: Implement signals/yield_curve.py**

```python
# signals/yield_curve.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "T10Y2Y")
    if s.empty:
        return SignalResult(-1, float("nan"), "Yield Curve", "No data")
    current = float(s.iloc[-1])
    streak = sum(1 for _ in (v for v in reversed(s.values.tolist()) if v < 0)
                 for _ in [None] if True)
    # simpler: count from end
    streak = 0
    for v in reversed(s.values.tolist()):
        if v < 0:
            streak += 1
        else:
            break
    streak_weeks = streak / 5
    t = config.THRESHOLDS["yield_curve"]
    if streak_weeks >= t["red_weeks"]:
        status = 2
    elif streak_weeks >= t["yellow_weeks"] or current < 0:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Yield Curve",
                        f"Spread: {current:+.2f}%  Inversion: {streak_weeks:.1f}w")
```

- [ ] **Step 5: Implement signals/labor.py**

```python
# signals/labor.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "ICSA")
    if len(s) < 56:
        return SignalResult(-1, float("nan"), "Labor Market", "Insufficient data")
    ma4 = s.rolling(4).mean().dropna()
    current_ma = float(ma4.iloc[-1])
    yoy_ref = float(ma4.iloc[-53]) if len(ma4) > 52 else float(ma4.iloc[0])
    yoy_pct = (current_ma - yoy_ref) / yoy_ref * 100
    t = config.THRESHOLDS["labor"]
    if yoy_pct >= t["red_yoy"]:
        status = 2
    elif yoy_pct >= t["yellow_yoy"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current_ma, "Labor Market",
                        f"4w MA: {current_ma:,.0f}  YoY: {yoy_pct:+.1f}%")
```

- [ ] **Step 6: Implement signals/credit.py**

```python
# signals/credit.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "BAMLH0A0HYM2")
    if s.empty:
        return SignalResult(-1, float("nan"), "Credit Spreads", "No data")
    current = float(s.iloc[-1])
    t = config.THRESHOLDS["credit"]
    if current >= t["red"]:
        status = 2
    elif current >= t["yellow"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Credit Spreads",
                        f"HY OAS: {current:.2f}% ({current*100:.0f} bps)")
```

- [ ] **Step 7: Implement signals/liquidity.py**

```python
# signals/liquidity.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "M2SL")
    if len(s) < 13:
        return SignalResult(-1, float("nan"), "Liquidity (M2)", "Insufficient data")
    current = float(s.iloc[-1])
    yoy_ref = float(s.iloc[-13])
    yoy_pct = (current - yoy_ref) / yoy_ref * 100
    t = config.THRESHOLDS["liquidity"]
    if yoy_pct <= t["red_yoy"]:
        status = 2
    elif yoy_pct <= t["yellow_yoy"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Liquidity (M2)",
                        f"M2: {current:,.0f}B  YoY: {yoy_pct:+.1f}%")
```

- [ ] **Step 8: Implement signals/real_economy.py**

```python
# signals/real_economy.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "MANEMP")
    if len(s) < 3:
        return SignalResult(-1, float("nan"), "Real Economy", "Insufficient data")
    mom = s.pct_change() * 100
    last2 = [float(v) for v in mom.iloc[-2:]]
    current = float(s.iloc[-1])
    t = config.THRESHOLDS["real_economy"]
    if all(v <= t["red_mom"] for v in last2):
        status = 2
    elif last2[-1] <= t["yellow_mom"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Real Economy",
                        f"Mfg emp: {current:,.0f}k  MoM: {last2[-1]:+.2f}%")
```

- [ ] **Step 9: Implement signals/leading.py**

```python
# signals/leading.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "USSLIND")
    if len(s) < 13:
        return SignalResult(-1, float("nan"), "Leading Indicators", "Insufficient data")
    current = float(s.iloc[-1])
    yoy_ref = float(s.iloc[-13])
    yoy_pct = (current - yoy_ref) / yoy_ref * 100
    t = config.THRESHOLDS["leading"]
    if yoy_pct <= t["red_yoy"]:
        status = 2
    elif yoy_pct <= t["yellow_yoy"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Leading Indicators",
                        f"LEI: {current:.1f}  YoY: {yoy_pct:+.1f}%")
```

- [ ] **Step 10: Implement signals/equity.py**

```python
# signals/equity.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "^VIX")
    if s.empty:
        return SignalResult(-1, float("nan"), "Equity / VIX", "No data")
    current = float(s.iloc[-1])
    t = config.THRESHOLDS["equity"]
    red_streak = 0
    for v in reversed(s.values.tolist()):
        if v >= t["red_vix"]:
            red_streak += 1
        else:
            break
    red_days_needed = t["red_weeks"] * 5
    if red_streak >= red_days_needed:
        status = 2
    elif current >= t["red_vix"] or current >= t["yellow_vix"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Equity / VIX",
                        f"VIX: {current:.1f}  Red streak: {red_streak}d")
```

- [ ] **Step 11: Run all signal tests — expect 28 PASSED**

```bash
pytest tests/test_signals.py -v
```

- [ ] **Step 12: Commit**

```bash
git add signals/base.py signals/yield_curve.py signals/labor.py signals/credit.py \
        signals/liquidity.py signals/real_economy.py signals/leading.py signals/equity.py \
        tests/test_signals.py
git commit -m "feat: all 7 signal modules with tests"
```

---

### Task 6: Signal aggregator

**Files:** `signals/__init__.py`, `tests/test_signals_aggregate.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_signals_aggregate.py
import pandas as pd
import pytest
from cache.db import init_db, upsert_series
from signals import compute_all, recession_probability


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "t.db"
    init_db(p)
    return p


def _seed_green(db):
    daily = pd.date_range("2024-01-01", periods=100, freq="B").strftime("%Y-%m-%d").tolist()
    monthly = pd.date_range("2020-01-01", periods=60, freq="MS").strftime("%Y-%m-%d").tolist()
    weekly = pd.date_range("2020-01-03", periods=60, freq="W-FRI").strftime("%Y-%m-%d").tolist()
    for name, dates, vals in [
        ("T10Y2Y",       daily,   [0.5]*100),
        ("ICSA",         weekly,  [200_000.0]*60),
        ("BAMLH0A0HYM2", daily,   [3.0]*100),
        ("M2SL",         monthly, [20_000.0]*60),
        ("MANEMP",       monthly, [13_000.0]*60),
        ("USSLIND",      monthly, [100.0]*60),
        ("^VIX",         daily,   [15.0]*100),
    ]:
        s = pd.Series(vals, index=pd.to_datetime(dates), name=name)
        upsert_series(db, name, s)


def test_compute_all_returns_7_keys(db):
    _seed_green(db)
    results = compute_all(db)
    assert set(results.keys()) == {
        "yield_curve", "labor", "credit", "liquidity",
        "real_economy", "leading", "equity",
    }


def test_recession_probability_all_green_is_zero(db):
    _seed_green(db)
    assert recession_probability(compute_all(db)) == pytest.approx(0.0)


def test_recession_probability_range(db):
    _seed_green(db)
    prob = recession_probability(compute_all(db))
    assert 0.0 <= prob <= 100.0
```

- [ ] **Step 2: Run — expect ImportError**

```bash
pytest tests/test_signals_aggregate.py -v
```

- [ ] **Step 3: Implement signals/__init__.py**

```python
# signals/__init__.py
from pathlib import Path
import config
from signals.base import SignalResult
from signals import yield_curve, labor, credit, liquidity, real_economy, leading, equity

_MODULES = {
    "yield_curve":  yield_curve,
    "labor":        labor,
    "credit":       credit,
    "liquidity":    liquidity,
    "real_economy": real_economy,
    "leading":      leading,
    "equity":       equity,
}


def compute_all(db_path: Path) -> dict[str, SignalResult]:
    return {key: mod.compute(db_path) for key, mod in _MODULES.items()}


def recession_probability(results: dict[str, SignalResult]) -> float:
    weights = config.WEIGHTS
    max_score = sum(weights[k] for k in results) * 2
    weighted_sum = sum(
        weights[k] * max(0, r.status) for k, r in results.items()
    )
    return min(100.0, weighted_sum / max_score * 100) if max_score else 0.0
```

- [ ] **Step 4: Run full suite — expect all pass**

```bash
pytest -v
```

- [ ] **Step 5: Commit**

```bash
git add signals/__init__.py tests/test_signals_aggregate.py
git commit -m "feat: signal aggregator and recession probability"
```

---

### Task 7: Scheduler

**Files:** `pipeline/scheduler.py`, update `pipeline/__init__.py`

- [ ] **Step 1: Implement pipeline/scheduler.py**

```python
# pipeline/scheduler.py
import logging
from datetime import date, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

import config
from cache.db import init_db, upsert_series, get_last_updated
from pipeline.fetch_fred import fetch_all_fred
from pipeline.fetch_market import fetch_all_yf

logger = logging.getLogger(__name__)


def _start_date() -> str:
    last = get_last_updated(config.DB_PATH, config.FRED_SERIES[0])
    if last:
        return (date.today() - timedelta(days=config.INCREMENTAL_DAYS)).isoformat()
    return (date.today() - timedelta(days=config.LOOKBACK_YEARS * 365)).isoformat()


def run_pipeline() -> None:
    logger.info("Pipeline run started")
    init_db(config.DB_PATH)
    start = _start_date()

    if config.FRED_API_KEY:
        try:
            for name, s in fetch_all_fred(config.FRED_SERIES, config.FRED_API_KEY, start).items():
                if not s.empty:
                    upsert_series(config.DB_PATH, name, s)
        except Exception as exc:
            logger.error("FRED fetch failed: %s", exc)
    else:
        logger.warning("FRED_API_KEY not set — skipping FRED fetch")

    try:
        for ticker, s in fetch_all_yf(config.YF_TICKERS, start).items():
            if not s.empty:
                upsert_series(config.DB_PATH, ticker, s)
    except Exception as exc:
        logger.error("Yahoo Finance fetch failed: %s", exc)

    logger.info("Pipeline run complete")


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        run_pipeline,
        trigger="cron",
        hour=config.UPDATE_HOUR,
        minute=0,
        id="daily_pipeline",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started — daily at %02d:00", config.UPDATE_HOUR)
    return scheduler
```

- [ ] **Step 2: Update pipeline/__init__.py**

```python
# pipeline/__init__.py
from pipeline.scheduler import start_scheduler, run_pipeline
```

- [ ] **Step 3: Smoke-test pipeline (requires FRED key)**

```bash
cp .env.example .env   # then add your FRED API key
python -c "from pipeline.scheduler import run_pipeline; run_pipeline()"
python -c "
from cache.db import read_series
import config
s = read_series(config.DB_PATH, 'T10Y2Y')
print('T10Y2Y rows:', len(s))
print(s.tail())
"
```

Expected: prints last 5 rows of the 10Y–2Y spread series.

- [ ] **Step 4: Commit**

```bash
git add pipeline/scheduler.py pipeline/__init__.py
git commit -m "feat: daily pipeline scheduler"
```

---

### Task 8: UI — Overview + Detail

**Files:** `ui/overview.py`, `ui/detail.py`, update `ui/__init__.py`

- [ ] **Step 1: Implement ui/overview.py**

```python
# ui/overview.py
import streamlit as st
import config
from signals.base import SignalResult

_LABELS = {
    "yield_curve":  "Yield Curve",
    "labor":        "Labor",
    "credit":       "Credit",
    "liquidity":    "Liquidity",
    "real_economy": "Real Economy",
    "leading":      "Leading",
    "equity":       "Equity",
}


def render_overview(results: dict[str, SignalResult], prob: float) -> None:
    if prob >= config.RECESSION_PROB_RED:
        color, emoji = "red", "🔴"
    elif prob >= config.RECESSION_PROB_YELLOW:
        color, emoji = "orange", "🟡"
    else:
        color, emoji = "green", "🟢"

    st.markdown(f"## {emoji} Recession Probability: **:{color}[{prob:.0f}%]**")
    st.progress(int(prob))
    st.divider()

    cols = st.columns(7)
    for col, (key, result) in zip(cols, results.items()):
        with col:
            st.metric(label=_LABELS[key], value=result.emoji, help=result.description)
```

- [ ] **Step 2: Implement ui/detail.py**

```python
# ui/detail.py
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cache.db import read_series
from signals.base import SignalResult

_NBER_COLOR = "rgba(180,180,180,0.3)"


def _nber_bands(db_path: Path, start: str) -> list[tuple[str, str]]:
    usrec = read_series(db_path, "USREC", start_date=start)
    if usrec.empty:
        return []
    periods: list[tuple[str, str]] = []
    in_rec, rec_start = False, ""
    for idx, val in usrec.items():
        if val == 1 and not in_rec:
            in_rec, rec_start = True, str(idx.date())
        elif val == 0 and in_rec:
            in_rec = False
            periods.append((rec_start, str(idx.date())))
    if in_rec:
        periods.append((rec_start, str(pd.Timestamp.today().date())))
    return periods


def render_detail(
    label: str,
    series_name: str,
    result: SignalResult,
    db_path: Path,
    start_date: str,
    y_label: str = "",
) -> None:
    with st.expander(f"{result.emoji} {label}  —  {result.description}", expanded=False):
        s = read_series(db_path, series_name, start_date=start_date)
        if s.empty:
            st.warning("No cached data for this series.")
            return

        fig = go.Figure()
        for r0, r1 in _nber_bands(db_path, start_date):
            fig.add_vrect(x0=r0, x1=r1, fillcolor=_NBER_COLOR, line_width=0,
                          annotation_text="Recession", annotation_position="top left")

        fig.add_trace(go.Scatter(x=s.index, y=s.values, mode="lines",
                                 name=series_name, line={"width": 2}))
        median = float(s.median())
        fig.add_hline(y=median, line_dash="dot", line_color="gray",
                      annotation_text=f"Median: {median:.2f}",
                      annotation_position="bottom right")
        fig.update_layout(yaxis_title=y_label or series_name,
                          margin={"l": 40, "r": 20, "t": 20, "b": 40},
                          height=300, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
```

- [ ] **Step 3: Update ui/__init__.py**

```python
# ui/__init__.py
from ui.overview import render_overview
from ui.detail import render_detail
```

- [ ] **Step 4: Commit**

```bash
git add ui/overview.py ui/detail.py ui/__init__.py
git commit -m "feat: Streamlit UI — overview scorecard and detail charts"
```

---

### Task 9: Main app.py

**Files:** `app.py`

- [ ] **Step 1: Implement app.py**

```python
# app.py
import logging
from datetime import date, timedelta

import streamlit as st

import config
from cache.db import init_db, get_last_updated
from pipeline.scheduler import start_scheduler, run_pipeline
from signals import compute_all, recession_probability
from ui.overview import render_overview
from ui.detail import render_detail

logging.basicConfig(level=logging.INFO)

st.set_page_config(page_title="Recession Dashboard", page_icon="📉", layout="wide")

# Start scheduler once per process
if "scheduler_started" not in st.session_state:
    init_db(config.DB_PATH)
    if get_last_updated(config.DB_PATH, "T10Y2Y") is None:
        with st.spinner("First run: fetching 10 years of data (~30s)…"):
            run_pipeline()
    start_scheduler()
    st.session_state["scheduler_started"] = True

# Sidebar
st.sidebar.title("📉 Recession Dashboard")
range_map = {"2Y": 2, "5Y": 5, "10Y": 10, "Max": config.LOOKBACK_YEARS}
selected = st.sidebar.radio("Date range", list(range_map.keys()), index=1)
start_date = (date.today() - timedelta(days=range_map[selected] * 365)).isoformat()

if st.sidebar.button("🔄 Refresh now"):
    with st.spinner("Fetching latest data…"):
        run_pipeline()
    st.rerun()

last = get_last_updated(config.DB_PATH, "T10Y2Y") or "Never"
st.sidebar.caption(f"Last updated: {last[:10]}")

# Main
st.title("📉 Recession Signal Monitor")
results = compute_all(config.DB_PATH)
prob = recession_probability(results)
render_overview(results, prob)

st.markdown("### Indicator Detail")
_DETAILS = [
    ("yield_curve",  "Yield Curve (10Y–2Y)",   "T10Y2Y",        "%"),
    ("labor",        "Labor Market (ICSA)",     "ICSA",          "Initial Claims"),
    ("credit",       "Credit Spreads (HY OAS)", "BAMLH0A0HYM2",  "%"),
    ("liquidity",    "Liquidity (M2)",           "M2SL",          "Billions USD"),
    ("real_economy", "Real Economy (Mfg Emp)",   "MANEMP",        "Thousands"),
    ("leading",      "Leading Indicators (LEI)", "USSLIND",       "Index"),
    ("equity",       "Equity Volatility (VIX)",  "^VIX",          "VIX"),
]
for key, label, series_name, y_label in _DETAILS:
    render_detail(
        label=label,
        series_name=series_name,
        result=results[key],
        db_path=config.DB_PATH,
        start_date=start_date,
        y_label=y_label,
    )
```

- [ ] **Step 2: Run the app**

```bash
streamlit run app.py
```

Expected: browser opens at `localhost:8501`. First-run spinner fetches data. Overview renders with probability bar and 7 emoji cards. Each expander shows a Plotly chart with grey NBER recession bands.

- [ ] **Step 3: Verify checklist**

- [ ] Probability bar shows % with correct color (green/orange/red)
- [ ] All 7 cards show 🟢/🟡/🔴/🔘
- [ ] Each expander opens to a chart with NBER grey shading
- [ ] Sidebar "Refresh now" re-fetches without error
- [ ] Date range selector changes chart window

- [ ] **Step 4: Run final test suite**

```bash
pytest -v
```

Expected: all tests pass.

- [ ] **Step 5: Final commit**

```bash
git add app.py
git commit -m "feat: main Streamlit app — recession dashboard complete"
```
