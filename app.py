# app.py
import logging
from datetime import date, timedelta

import streamlit as st

import config
from analysis import generate_analysis
from cache.db import init_db, get_last_updated
from pipeline.scheduler import start_scheduler, run_pipeline
from signals import compute_all, recession_probability
from ui.overview import render_overview
from ui.detail import render_detail

logging.basicConfig(level=logging.INFO)

st.set_page_config(page_title="经济衰退监控仪表盘", page_icon="📉", layout="wide")

# Start scheduler once per process
if "scheduler_started" not in st.session_state:
    init_db(config.DB_PATH)
    if get_last_updated(config.DB_PATH, "T10Y2Y") is None:
        with st.spinner("首次启动：正在拉取 10 年历史数据（约 30 秒）…"):
            run_pipeline()
    start_scheduler()
    st.session_state["scheduler_started"] = True

# Sidebar
st.sidebar.title("📉 经济衰退监控")
range_map = {"2年": 2, "5年": 5, "10年": 10, "最大": config.LOOKBACK_YEARS}
selected = st.sidebar.radio("时间范围", list(range_map.keys()), index=1)
start_date = (date.today() - timedelta(days=range_map[selected] * 365)).isoformat()

if st.sidebar.button("🔄 立即刷新"):
    with st.spinner("正在拉取最新数据…"):
        run_pipeline()
    st.session_state.pop("ai_analysis", None)
    st.rerun()

last = get_last_updated(config.DB_PATH, "T10Y2Y") or "从未"
st.sidebar.caption(f"最后更新：{last[:10]}")

# Main
st.title("📉 经济衰退信号监控")
results = compute_all(config.DB_PATH)
prob = recession_probability(results)
render_overview(results, prob)

# AI 分析（每次启动或刷新后生成一次，缓存在 session_state）
if "ai_analysis" not in st.session_state:
    with st.spinner("🤖 正在生成 AI 经济分析…"):
        st.session_state["ai_analysis"] = generate_analysis(results, prob)

with st.expander("🤖 GPT-4o 经济形势分析", expanded=True):
    st.markdown(st.session_state["ai_analysis"])

st.markdown("### 指标详情")
_DETAILS = [
    ("yield_curve",  "收益率曲线（10年-2年）", "T10Y2Y",        "%"),
    ("labor",        "劳动力市场（初请失业金）", "ICSA",         "初请失业金人数"),
    ("credit",       "信用利差（高收益债）",    "BAMLH0A0HYM2", "%"),
    ("liquidity",    "流动性（M2）",            "M2SL",          "十亿美元"),
    ("real_economy", "实体经济（制造业就业）",  "MANEMP",        "千人"),
    ("leading",      "领先指标（LEI）",         "USSLIND",       "指数"),
    ("equity",       "股市波动率（VIX）",       "^VIX",          "VIX"),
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
