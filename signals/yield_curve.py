# signals/yield_curve.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "T10Y2Y")
    if s.empty:
        return SignalResult(-1, float("nan"), "Yield Curve", "No data")
    current = float(s.iloc[-1])
    streak = 0
    for v in reversed(s.values.tolist()):
        if v < 0:
            streak += 1
        else:
            break
    streak_weeks = streak / 5
    t = config.THRESHOLDS["yield_curve"]
    if streak_weeks >= t["red_weeks"]:
        status = 2
    elif streak_weeks >= t["yellow_weeks"] or current < 0:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "Yield Curve",
                        f"Spread: {current:+.2f}%  Inversion: {streak_weeks:.1f}w")
