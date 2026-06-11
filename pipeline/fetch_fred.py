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
