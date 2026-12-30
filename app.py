"""MacroLens · Streamlit workspace."""
import asyncio
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from importlib.util import find_spec
import sqlite3
import tempfile

import streamlit as st

from analysis import ask, Context, SUGGESTIONS, LOCAL_MODEL
from comparison import Research, prior_months
from cache.db import init_db
from export import evidence_csv
import config
import demo
from ui.detail import render_detail
from ui.overview import render_overview, reports

st.set_page_config(page_title="MacroLens · 宏观风险分析", page_icon="◩", layout="wide")
st.html(config.ROOT_DIR / "ui/style.css")
state = st.session_state


def refresh_view(source):
    tmp = tempfile.TemporaryDirectory(prefix="macrolens-")
    path = Path(tmp.name) / "snapshot.db"
    if source == "本地缓存":
        if config.DB_PATH.exists():
            with closing(sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)) as src:
                with closing(sqlite3.connect(path)) as dst:
                    src.backup(dst)
        else:
            init_db(path)
    else:
        demo.seed(path, source == "缺数样例")
    state.dataset = Research(path, source != "本地缓存")
    state.tmp = tmp
    state.source_name = source
    state.snapshot_time = datetime.now().strftime("%H:%M:%S")
    state.history = []


brand, picker = st.columns([1.35, 1], vertical_alignment="center")
with brand:
    st.html(
        """<div class="ml brand"><div class="logo"><i style="height:9px"></i>
        <i style="height:19px"></i><i style="height:14px"></i></div>MacroLens
        <small>美国宏观风险分析</small></div>"""
    )
with picker:
    source = st.segmented_control(
        "数据来源",
        ["完整样例", "缺数样例", "本地缓存"],
        default="完整样例",
        width="stretch",
        label_visibility="collapsed",
    )
    source = source or "完整样例"
if state.get("source_name") != source:
    refresh_view(source)
    state.pop("report", None)

if source == "本地缓存" and not all(find_spec(m) for m in ("fredapi", "yfinance")):
    st.info("轻量安装可查看本地缓存。联网更新需安装完整依赖：pip install -r requirements.txt")
elif source == "本地缓存":
    with st.expander("数据更新 · 仅在手动刷新时访问 FRED 和 Yahoo Finance", expanded=not config.DB_PATH.exists()):
        if not config.FRED_API_KEY:
            st.info("未配置 FRED_API_KEY，刷新时仅请求 VIX。")
        if st.button("刷新本地数据", icon=":material/sync:"):
            from pipeline.scheduler import run_pipeline

            with st.spinner("正在逐项更新，旧数据将保留至刷新结束…"):
                state.report = run_pipeline()
                refresh_view(source)
        if state.get("report"):
            st.json(state.report)
        st.caption("刷新后重新冻结快照并清空上轮问答，历史修订值可能改变。")

data = state.dataset
limit = demo.END if data.synthetic else date.today()
c1, c2, c3, c4 = st.columns([1, 1, 1, 1.22], vertical_alignment="bottom")
with c1:
    end = st.date_input(
        "观测截止日",
        limit,
        min_value=date(2000, 1, 2),
        max_value=limit,
        key=f"end_{source}",
        format="YYYY-MM-DD",
    )
with c2:
    period = st.selectbox("对比周期", ["1 个月", "3 个月", "6 个月", "12 个月", "自定义"], index=1)
with c3:
    if period == "自定义":
        start = st.date_input(
            "对照日",
            prior_months(end),
            min_value=date(1999, 1, 1),
            max_value=limit,
            key=f"start_{source}",
        )
    else:
        start = prior_months(end, int(period.split()[0]))
        st.text_input("对照日", str(start), disabled=True)
with c4:
    modes = {"离线规则 · 无模型": "offline"}
    if find_spec("agentscope") and find_spec("mcp"):
        modes["本机 Qwen · MCP"] = "ollama"
        if config.OPENAI_API_KEY:
            modes["OpenAI · 联网"] = "openai"
    mode = modes[st.selectbox("问答方式", list(modes))]
if mode == "openai":
    st.info("发送时，问题和上一轮指标名将交给 OpenAI，可能产生 API 费用。")
if start >= end:
    st.warning("请选择早于观测截止日的对照日。")
    st.stop()
