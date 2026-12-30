"""Turn observations into comparable, dated evidence records."""
from datetime import date
from math import isfinite

import config
from cache.db import get_last_updated, read_series
from signals import credit, equity, labor, liquidity, real_economy, yield_curve
from signals.base import Evidence

_MODULES = {m.__name__.split(".")[-1]: m for m in
            (credit, equity, labor, liquidity, real_economy, yield_curve)}
RULES = {
    "credit": "当日利差 ≥ 3.5% 黄，≥ 5% 红",
    "equity": "VIX ≥ 25 黄，连续 10 个交易观测 ≥ 30 红",
    "labor": "初请四周均值同比 ≥ 10% 黄，≥ 20% 红",
    "liquidity": "M2 同比 ≤ 0% 黄，≤ −2% 红",
    "real_economy": "就业环比 < 0% 黄，连续两月 ≤ −0.3% 红",
    "yield_curve": "10 年减 2 年利差为负时黄，连续 50 个交易观测为负时红",
}
STATES = {"ok": "可用", "missing": "无数据", "stale": "已过期", "short": "历史不足"}
LEVELS = {0: "正常", 1: "关注", 2: "高位", None: "不可用"}


def _quality(s, key, cutoff, freq):
    if s.empty:
        return "missing"
    if (cutoff - s.index[-1].date()).days > config.MAX_AGE[freq]:
        return "stale"
    size = {"liquidity": 13, "labor": 56, "real_economy": 3,
            "equity": 10, "yield_curve": 50, "credit": 1}[key]
    window = s.tail(size)
    if not all(map(isfinite, window)):
        return "short"
    if freq == "monthly":
        if len(window) < size or len(window.index.to_period("M").unique()) != size:
            return "short"
        if (window.index[-1].to_period("M") - window.index[0].to_period("M")).n != size - 1:
            return "short"
    if freq == "weekly" and (len(window) < size or
                             any(window.index.diff()[1:].days != 7)):
        return "short"
    if key == "equity" and len(window) < size and (window >= config.THRESHOLDS[key]["red_vix"]).all():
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
            f"{version}:{cutoff}:{key}", key, sid, label, unit, source,
            cutoff.isoformat(), observed, None if synthetic else get_last_updated(db_path, sid),
            raw, state, result.status if result else None,
            result.description if result else STATES[state], RULES[key])
    return rows
