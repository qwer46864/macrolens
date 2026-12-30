"""Additional conversational checks with real context carry-over."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import demo
from comparison import Research
from analysis import ask, Context, LOCAL_MODEL

DIALOGUES = [
    [("请给出信用利差在 2025-03-31 的数值", "credit", "2.80"), ("这项指标的出处是什么？", "credit", "BAMLH0A0HYM2")],
    [("2025-03-31 至 2025-06-30，波动率变了多少？", "equity", "6.35"), ("它的最新读数是多少？", "equity", "27.00")],
    [("货币供应量和三个月前比较呢？", "liquidity", "档位未变"), ("核对一下它的来源", "liquidity", "M2SL")],
    [("帮我查下制造业就业人数", "real_economy", "13,000.00"), ("这个指标如何划分阈值？", "real_economy", "MANEMP")],
]


async def run():
    rows = []
    with TemporaryDirectory() as td:
        db = Path(td) / "holdout.db"
        demo.seed(db)
        data = Research(db, True)
        for dialogue in DIALOGUES:
            ctx = Context(str(demo.START), str(demo.END))
            for q, key, snippet in dialogue:
                a = await ask(data, q, ctx, "ollama")
                ok = (
                    a.status == "ok"
                    and a.context.focus == key
                    and snippet in a.text
                    and (ctx.end == a.context.end or "2025-03-31" in q)
                )
                rows.append(
                    dict(
                        question=q,
                        focus=a.context.focus,
                        passed=ok,
                        expected=snippet,
                        response=a.text,
                        ms=a.elapsed_ms,
                        tokens=a.tokens,
                    )
                )
                ctx = a.context
                print(q, ok, ctx, flush=True)
    out = Path(__file__).parent / "local" / "dialogues.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        json.dumps(
            dict(model=LOCAL_MODEL, version=data.version, turns=rows), ensure_ascii=False, indent=2
        )
        + "\n"
    )
    print(sum(r["passed"] for r in rows), "/", len(rows))
    if not all(r["passed"] for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(run())
