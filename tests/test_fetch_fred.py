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
