import asyncio
from pathlib import Path

import demo
from analysis import ask, Context
from comparison import Research
from evals.run import run


def test_offline_contract():
    report = asyncio.run(run("offline"))
    assert report["total"] == report["passed"] == 30
    assert report["correct_refusals"] == 2


def test_dates_and_snapshot_identity(tmp_path):
    db = tmp_path / "a.db"
    demo.seed(db)
    data = Research(db, True)
    demo.seed(tmp_path/"b.db")
    assert Research(tmp_path/"b.db", True).version == data.version
    initial = Context(str(demo.START),str(demo.END))
    for q in ("2025-02-29 的评分", "0001-01-01 的评分", "2025年1月的评分", "对比 2025-12-01 和 2025-01-01"):
        assert asyncio.run(ask(data, q, initial)).status == "refused"
    result = asyncio.run(ask(data,"查一下 2025-03-31 的信用利差",initial))
    followup = asyncio.run(ask(data,"它的来源呢？", result.context))
    assert followup.records[-1]["cutoff"] == "2025-03-31"
    assert followup.records[-1]["series"] == "BAMLH0A0HYM2"
