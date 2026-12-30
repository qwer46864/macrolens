# ui/overview.py
import streamlit as st
import config
from signals.base import SignalResult

_LABELS = {
    "yield_curve":  "收益率曲线",
    "labor":        "劳动力市场",
    "credit":       "信用利差",
    "liquidity":    "流动性",
    "real_economy": "实体经济",
    "leading":      "领先指标",
    "equity":       "股市波动率",
}


def render_overview(results: dict[str, SignalResult], prob: float) -> None:
    if prob >= config.RECESSION_PROB_RED:
        color, emoji = "red", "🔴"
    elif prob >= config.RECESSION_PROB_YELLOW:
        color, emoji = "orange", "🟡"
    else:
        color, emoji = "green", "🟢"

    st.markdown(f"## {emoji} 衰退概率：**:{color}[{prob:.0f}%]**")
    st.progress(int(prob))
    st.divider()

    cols = st.columns(7)
    for col, (key, result) in zip(cols, results.items()):
        with col:
            st.metric(label=_LABELS[key], value=result.emoji, help=result.description)
