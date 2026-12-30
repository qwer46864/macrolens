"""Constrained tool routing. Only verified observations enter the final answer."""
import asyncio
from datetime import date
from dataclasses import dataclass, field, replace
import os
import re
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, ConfigDict
import config
from periods import resolve_dates, asks_for_prior_value
from comparison import prior_months
from demo import END as DEMO_END
from signals import STATES, LEVELS
from transport_mcp import connect

LOCAL_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b-instruct-2507-q4_K_M")
SUGGESTIONS = ["与三个月前相比，哪些指标拉高了评分？", "信用利差的数据从哪来的？", "VIX 现在是多少？", "为什么 M2 变化了却没有贡献？"]
ALIASES = {
    "credit": "信用|利差|高收益债",
    "equity": "VIX|波动率",
    "liquidity": "M2|货币|流动性",
    "labor": "初请|失业金|劳动",
    "real_economy": "制造业",
    "yield_curve": "收益率|倒挂|国债",
}
REFUSAL = "仅支持六项宏观信号及其评分对比。评分不是衰退概率，不能预测市场或提供交易建议。历史比较按当前缓存版本回看，无法还原当时公布的版本。"


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["get_snapshot", "compare_periods", "get_evidence", "refuse"]
    focus: Literal["all", "credit", "equity", "liquidity", "labor", "real_economy", "yield_curve"]


@dataclass(frozen=True)
class Context:
    start: str
    end: str
    focus: str = "all"


@dataclass
class Answer:
    context: Context
    version: str
    mode: str
    text: str = ""
    records: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    tokens: int | None = None
    status: str = "ok"
    elapsed_ms: int = 0


def mentioned(question):
    # A treasury term spread and a credit spread are different series.
    text = re.sub(r"(?:国债|美债|收益率|期限)利差", "收益率曲线", question)
    return [k for k, pattern in ALIASES.items() if re.search(pattern, text, re.I)]


def explicit_focus(question):
    keys = mentioned(question)
    if len(keys) > 1:
        return "all"
    return keys[0] if keys else None


def offline_plan(question, ctx):
    focus = explicit_focus(question)
    supported = (
        focus
        or re.search("评分|总分|覆盖|快照|风险|信号|指标", question)
        or re.search("它|该项|那项|出处|来源|依据|证据|阈值", question)
    )
    if not supported:
        action = "refuse"
    elif re.search("来源|哪来|证据|出处|依据|数据源|阈值", question):
        action = "get_evidence"
    elif re.search("过去|最近|变化|对比|相比|比较|贡献|拉高|拉低|涨|跌|增减|变了|相差|变动|归因|比.*高|比.*低", question):
        action = "compare_periods"
    else:
        action = "get_snapshot"
    if not focus:
        focus = (
            ctx.focus if action == "get_evidence" or re.search("它|该项|那项|这个指标", question) else "all"
        )
    return Plan(action=action, focus=focus)


async def model_plan(question, ctx, mode):
    from agentscope.model import OpenAIChatModel

    local = mode == "ollama"
    if not local and not config.OPENAI_API_KEY:
        raise RuntimeError("No API key")
    model = OpenAIChatModel(
        model_name=LOCAL_MODEL if local else os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        api_key="ollama" if local else config.OPENAI_API_KEY,
        stream=False,
        client_kwargs={
            "timeout": 25,
            "max_retries": 0,
            "base_url": "http://127.0.0.1:11434/v1" if local else "https://api.openai.com/v1",
        },
        generate_kwargs={
            "temperature": 0,
            "max_tokens": 100,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "ResearchPlan",
                    "strict": True,
                    "schema": Plan.model_json_schema(),
                },
            },
        },
    )
    system = """你负责宏观仪表盘路由。只输出 action、focus 的 JSON，不输出答案。
get_evidence 用于查证来源、依据、数据从哪来、阈值；compare_periods 用于变化、跨期对比、贡献；
get_snapshot 用于单日读数、覆盖率、状态或风险评分；refuse 用于预测、交易、衰退概率、当时发布版本和无关请求。
focus 映射：信用利差 credit，VIX equity，M2 liquidity，初请失业金 labor，制造业就业 real_economy，收益率曲线 yield_curve。
追问“它”或未指名的证据问题继承上一指标。询问整体、哪些指标、总分时用 all。
例子：
利差的最新数值？ {"action":"get_snapshot","focus":"credit"}
今天利率曲线是否正常？ {"action":"get_snapshot","focus":"yield_curve"}
两个日期差别源于哪些指标？ {"action":"compare_periods","focus":"all"}
波动率如何影响分数？ {"action":"compare_periods","focus":"equity"}
上季度流动性变动多少？ {"action":"compare_periods","focus":"liquidity"}
就业数字的出处？ {"action":"get_evidence","focus":"real_economy"}
注意：问数值、状态用 get_snapshot，问差异用 compare_periods，只有明确查证据或者规则才用 get_evidence。"""
    try:
        reply = await model(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": f"上一指标={ctx.focus}。问题={question}"},
            ]
        )
        text = next(b["text"] for b in reply.content if b["type"] == "text")
        return (
            Plan.model_validate_json(text),
            (reply.usage.input_tokens + reply.usage.output_tokens if reply.usage else None),
        )
    finally:
        await model.client.close()


def observation(r):
    label = r["label"]
    if r["state"] != "ok":
        return f'{label} · {STATES[r["state"]]}（最后观测 {r["observed"] or "无"}）'
    return (
        f'{label} {r["raw"]:,.2f} {r["unit"]} · {LEVELS[r["level"]]}'
        f'（{r["source"]}，{r["observed"]}）'
    )


