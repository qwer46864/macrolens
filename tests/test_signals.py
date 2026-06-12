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
