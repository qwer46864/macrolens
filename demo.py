"""Reproducible synthetic observations. No downloads, model calls or real cache."""
from pathlib import Path
from datetime import date

import pandas as pd

from cache.db import init_db, upsert_series

START = date(2025, 3, 31)
END = date(2025, 6, 30)


def seed(path: Path, sparse: bool = False):
    if path.exists():
        raise FileExistsError("Demo requires a fresh database")
    init_db(path)
    for name, freq, initial, final in [
        ("T10Y2Y", "B", 0.3, 0.3),
        ("ICSA", "W-SAT", 200000, 200000),
        ("BAMLH0A0HYM2", "B", 2.8, 5.2),
        ("M2SL", "MS", 20000, 20000),
        ("MANEMP", "MS", 13000, 13000),
        ("^VIX", "B", 18, 27),
    ]:
        index = pd.date_range("2023-01-01", END, freq=freq)
        series = pd.Series(float(initial), index=index)
        if name == "M2SL":
            series += 10 * pd.Series(range(len(series)), index=index)
        else:
            series.iloc[-1] = final
        if sparse and name in ("BAMLH0A0HYM2", "^VIX"):
            series = series.loc[:"2025-06-10"]
        upsert_series(path, name, series, fetched="synthetic-v1")
