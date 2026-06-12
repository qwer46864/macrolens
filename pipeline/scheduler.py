# pipeline/scheduler.py
import logging
from datetime import date, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

import config
from cache.db import init_db, upsert_series, get_last_updated
from pipeline.fetch_fred import fetch_all_fred
from pipeline.fetch_market import fetch_all_yf

logger = logging.getLogger(__name__)


def _start_date() -> str:
    last = get_last_updated(config.DB_PATH, config.FRED_SERIES[0])
    if last:
        return (date.today() - timedelta(days=config.INCREMENTAL_DAYS)).isoformat()
    return (date.today() - timedelta(days=config.LOOKBACK_YEARS * 365)).isoformat()


def run_pipeline() -> None:
    logger.info("Pipeline run started")
    init_db(config.DB_PATH)
    start = _start_date()

    if config.FRED_API_KEY:
        try:
            for name, s in fetch_all_fred(config.FRED_SERIES, config.FRED_API_KEY, start).items():
                if not s.empty:
                    upsert_series(config.DB_PATH, name, s)
        except Exception as exc:
            logger.error("FRED fetch failed: %s", exc)
    else:
        logger.warning("FRED_API_KEY not set — skipping FRED fetch")

    try:
        for ticker, s in fetch_all_yf(config.YF_TICKERS, start).items():
            if not s.empty:
                upsert_series(config.DB_PATH, ticker, s)
    except Exception as exc:
        logger.error("Yahoo Finance fetch failed: %s", exc)

    logger.info("Pipeline run complete")


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        run_pipeline,
        trigger="cron",
        hour=config.UPDATE_HOUR,
        minute=0,
        id="daily_pipeline",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started — daily at %02d:00", config.UPDATE_HOUR)
    return scheduler