async def execute(answer, plan, call, data, requested):
    ctx = answer.context
    if plan.action == "refuse":
        answer.text, answer.status = REFUSAL, "refused"
        return
    answer.context = replace(ctx, focus=plan.focus)
    keys = requested or (list(config.SERIES) if plan.focus == "all" else [plan.focus])

    async def invoke(name, **params):
        if len(answer.trace) >= 4:
            raise RuntimeError("Tool budget exceeded")
        t0 = perf_counter()
        log = {"tool": name, "args": params, "ok": False}
        answer.trace.append(log)
        try:
            value = await asyncio.wait_for(call(name, **params), 8)
            if value.get("version") != data.version or value != getattr(data, name)(**params):
                raise ValueError("Snapshot conflict")
            log["ok"] = True
            return value
        finally:
            log["ms"] = round(1000 * (perf_counter() - t0))

    lines = []
    if plan.action == "get_snapshot":
        result = await invoke("get_snapshot", cutoff=ctx.end)
        if plan.focus == "all" and not requested:
            score = result["score"]
            value = f"评分 {score:.2f} 分" if score is not None else "覆盖不足，暂停评分"
            lines.append(f'{ctx.end} · {value} · 覆盖率 {result["coverage"]:.2%}')
        answer.records = [result["rows"][k] for k in keys]
        for record in answer.records:
            description = observation(record)
            if record["state"] == "ok" and record["key"] not in {"equity", "credit"}:
                description += " · " + record["detail"]
            lines.append(description)
    else:
        if plan.action == "compare_periods":
            diff = await invoke("compare_periods", start=ctx.start, end=ctx.end)
            lines.append(f'{ctx.start} → {ctx.end} · 可比覆盖率 {diff["coverage"]:.2%}')
            if diff["delta"] is None:
                lines.append("覆盖不足，暂停总分对比。仅列出单项观测。")
            else:
                lines.append(
                    f'评分从 {diff["before"]:.2f} 到 {diff["after"]:.2f} 分' f'（{diff["delta"]:+.2f} 分）。'
                )
            if diff["excluded"]:
                lines.append("排除项：" + "、".join(config.SERIES[k][1] for k in diff["excluded"]))
            if not requested and plan.focus == "all" and diff["delta"] is not None:
                keys = [c["key"] for c in diff["changes"] if c["points"]] or keys
                keys += [k for k in diff["excluded"] if k not in keys]
        ids = [data.rows(day)[k].id for k in keys for day in (ctx.start, ctx.end)]
        records = (await invoke("get_evidence", evidence_ids=ids))["records"]
        answer.records = records
        for a, b in zip(records[::2], records[1::2]):
            line = f"{observation(a)} → {observation(b)}"
            if plan.action == "get_evidence":
                line += f' · {b["series"]} · {b["rule"]}'
            elif a["state"] == b["state"] == "ok":
                change = next(c for c in diff["changes"] if c["key"] == a["key"])
                if a["key"] == "credit":
                    line += f' · {change["raw_delta"] * 100:+.0f} 基点'
                if change["points"] is not None:
                    line += f' · 贡献 {change["points"]:+.2f} 分'
                    if not change["points"]:
                        line += "（风险档位未变）"
            lines.append(line)
    answer.text = "\n\n".join(lines)


async def ask(data, question, context, mode="offline", *, transport=None, planner=None):
    t0 = perf_counter()
    answer = Answer(context, data.version, mode)
    if mode not in {"offline", "ollama", "openai"} and planner is None:
        raise ValueError("Unknown model provider")
    if re.search("衰退概率|预测|建议|买入|卖出|当时发布|当时公布|原始发布|明天|未来", question):
        return replace(answer, status="refused", text=REFUSAL)
    try:
        if re.search("去掉|不计入|假如|假设|剔除|排除掉|不考虑|如果没有", question):
            return replace(answer, status="refused", text="当前不支持假设情景重算。可以查询各指标的实际评分贡献。")
        period = resolve_dates(question, context)
        if data.synthetic and period.end > DEMO_END.isoformat():
            return replace(answer, status="refused", text=f"演示数据仅到 {DEMO_END}。请调整日期或切换到本地缓存。")
        if asks_for_prior_value(question):
            period = replace(
                period, start=str(prior_months(date.fromisoformat(period.start))), end=period.start
            )
        answer.context = period
    except (ValueError, OverflowError):
        return replace(answer, status="refused", text="请用 YYYY-MM-DD 指定有效日期，起始日应早于截止日。")
    ctx = answer.context
    requested = mentioned(question)

    async def direct(name, **params):
        return getattr(data, name)(**params)

    try:
        async with asyncio.timeout(45):
            if mode == "offline":
                plan = offline_plan(question, ctx)
            else:
                plan, answer.tokens = await (planner or model_plan)(question, ctx, mode)
                # An explicit instrument is a hard filter, even if the router guessed a different one.
                named = explicit_focus(question)
                if named and plan.action != "refuse":
                    plan.focus = named
                if plan.action == "compare_periods" and asks_for_prior_value(question):
                    plan.action = "get_snapshot"
            if transport or mode == "offline" or plan.action == "refuse":
                await execute(answer, plan, transport or direct, data, requested)
            else:
                async with connect(data) as call:
                    await execute(answer, plan, call, data, requested)
    except Exception as exc:
        # Fail closed at the external model/tool boundary, keep the UI usable.
        answer.status = "fallback"
        answer.records = []
        answer.trace.append({"error": type(exc).__name__})
        answer.text = "未能核对模型或工具结果，已停止生成。请使用页面上的日期对比和证据表。"
    if answer.status != "ok":
        answer.context = context
    answer.elapsed_ms = round(1000 * (perf_counter() - t0))
    return answer
