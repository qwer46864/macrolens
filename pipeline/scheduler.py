"""Refresh only on explicit request, independently per series."""
from datetime import date, timedelta
import sqlite3

import config
from cache.db import init_db, upsert_series
from pipeline.fetch_fred import fetch_fred_series
from pipeline.fetch_market import fetch_yf_series


def _start_date(path, name, today):
    with sqlite3.connect(path) as conn:
        last = conn.execute("SELECT MAX(date) FROM series WHERE name=?", (name,)).fetchone()[0]
    if not last:
        return (today - timedelta(days=config.LOOKBACK_YEARS * 365)).isoformat()
    # Overlap to pick up recent revisions, even after months offline.
    return (date.fromisoformat(last) - timedelta(days=config.INCREMENTAL_DAYS)).isoformat()


def run_pipeline(path=config.DB_PATH):
    init_db(path)
    outcomes = {}
    for name in config.FRED_SERIES + config.YF_TICKERS:
        if name in config.FRED_SERIES and not config.FRED_API_KEY:
            outcomes[name] = "未配置 FRED 密钥"
            continue
        start = _start_date(path, name, date.today())
        try:
            if name in config.FRED_SERIES:
                s = fetch_fred_series(name, config.FRED_API_KEY, start)
            else:
                s = fetch_yf_series(name, start)
            if s.empty:
                outcomes[name] = "无新增记录，保留缓存"
                continue
            upsert_series(path, name, s)
            outcomes[name] = "已刷新"
        except Exception as exc:
            # Vendor exception messages may contain credential-bearing URLs.
            outcomes[name] = f"刷新失败（{type(exc).__name__}），保留缓存"
    return outcomes


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--daily", action="store_true", help="Refresh at 08:00 local time every day")
    if parser.parse_args().daily:
        from apscheduler.schedulers.blocking import BlockingScheduler
        scheduler = BlockingScheduler()
        scheduler.add_job(run_pipeline, "cron", hour=8, minute=0, max_instances=1)
        scheduler.start()
    else:
        print(run_pipeline())