context = Context(str(start), str(end))
if state.get("settings") != (context, mode, data.version):
    state.history = []
    state.settings = (context, mode, data.version)
diff = data.compare_periods(str(start), str(end))
render_overview(diff)
tag = "合成数据 · 仅供演示" if data.synthetic else "本地缓存 · 按当前版本回看"
st.caption(f"{tag}　｜　{start} → {end}　｜　评分反映规则触发程度，不能解读为衰退概率。")
left, right = st.columns([1.12, 1], gap="medium")
with left:
    with st.container(border=True, key="panel_details"):
        label, download = st.columns([2, 1], vertical_alignment="center")
        label.html(
            '<div class="ml side-title">指标证据</div><div class="ml note">展开查看观测日、阈值与历史走势</div>'
        )
        download.download_button(
            "导出证据 CSV",
            evidence_csv(data, diff),
            file_name=f"MacroLens-{start}-{end}-{data.version}.csv",
            mime="text/csv",
            icon=":material/download:",
            on_click="ignore",
            width="stretch",
        )
        render_detail(data, diff)

with right:
    with st.container(border=True, key="panel_chat"):
        title, clear = st.columns([3, 1], vertical_alignment="center")
        title.html('<div class="ml side-title">分析助手</div>')
        if clear.button("重置", key="reset", width="stretch"):
            state.history = []
        if mode == "offline":
            st.caption("本地规则解析预设问题和关键词，实时计算结果。")
        elif mode == "ollama":
            st.caption("本机 Ollama · " + LOCAL_MODEL)
        latest = st.container()
        clicked = None
        choices = list(SUGGESTIONS)
        if diff["delta"] is None:
            choices[0] = "对比两期评分，哪些指标被排除？"
        elif period != "3 个月" or diff["delta"] <= 0:
            choices[0] = "对比两期评分，哪些指标发生变化？"
        if not data.synthetic or end != demo.END:
            choices[-1] = "M2 对评分变化的贡献是多少？"
        for q in choices:
            if st.button(q, width="stretch"):
                clicked = q
        typed = st.chat_input("问一个指标，或用 YYYY-MM-DD 指定日期", max_chars=400)
        if clicked or typed:
            q = clicked or typed
            # Presets refer to the visible dashboard. Typed follow-ups use dialogue dates.
            previous = context if clicked or not state.history else state.history[-1][1].context
            with st.spinner("正在核对观测记录…"):
                reply = asyncio.run(ask(data, q, previous, mode))
            state.history = (state.history + [(q, reply)])[-6:]
        for i, (q, reply) in enumerate(reversed(state.history)):
            if i == 0:
                box = latest
            else:
                box = st.expander(f"上一轮 · {q[:32]}")
            with box:
                st.text(q)
                st.caption(f"本次问答截止 {reply.context.end}　·　对照 {reply.context.start}")
                if (reply.context.start, reply.context.end) != (context.start, context.end):
                    st.info("此回答使用对话中的日期，页面图表与 CSV 仍按上方日期展示。")
                st.markdown(reply.text)
                with st.expander(f"调用与证据 · {reply.elapsed_ms} ms"):
                    st.caption(
                        f"快照 {reply.version} · {state.snapshot_time}　|　{reply.mode}"
                        f"　|　Tokens {reply.tokens if reply.tokens is not None else '—'}"
                    )
                    st.json(reply.trace, expanded=2)
                    st.json(reply.records, expanded=False)
with st.expander("评测报告 · 离线规则与本机模型"):
    reports()
with st.expander("评分方法与适用范围"):
    st.write(
        "各项正常、关注、高位分别记 0、1、2。共同可用指标的加权平均等级乘以 50 得到评分。"
        "分项贡献等于该项等级变化乘以权重，再除以共同权重并乘以 50。评分变化不能证明经济因果关系。"
    )
    st.write(
        "观测日距离截止日超过日频 7 天、周频 14 天或月频 75 天时排除该项。"
        "共同权重低于 80% 时暂停总分对比。USSLIND 自 2020 年 2 月后无新观测，仅保留历史说明。"
    )
    st.caption("历史比较使用现有缓存的观测日期，不还原当时发布版本。权重和阈值为演示规则。")
st.caption(f"MacroLens　/　{config.RULE_VERSION}　·　快照 {data.version}　·　加载于 {state.snapshot_time}")
