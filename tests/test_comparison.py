from datetime import date
import sqlite3

import pandas as pd
import pytest

import demo
from cache.db import read_series, init_db, upsert_series
from comparison import Research, prior_months
from pipeline import scheduler

A, B = str(demo.START), str(demo.END)


def test_anchored_months():
    assert prior_months(demo.END) == demo.START
    assert prior_months(date(2024, 5, 31)) == date(2024, 2, 29)


def test_attribution(tmp_path):
    db = tmp_path / "test.db"
    demo.seed(db)
    r = Research(db, True)
    diff = r.compare_periods(A, B)
    assert diff["before"] == 0 and diff["after"] == pytest.approx(200/9)
    assert sum(c["points"] for c in diff["changes"]) == pytest.approx(diff["delta"])
    assert [round(c["points"], 2) for c in diff["changes"][:2]] == [15.87, 6.35]
    m2 = next(x for x in diff["changes"] if x["key"] == "liquidity")
    assert m2["points"] == 0 and m2["raw_delta"] == 30
    assert r.rows(A)["credit"].raw == 2.8
    assert r.rows(B)["credit"].raw == 5.2
    assert r.rows(A)["liquidity"].unit == "十亿美元"
    with pytest.raises(ValueError):
        r.get_evidence(["old:2025-06-30:credit"])
    with pytest.raises(ValueError):
        r.compare_periods(B, A)


def test_sparse(tmp_path):
    db = tmp_path / "test.db"
    demo.seed(db, True)
    r = Research(db, True)
    diff = r.compare_periods(A, B)
    assert diff["coverage"] == pytest.approx(4.5/6.3)
    assert diff["before"] is diff["after"] is diff["delta"] is None
    assert len(diff["changes"]) == 4
    assert r.rows(B)["credit"].level is None
    assert r.rows(B)["equity"].state == "stale"
    assert r.get_snapshot("2026-12-01")["score"] is None


def test_common_coverage_and_short_history(tmp_path):
    db = tmp_path / "test.db"
    demo.seed(db)
    with sqlite3.connect(db) as c:
        c.execute("DELETE FROM series WHERE name='M2SL' AND date='2025-05-01'")
    r = Research(db, True)
    diff = r.compare_periods(A, B)
    assert diff["coverage"] == pytest.approx(5.3/6.3)
    assert diff["after"] == pytest.approx(140/5.3)
    assert diff["excluded"] == {"liquidity": ["ok", "short"]}
    assert r.get_snapshot("2020-01-01")["score"] is None


def test_pipeline_isolated_errors_and_backfill(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    init_db(db)
    upsert_series(db, "ICSA", pd.Series([200], index=pd.to_datetime(["2020-02-01"])))
    def fetch(name, key, start):
        if name == "ICSA":
            assert start == "2020-01-02"
            raise RuntimeError("private")
        return pd.Series([123], index=pd.to_datetime(["2024-01-01"]))
    monkeypatch.setattr(scheduler.config, "FRED_API_KEY", "mock")
    monkeypatch.setattr(scheduler, "fetch_fred_series", fetch)
    monkeypatch.setattr(scheduler, "fetch_yf_series", lambda *args: pd.Series(dtype=float))
    result = scheduler.run_pipeline(db)
    assert "RuntimeError" in result["ICSA"] and "private" not in str(result)
    assert read_series(db, "ICSA").iloc[-1] == 200
    assert result["MANEMP"] == "已刷新"
