import json
from pathlib import Path
import streamlit as st

import config


def render_overview(diff):
    coverage = diff["coverage"]
    after, before = diff["after"], diff["before"]
    if after is None:
        headline, subtitle = "暂停对比", f"共同覆盖率低于 {config.MIN_COVERAGE:.0%}"
    else:
        headline = f"{after:.2f}<small>/ 100</small>"
        subtitle = f'上期 {before:.2f} 分　<b>变化 {diff["delta"]:+.2f} 分</b>'
    rows = []
    values = {c["key"]: c["points"] for c in diff["changes"]}
    limit = max([abs(v or 0) for v in values.values()] + [1])
    for k in [*values, *diff["excluded"]]:
        v = values.get(k)
        color = "#c7663a" if (v or 0) > 0 else "#08776b" if v else "#8b9ca5"
        number = ("排除" if k not in values else "—") if v is None else (f"{v:+.2f}" if v else "0.00")
        width = 49 * abs(v or 0) / limit
        left = 50 - width if (v or 0) < 0 else 50
        rows.append(
            f"""<div class="row"><span>{config.SERIES[k][1]}</span>
            <div class="bar"><i style="left:{left}%;width:{width}%;background:{color}"></i></div>
            <b style="color:{color}">{number}</b></div>"""
        )
    st.html(
        f"""<div class="ml hero">
    <div class="score">
        <div class="kicker">宏观风险评分　/　按共同指标重算</div>
        <div class="big">{headline}</div>
        <div class="meta">{subtitle}</div>
        <div style="margin-top:24px">
        <div class="meta"><span>可比覆盖率 · {len(values)} / 6 项</span><b>{coverage:.2%}</b></div>
        <div class="meter"><div style="width:{coverage*100}%"></div></div></div>
    </div>
    <div class="drivers">
        <div class="meta"><strong>评分变化归因</strong><span>← 降低　｜　拉高 →　单位：分</span></div>
        {''.join(rows)}
    </div></div>"""
    )
    if after is not None:
        movers = [c for c in diff["changes"] if c["points"]]
        notes = []
        for item in movers[:2]:
            direction = "拉高" if item["points"] > 0 else "拉低"
            label = config.SERIES[item["key"]][1]
            notes.append(f'{label}{direction}评分 {abs(item["points"]):.2f} 分')
        if len(movers) > 2:
            notes.append(f"另有 {len(movers)-2} 项变动")
        stable = len(values) - len(movers)
        if stable:
            notes.append(f"{stable} 项指标的风险档位未变")
        st.html('<div class="ml takeaway"><b>对比摘要</b>' + "，".join(notes) + "。</div>")
    if diff["excluded"]:
        names = "、".join(config.SERIES[k][1] for k in diff["excluded"])
        st.warning(
            f"两期未同时满足数据要求，已排除{names}。" + ("覆盖不足，仅列单项观测。" if after is None else "两期按剩余指标的共同权重计算。")
        )


def reports():
    folder = Path(__file__).resolve().parents[1] / "evals" / "reports"
    for name, label in [
        ("offline", "离线规则"),
        ("ollama", "本机模型 + MCP"),
        ("ollama-baseline", "本机模型 · 首轮基线"),
    ]:
        path = folder / (name + ".json")
        if not path.exists():
            continue
        report = json.loads(path.read_text())
        st.markdown(f'**{label}　{report["passed"]} / {report["total"]}**')
        st.caption(
            f'{report["generated"][:10]} · {report["model"] or "无模型"} · 常规 {report["regular_passed"]}/{report["regular_total"]}'
            f' · 含 {report["injected"]} 个故障注入用例 · 常规中位耗时 {report["median_ms"]} ms'
        )
        errors = [
            f'#{row["id"]} {row["category"]} · {", ".join(row["failed"])}'
            for row in report["cases"]
            if not row["passed"]
        ]
        if errors:
            st.text("　".join(errors))
