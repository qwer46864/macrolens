# signals/credit.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "BAMLH0A0HYM2")
    if s.empty:
        return SignalResult(-1, float("nan"), "信用利差", "暂无数据")
    current = float(s.iloc[-1])
    t = config.THRESHOLDS["credit"]
    if current >= t["red"]:
        status = 2
    elif current >= t["yellow"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "信用利差",
                        f"高收益利差: {current:.2f}% ({current*100:.0f} bps)")
