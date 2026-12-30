"""Release checks for user-facing cases outside the original tuning set."""
import asyncio
import sqlite3

import pytest
import demo
from analysis import Context, Plan, ask, resolve_dates
from comparison import Research

BASE = Context(str(demo.START), str(demo.END))


@pytest.fixture
def research(tmp_path):
    db = tmp_path / "demo.db"
    demo.seed(db)
    return Research(db, True)


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("两个月前", "2025-04-30"),
        ("十一个月前", "2024-07-31"),
        ("上个月", "2025-05-31"),
        ("过去五个月", "2025-01-31"),
        ("与12个月前相比", "2024-06-30"),
        ("过去一年", "2024-06-30"),
    ],
)
def test_months(phrase, expected):
    assert resolve_dates(phrase + "的VIX变化", BASE).start == expected


@pytest.mark.parametrize(
    "question",
    [
        "2025-6-1 的 VIX",
        "2025-06-301 的 VIX",
        "2025-07-01 的 VIX",
        "今天天气多少度",
        "人民币汇率变化",
        "苹果股价是多少",
        "VIX 对比两个月前和三个月前",
        "VIX 和两周前比涨了多少？",
        "去掉 VIX 后评分是多少？",
    ],
)
def test_do_not_guess(research, question):
    reply = asyncio.run(ask(research, question, BASE))
    assert reply.status == "refused" and not reply.records


def test_no_unrequested_indicators(research):
    response = asyncio.run(ask(research, "比较信用利差与 M2 的变化", BASE))
    assert {r["key"] for r in response.records} == {"credit", "liquidity"}
    single = asyncio.run(ask(research, "美债收益率利差如何？", BASE))
    assert single.context.focus == "yield_curve"


def test_refusal_preserves_context(research):
    async def refuse(*args):
        return Plan(action="refuse", focus="all"), 1

    reply = asyncio.run(ask(research, "2025-01-30 的天气", BASE, "ollama", planner=refuse))
    assert reply.context == BASE


def test_demo_scope_and_rule_id(research, monkeypatch):
    import config

    alternate = Research(research.path, False)
    assert alternate.version != research.version
    monkeypatch.setitem(config.WEIGHTS, "credit", 2)
    updated = Research(research.path, True)
    assert updated.version != research.version


def test_invalid_monthly_reference_is_not_green(tmp_path):
    db = tmp_path / "broken.db"
    demo.seed(db)
    with sqlite3.connect(db) as con:
        con.execute("UPDATE series SET value=0 WHERE name='MANEMP' AND date='2025-05-01'")
    row = Research(db, True).rows(BASE.end)["real_economy"]
    assert row.state != "ok" and row.level is None


def test_past_point_and_treasury_maturity(research):
    snapshot = asyncio.run(ask(research, "两个月前 VIX 是多少？", BASE))
    assert snapshot.records[0]["cutoff"] == "2025-04-30"
    assert snapshot.records[0]["raw"] == 18
    curve = asyncio.run(ask(research, "10年期和2年期国债收益率差", BASE))
    assert curve.context.focus == "yield_curve" and curve.status == "ok"


@pytest.mark.parametrize("sparse", [True, False])
def test_download_includes_only_valid_values(tmp_path, sparse):
    import csv, io
    from export import evidence_csv

    path = tmp_path / "data.db"
    demo.seed(path, sparse)
    data = Research(path, True)
    diff = data.compare_periods(BASE.start, BASE.end)
    body = evidence_csv(data, diff).decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(body)))
    assert len(rows) == 6 and all(row["快照"] == data.version for row in rows)
    if sparse:
        assert all(not row["贡献分"] and not row["后期总分"] for row in rows)
        assert sum(not row["后期有效值"] for row in rows) == 2
    else:
        assert sum(float(row["贡献分"]) for row in rows) == pytest.approx(diff["delta"])
    with pytest.raises(ValueError):
        evidence_csv(data, dict(diff, version="another"))


def test_policy_and_display_share_thresholds(research, monkeypatch):
    import config

    monkeypatch.setitem(config.THRESHOLDS["credit"], "red", 7.5)
    row = Research(research.path, True).rows(BASE.end)["credit"]
    assert row.level == 1 and "7.5%" in row.rule


def test_interrupted_tool_does_not_move_the_conversation(research):
    async def fail(*args, **kwargs):
        raise TimeoutError

    reply = asyncio.run(ask(research, "2025-02-28 的 M2", BASE, transport=fail))
    assert reply.status == "fallback" and reply.context == BASE and not reply.records
