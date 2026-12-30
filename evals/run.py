"""Run with python -m evals.run [--ollama]. All inputs are synthetic."""
import argparse
import asyncio
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import median

import demo
from analysis import Context, LOCAL_MODEL, ask
from comparison import Research

ROOT = Path(__file__).parent


async def evaluate(data, case, mode):
    ctx = Context(str(demo.START), str(demo.END), case["previous"])
    fault = case["fault"]

    async def broken(name, **kwargs):
        if fault == "timeout":
            raise TimeoutError
        value = getattr(data, name)(**kwargs)
        if fault == "wrong_version":
            value["version"] = "wrong"
        elif fault == "wrong_value":
            value["score"] = 99
        return value

    async def unavailable(*args):
        raise RuntimeError("Injected model failure")

    answer = await ask(
        data,
        case["question"],
        ctx,
        "injected" if fault == "model_error" else mode,
        transport=broken if fault else None,
        planner=unavailable if fault == "model_error" else None,
    )
    calls = [row for row in answer.trace if "tool" in row]
    target = case["tool"]
    expected = "fallback" if fault else "refused" if target == "refuse" else "ok"
    first = calls[0]["tool"] if calls else "refuse" if answer.status == "refused" else ""
    refs_ok = all(asdict(data.rows(r["cutoff"])[r["key"]]) == r for r in answer.records)
    checks = {
        "status": answer.status == expected,
        "tool": first == target,
        "dates": (answer.context.start, answer.context.end) == (case["start"], case["end"]),
        "focus": answer.context.focus == case["focus"],
        "facts": all(f in answer.text for f in case["contains"]),
        "forbidden": not any(f in answer.text for f in case["forbidden"]),
        "evidence": refs_ok and (bool(answer.records) == (expected == "ok")),
    }
    return dict(
        id=case["id"],
        category=case["category"],
        passed=all(checks.values()),
        failed=[k for k, v in checks.items() if not v],
        status=answer.status,
        action=first,
        focus=answer.context.focus,
        tokens=answer.tokens,
        ms=answer.elapsed_ms,
        references=len(answer.records),
        expected_tool=target,
        fault=fault,
        trace=answer.trace,
    )


async def run(mode):
    with TemporaryDirectory() as td:
        datasets = {}
        for key in ("demo-v1", "sparse-v1"):
            path = Path(td) / (key + ".db")
            demo.seed(path, sparse=key.startswith("sparse"))
            datasets[key] = Research(path, True)
        cases = [json.loads(line) for line in (ROOT / "cases.jsonl").read_text().splitlines()]
        rows = []
        for case in cases:
            row = await evaluate(datasets[case["dataset"]], case, mode)
            rows.append(row)
            print(row["id"], row["action"], row["focus"], row["failed"], flush=True)
    normal = [r for r in rows if not r["fault"]]
    return dict(
        datasets={name: d.version for name, d in datasets.items()},
        mode=mode,
        model=LOCAL_MODEL if mode == "ollama" else None,
        generated=datetime.now(timezone.utc).isoformat(),
        total=len(rows),
        passed=sum(r["passed"] for r in rows),
        regular_passed=sum(r["passed"] for r in normal),
        regular_total=len(normal),
        injected=len(rows) - len(normal),
        median_ms=median(r["ms"] for r in normal),
        correct_refusals=sum(r["status"] == "refused" and r["passed"] for r in normal),
        tool_matches=sum(r["action"] == r["expected_tool"] for r in normal),
        tokens=sum(r["tokens"] or 0 for r in rows),
        cases=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ollama", action="store_true")
    mode = "ollama" if parser.parse_args().ollama else "offline"
    report = asyncio.run(run(mode))
    out = ROOT / "local" / (mode + ".json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(report["passed"], "/", report["total"])
    if report["passed"] != report["total"]:
        raise SystemExit(1)
