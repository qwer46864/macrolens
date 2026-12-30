"""Turn observations into comparable, dated evidence records."""
from datetime import date
from math import isfinite

import config
from cache.db import get_last_updated, read_series
from signals import credit, equity, labor, liquidity, real_economy, yield_curve
from signals.base import Evidence

_MODULES = {
    m.__name__.split(".")[-1]: m
    for m in (credit, equity, labor, liquidity, real_economy, yield_curve)
}


def rule(key):
    """Render the same configured thresholds that the calculation uses."""
    t = config.THRESHOLDS[key]
    if key == "credit":
        return f'当日利差 ≥ {t["yellow"]:g}% 黄，≥ {t["red"]:g}% 红'
    if key == "equity":
        return f'VIX ≥ {t["yellow_vix"]:g} 黄，连续 {t["red_weeks"] * 5} 个交易观测 ≥ {t["red_vix"]:g} 红'
    if key == "labor":
        return f'初请四周均值同比 ≥ {t["yellow_yoy"]:g}% 黄，≥ {t["red_yoy"]:g}% 红'
    if key == "liquidity":
        return f'M2 同比 ≤ {t["yellow_yoy"]:g}% 黄，≤ {t["red_yoy"]:g}% 红'
    if key == "real_economy":
        return f'就业环比 < {t["yellow_mom"]:g}% 黄，连续两月 ≤ {t["red_mom"]:g}% 红'
    return f'10 年减 2 年利差为负时黄，连续 {t["red_weeks"] * 5} 个交易观测为负时红'


STATES = {"ok": "可用", "missing": "无数据", "stale": "已过期", "short": "历史不足", "invalid": "数值异常"}
LEVELS = {0: "正常", 1: "关注", 2: "高位", None: "不可用"}


def _quality(s, key, cutoff, freq):
    if s.empty:
        return "missing"
    if (cutoff - s.index[-1].date()).days > config.MAX_AGE[freq]:
        return "stale"
    size = {
        "liquidity": 13,
        "labor": 56,
        "real_economy": 3,
        "equity": config.THRESHOLDS["equity"]["red_weeks"] * 5,
        "yield_curve": config.THRESHOLDS["yield_curve"]["red_weeks"] * 5,
        "credit": 1,
    }[key]
    window = s.tail(size)
    if not all(map(isfinite, window)):
        return "invalid"
    if key in {"liquidity", "labor", "real_economy"} and (window <= 0).any():
        return "invalid"
    if freq == "monthly":
        if len(window) < size or len(window.index.to_period("M").unique()) != size:
            return "short"
        if (window.index[-1].to_period("M") - window.index[0].to_period("M")).n != size - 1:
            return "short"
    if freq == "weekly" and (len(window) < size or any(window.index.diff()[1:].days != 7)):
        return "short"
    if (
        key == "equity"
        and len(window) < size
        and (window >= config.THRESHOLDS[key]["red_vix"]).all()
    ):
        return "short"
    if key == "yield_curve" and len(window) < size and (window < 0).all():
        return "short"
    if freq == "daily" and any(window.index.diff()[1:].days > 7):
        return "short"
    return "ok"


def compute_all(db_path, cutoff: date, *, synthetic=False, version="local"):
    rows = {}
    for key, (sid, label, unit, freq) in config.SERIES.items():
        s = read_series(db_path, sid, end_date=cutoff.isoformat())
        state = _quality(s, key, cutoff, freq)
        observed = s.index[-1].date().isoformat() if len(s) else None
        raw = float(s.iloc[-1]) if len(s) and isfinite(s.iloc[-1]) else None
        result = None
        if state == "ok":
            try:
                result = _MODULES[key].calculate(s)
            except ZeroDivisionError:
                state = "short"
            if result is None or result.status == -1 or not isfinite(result.value):
                state = "short"
                result = None
        source = "合成样例" if synthetic else ("Yahoo Finance" if sid.startswith("^") else "FRED")
        rows[key] = Evidence(
            f"{version}:{cutoff}:{key}",
            key,
            sid,
            label,
            unit,
            source,
            cutoff.isoformat(),
            observed,
            None if synthetic else get_last_updated(db_path, sid),
            raw,
            state,
            result.status if result else None,
            result.description if result else STATES[state],
            rule(key),
        )
    return rows
