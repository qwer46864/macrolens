# ui/detail.py
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cache.db import read_series
from signals.base import SignalResult

_NBER_COLOR = "rgba(180,180,180,0.3)"


def _nber_bands(db_path: Path, start: str) -> list[tuple[str, str]]:
    usrec = read_series(db_path, "USREC", start_date=start)
    if usrec.empty:
        return []
    periods: list[tuple[str, str]] = []
    in_rec, rec_start = False, ""
    for idx, val in usrec.items():
        if val == 1 and not in_rec:
            in_rec, rec_start = True, str(idx.date())
        elif val == 0 and in_rec:
            in_rec = False
            periods.append((rec_start, str(idx.date())))
    if in_rec:
        periods.append((rec_start, str(pd.Timestamp.today().date())))
    return periods


def render_detail(
    label: str,
    series_name: str,
    result: SignalResult,
    db_path: Path,
    start_date: str,
    y_label: str = "",
) -> None:
    with st.expander(f"{result.emoji} {label}  —  {result.description}", expanded=False):
        s = read_series(db_path, series_name, start_date=start_date)
        if s.empty:
            st.warning("No cached data for this series.")
            return

        fig = go.Figure()
        for r0, r1 in _nber_bands(db_path, start_date):
            fig.add_vrect(x0=r0, x1=r1, fillcolor=_NBER_COLOR, line_width=0,
                          annotation_text="Recession", annotation_position="top left")

        fig.add_trace(go.Scatter(x=s.index, y=s.values, mode="lines",
                                 name=series_name, line={"width": 2}))
        median = float(s.median())
        fig.add_hline(y=median, line_dash="dot", line_color="gray",
                      annotation_text=f"Median: {median:.2f}",
                      annotation_position="bottom right")
        fig.update_layout(yaxis_title=y_label or series_name,
                          margin={"l": 40, "r": 20, "t": 20, "b": 40},
                          height=300, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
