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
            if isinstance(df.columns, pd.MultiIndex):
                close = df["Close"]
                if isinstance(close, pd.DataFrame):
                    close = close.iloc[:, 0]
            else:
                close = df["Close"]
            s = close.dropna()
            s.name = ticker
            return s
        if attempt < _MAX_RETRIES - 1:
            time.sleep(_RETRY_SLEEP)
    return pd.Series(dtype=float, name=ticker)


def fetch_all_yf(tickers: list[str], start_date: str) -> dict[str, pd.Series]:
    return {ticker: fetch_yf_series(ticker, start_date=start_date) for ticker in tickers}
