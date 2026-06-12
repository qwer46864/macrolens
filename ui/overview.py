# ui/overview.py
import streamlit as st
import config
from signals.base import SignalResult

_LABELS = {
    "yield_curve":  "Yield Curve",
    "labor":        "Labor",
    "credit":       "Credit",
    "liquidity":    "Liquidity",
    "real_economy": "Real Economy",
    "leading":      "Leading",
    "equity":       "Equity",
}


def render_overview(results: dict[str, SignalResult], prob: float) -> None:
    if prob >= config.RECESSION_PROB_RED:
        color, emoji = "red", "🔴"
    elif prob >= config.RECESSION_PROB_YELLOW:
        color, emoji = "orange", "🟡"
    else:
        color, emoji = "green", "🟢"

    st.markdown(f"## {emoji} Recession Probability: **:{color}[{prob:.0f}%]**")
    st.progress(int(prob))
    st.divider()

    cols = st.columns(7)
    for col, (key, result) in zip(cols, results.items()):
        with col:
            st.metric(label=_LABELS[key], value=result.emoji, help=result.description)
