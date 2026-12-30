import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cache.db import read_series
from signals import LEVELS, STATES
import config


def render_detail(data, diff):
    start, end = diff["start"], diff["end"]
    old, new = data.rows(start), data.rows(end)
    for key in [c["key"] for c in diff["changes"]] + list(diff["excluded"]):
        a, b = old[key], new[key]
        def brief(row):
            if row.state != "ok":
                return STATES[row.state]
            return f"{row.raw:,.2f} {row.unit}"
        with st.expander(f"{b.label}　 {brief(a)}　→　{brief(b)}"):
            st.caption(f"{b.source}  /  {b.series}　·　{b.rule}　·　权重 {config.WEIGHTS[key]}")
            for row in (a, b):
                st.write(f"**{row.cutoff}**　{LEVELS[row.level]} · {row.detail}")
                st.caption(f"观测日 {row.observed or '—'}　·　{row.id}")
            if b.fetched:
                st.caption("最近抓取 " + b.fetched)
            since = str((pd.Timestamp(start) - pd.DateOffset(months=3)).date())
            s = read_series(data.path, b.series, since, end)
            if not s.empty:
                fig = go.Figure(go.Scatter(x=s.index, y=s.values, name=b.label,
                                           line=dict(color="#08776b", width=2.3)))
                bands = read_series(data.path, "USREC", end_date=end)
                left = None
                for stamp, v in bands.items():
                    if v and left is None:
                        left = stamp
                    if not v and left is not None:
                        if stamp >= pd.Timestamp(since):
                            fig.add_vrect(x0=max(left, pd.Timestamp(since)), x1=stamp,
                                          fillcolor="#dce3eb", opacity=.5, line_width=0)
                        left = None
                if left is not None:
                    fig.add_vrect(x0=max(left, pd.Timestamp(since)), x1=end,
                                  fillcolor="#dce3eb", opacity=.5, line_width=0)
                fig.add_vline(x=start, line_dash="dot", line_color="#a1b3bd")
                fig.update_layout(height=210, margin=dict(l=5,r=15,t=5,b=5),
                                  yaxis_title=b.unit, xaxis_range=[since, end])
                st.plotly_chart(fig, width="stretch", key=f"chart_{key}",
                                config={"displayModeBar":False})
            if not data.synthetic:
                st.link_button("打开数据源", "https://finance.yahoo.com/quote/%5EVIX/" if key=="equity"
                               else "https://fred.stlouisfed.org/series/" + b.series)
