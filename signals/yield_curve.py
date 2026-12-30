# signals/yield_curve.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    return calculate(read_series(db_path, config.SERIES["yield_curve"][0]))


def calculate(s) -> SignalResult:
    if s.empty:
        return SignalResult(-1, float("nan"), "收益率曲线", "暂无数据")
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
    return SignalResult(status, current, "收益率曲线",
                        f"利差: {current:+.2f} 个百分点  倒挂: {streak_weeks:.1f}周")
