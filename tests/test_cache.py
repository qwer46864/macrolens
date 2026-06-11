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
