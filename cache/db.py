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


def upsert_series(db_path: Path, name: str, s: pd.Series, *, fetched: str | None = None) -> None:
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
        (name, fetched or datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()


def read_series(db_path: Path, name: str, start_date: Optional[str] = None,
                end_date: Optional[str] = None) -> pd.Series:
    conn = sqlite3.connect(str(db_path))
    query = "SELECT date, value FROM series WHERE name=?"
    params = [name]
    if start_date:
        query += " AND date>=?"
        params.append(start_date)
    if end_date:
        query += " AND date<=?"
        params.append(end_date)
    rows = conn.execute(query + " ORDER BY date", params).fetchall()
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
