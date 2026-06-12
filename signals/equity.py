# signals/equity.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "^VIX")
    if s.empty:
        return SignalResult(-1, float("nan"), "Equity / VIX", "No data")
    current = float(s.iloc[-1])
    t = config.THRESHOLDS["equity"]
    red_streak = 0
    for v in reversed(s.values.tolist()):
        if v >= t["red_vix"]:
            red_streak += 1
        else:
            break
    red_days_needed = t["red_weeks"] * 5
    if red_streak >= red_days_needed:
        status = 2
    elif current >= t["red_vix"] or current >= t["yellow_vix"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Equity / VIX",
                        f"VIX: {current:.1f}  Red streak: {red_streak}d")
