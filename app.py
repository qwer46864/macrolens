# app.py
import logging
from datetime import date, timedelta

import streamlit as st

import config
from cache.db import init_db, get_last_updated
from pipeline.scheduler import start_scheduler, run_pipeline
from signals import compute_all, recession_probability
from ui.overview import render_overview
from ui.detail import render_detail

logging.basicConfig(level=logging.INFO)

st.set_page_config(page_title="Recession Dashboard", page_icon="📉", layout="wide")

# Start scheduler once per process
if "scheduler_started" not in st.session_state:
    init_db(config.DB_PATH)
    if get_last_updated(config.DB_PATH, "T10Y2Y") is None:
        with st.spinner("First run: fetching 10 years of data (~30s)…"):
            run_pipeline()
    start_scheduler()
    st.session_state["scheduler_started"] = True

# Sidebar
st.sidebar.title("📉 Recession Dashboard")
range_map = {"2Y": 2, "5Y": 5, "10Y": 10, "Max": config.LOOKBACK_YEARS}
selected = st.sidebar.radio("Date range", list(range_map.keys()), index=1)
start_date = (date.today() - timedelta(days=range_map[selected] * 365)).isoformat()

if st.sidebar.button("🔄 Refresh now"):
    with st.spinner("Fetching latest data…"):
        run_pipeline()
    st.rerun()

last = get_last_updated(config.DB_PATH, "T10Y2Y") or "Never"
st.sidebar.caption(f"Last updated: {last[:10]}")

# Main
st.title("📉 Recession Signal Monitor")
results = compute_all(config.DB_PATH)
prob = recession_probability(results)
render_overview(results, prob)

st.markdown("### Indicator Detail")
_DETAILS = [
    ("yield_curve",  "Yield Curve (10Y–2Y)",   "T10Y2Y",        "%"),
    ("labor",        "Labor Market (ICSA)",     "ICSA",          "Initial Claims"),
    ("credit",       "Credit Spreads (HY OAS)", "BAMLH0A0HYM2",  "%"),
    ("liquidity",    "Liquidity (M2)",           "M2SL",          "Billions USD"),
    ("real_economy", "Real Economy (Mfg Emp)",   "MANEMP",        "Thousands"),
    ("leading",      "Leading Indicators (LEI)", "USSLIND",       "Index"),
    ("equity",       "Equity Volatility (VIX)",  "^VIX",          "VIX"),
]
for key, label, series_name, y_label in _DETAILS:
    render_detail(
        label=label,
        series_name=series_name,
        result=results[key],
        db_path=config.DB_PATH,
        start_date=start_date,
        y_label=y_label,
    )
