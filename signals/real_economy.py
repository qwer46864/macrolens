# signals/real_economy.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "MANEMP")
    if len(s) < 3:
        return SignalResult(-1, float("nan"), "Real Economy", "Insufficient data")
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
    return SignalResult(status, current, "Real Economy",
                        f"Mfg emp: {current:,.0f}k  MoM: {last2[-1]:+.2f}%")
