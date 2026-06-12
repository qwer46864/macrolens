# signals/leading.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "USSLIND")
    if len(s) < 13:
        return SignalResult(-1, float("nan"), "Leading Indicators", "Insufficient data")
    current = float(s.iloc[-1])
    yoy_ref = float(s.iloc[-13])
    yoy_pct = (current - yoy_ref) / yoy_ref * 100
    t = config.THRESHOLDS["leading"]
    if yoy_pct <= t["red_yoy"]:
        status = 2
    elif yoy_pct <= t["yellow_yoy"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Leading Indicators",
                        f"LEI: {current:.1f}  YoY: {yoy_pct:+.1f}%")
