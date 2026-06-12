# signals/credit.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "BAMLH0A0HYM2")
    if s.empty:
        return SignalResult(-1, float("nan"), "Credit Spreads", "No data")
    current = float(s.iloc[-1])
    t = config.THRESHOLDS["credit"]
    if current >= t["red"]:
        status = 2
    elif current >= t["yellow"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Credit Spreads",
                        f"HY OAS: {current:.2f}% ({current*100:.0f} bps)")
