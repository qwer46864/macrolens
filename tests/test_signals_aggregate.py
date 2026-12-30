# tests/test_signals_aggregate.py
import pandas as pd
import pytest
from cache.db import init_db, upsert_series
from signals import compute_all
from comparison import summarize
from datetime import date

END = date(2024, 12, 31)


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "t.db"
    init_db(p)
    return p


def _seed_green(db):
    daily = pd.date_range(end=END, periods=100, freq="B").strftime("%Y-%m-%d").tolist()
    monthly = pd.date_range("2020-01-01", periods=60, freq="MS").strftime("%Y-%m-%d").tolist()
    weekly = pd.date_range(end=END, periods=60, freq="W-FRI").strftime("%Y-%m-%d").tolist()
    for name, dates, vals in [
        ("T10Y2Y",       daily,   [0.5]*100),
        ("ICSA",         weekly,  [200_000.0]*60),
        ("BAMLH0A0HYM2", daily,   [3.0]*100),
        ("M2SL",         monthly, [19_000.0 + i * (20_000.0 - 19_000.0) / 59 for i in range(60)]),
        ("MANEMP",       monthly, [13_000.0]*60),
        ("USSLIND",      monthly, [100.0]*60),
        ("^VIX",         daily,   [15.0]*100),
    ]:
        s = pd.Series(vals, index=pd.to_datetime(dates), name=name)
        upsert_series(db, name, s)


def test_compute_all_returns_six_active_keys(db):
    _seed_green(db)
    results = compute_all(db, END)
    assert set(results.keys()) == {
        "yield_curve", "labor", "credit", "liquidity",
        "real_economy", "equity",
    }


def test_score_all_green_is_zero(db):
    _seed_green(db)
    rows = compute_all(db, END)
    assert summarize(rows, rows)["after"] == pytest.approx(0.0)


def test_score_range(db):
    _seed_green(db)
    rows = compute_all(db, END)
    prob = summarize(rows, rows)["after"]
    assert 0.0 <= prob <= 100.0
