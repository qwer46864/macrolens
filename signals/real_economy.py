# signals/real_economy.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    return calculate(read_series(db_path, config.SERIES["real_economy"][0]))


def calculate(s) -> SignalResult:
    if len(s) < 3:
        return SignalResult(-1, float("nan"), "实体经济", "数据不足")
    mom = s.pct_change() * 100
    last2 = [float(v) for v in mom.iloc[-2:]]
    current = float(s.iloc[-1])
    t = config.THRESHOLDS["real_economy"]
    if all(v <= t["red_mom"] for v in last2):
        status = 2
    elif last2[-1] < t["yellow_mom"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current, "实体经济",
                        f"制造业就业: {current:,.0f}k  环比: {last2[-1]:+.2f}%")
