"""Compare the legacy summary prompt and today's evidence path on ONE fixture."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from openai import AsyncOpenAI

import demo
from analysis import ask, Context, LOCAL_MODEL
from comparison import Research


async def run(data):
    end = str(demo.END)
    snapshot = data.get_snapshot(end)
    texts = ["正常", "警告", "危险"]
    summary = [f'衰退概率综合评分：{snapshot["score"]:.0f}%\n', "各指标当前状态："]
    for row in snapshot["rows"].values():
        summary.append(f'- {row["label"]}（{texts[row["level"]]}）：{row["detail"]}')
    payload = "\n".join(summary)
    prompt = f"""你是一位宏观经济分析师，正在查看以下美国经济衰退监控仪表盘数据：

{payload}

请用中文，用 300 字左右，分析：
1. 当前经济形势总体判断
2. 主要积极因素和潜在风险点
3. 近期最需要关注的 1~2 个指标及理由

语言简洁专业，避免废话。"""
    async with AsyncOpenAI(
        api_key="ollama", base_url="http://127.0.0.1:11434/v1", timeout=45, max_retries=0
    ) as client:
        t0 = perf_counter()
        old = await client.chat.completions.create(
            model=LOCAL_MODEL,
            temperature=0,
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}],
        )
        elapsed = round(1000 * (perf_counter() - t0))
    question = "当前评分和各项指标的状态如何？"
    answer = await ask(data, question, Context(str(demo.START), end), "ollama")
    return dict(
        model=LOCAL_MODEL,
        fixture="demo-v1",
        version=data.version,
        legacy_prompt=prompt,
        legacy_ms=elapsed,
        legacy=old.choices[0].message.content,
        question=question,
        current_ms=answer.elapsed_ms,
        current=answer.text,
        references=answer.records,
    )


if __name__ == "__main__":
    with TemporaryDirectory() as td:
        db = Path(td) / "demo.db"
        demo.seed(db)
        report = asyncio.run(run(Research(db, True)))
        out = Path(__file__).parent / "local" / "snapshot.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(report["legacy"], report["legacy_ms"], report["current"], report["current_ms"])
