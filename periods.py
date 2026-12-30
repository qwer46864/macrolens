"""Resolve explicit dates and calendar lookbacks before routing a question."""
from datetime import date
from dataclasses import replace
import re

from comparison import prior_months

_ISO = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
_COUNT = r"[0-9零一二两三四五六七八九十百]+"
_OFFSET = re.compile(rf"(?:(?:过去|最近|近)\s*({_COUNT})个?(月|年)|({_COUNT})个?(月|年)前|上个?月|去年同期)")
_UNSUPPORTED = re.compile(
    rf"\d{{4}}[-./年]|{_COUNT}个?(?:月|年(?!期)|周|天|日|星期|季度)(?:以前|之前|前|后|内)?"
    r"|去年|上周|昨天|昨日|上个?季度|下个月|上个星期|前天"
)
NUMERALS = {s: i for i, s in enumerate("零一二三四五六七八九")}
NUMERALS["两"] = 2


def _quantity(raw):
    if raw.isdecimal():
        return int(raw)
    if raw in NUMERALS:
        return NUMERALS[raw]
    if re.fullmatch("[一二三四五六七八九]?十[一二三四五六七八九]?", raw):
        left, right = raw.split("十")
        return 10 * NUMERALS.get(left, 1) + NUMERALS.get(right, 0)
    raise ValueError("请用数字指定周期，例如 3 个月前。")


def resolve_dates(question, ctx):
    dates = _ISO.findall(question)
    remaining = _ISO.sub(" ", question).replace("10年-2年", "收益率曲线")
    matches = list(_OFFSET.finditer(remaining))
    if (
        len(dates) > 2
        or len(matches) > 1
        or (len(dates) == 2 and matches)
        or _UNSUPPORTED.search(_OFFSET.sub(" ", remaining))
    ):
        raise ValueError("请用 YYYY-MM-DD 指定日期，或只选一个回看周期。")
    if any(not 1900 <= date.fromisoformat(d).year <= 2200 for d in dates):
        raise ValueError("日期超出范围")
    end = date.fromisoformat(dates[-1] if dates else ctx.end)
    if len(dates) == 2:
        start = date.fromisoformat(dates[0])
    elif matches:
        a, u, b, v = matches[0].groups()
        count = _quantity(a or b or "1")
        months = count * (12 if (u or v) == "年" or matches[0][0] == "去年同期" else 1)
        if not 1 <= months <= 120:
            raise ValueError("月数超出范围")
        start = prior_months(end, months)
    elif dates:
        start = prior_months(end)
    else:
        start = date.fromisoformat(ctx.start)
    if start >= end or end > date.today():
        raise ValueError("日期范围无效")
    return replace(ctx, start=str(start), end=str(end))


def asks_for_prior_value(question):
    """A single point in the past differs from a range ending today."""
    return bool(_OFFSET.search(question)) and not re.search(
        r"对比|变化|变动|相比|比较|提升|贡献|拉高|拉低|涨|跌|比.*[高低]|过去|最近|近\d", question
    )
