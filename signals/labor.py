# signals/labor.py
from pathlib import Path
import config
from cache.db import read_series
from signals.base import SignalResult


def compute(db_path: Path) -> SignalResult:
    s = read_series(db_path, "ICSA")
    if len(s) < 56:
        return SignalResult(-1, float("nan"), "Labor Market", "Insufficient data")
    ma4 = s.rolling(4).mean().dropna()
    current_ma = float(ma4.iloc[-1])
    yoy_ref = float(ma4.iloc[-53]) if len(ma4) > 52 else float(ma4.iloc[0])
    yoy_pct = (current_ma - yoy_ref) / yoy_ref * 100
    t = config.THRESHOLDS["labor"]
    if yoy_pct >= t["red_yoy"]:
        status = 2
    elif yoy_pct >= t["yellow_yoy"]:
        status = 1
    else:
        status = 0
    return SignalResult(status, current_ma, "Labor Market",
                        f"4w MA: {current_ma:,.0f}  YoY: {yoy_pct:+.1f}%")
