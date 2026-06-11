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
