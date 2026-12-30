"""A comparison-only CSV. Never include questions, prompts, local paths or API settings."""
import csv
from io import StringIO

import config
from signals import STATES


def evidence_csv(data, diff):
    if diff["version"] != data.version:
        raise ValueError("快照不一致，请重新载入")
    changes = {c["key"]: c for c in diff["changes"]}
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "快照",
            "评分规则",
            "数据来源",
            "指标",
            "序列",
            "单位",
            "权重",
            "对照日",
            "前期观测日",
            "前期状态",
            "前期有效值",
            "前期等级",
            "截止日",
            "后期观测日",
            "后期状态",
            "后期有效值",
            "后期等级",
            "共同覆盖率",
            "前期总分",
            "后期总分",
            "贡献分",
            "计算规则",
        ]
    )
    for key in config.SERIES:
        a, b = (data.rows(diff[d])[key] for d in ("start", "end"))
        values = []
        for r in (a, b):
            values.extend(
                [r.cutoff, r.observed, STATES[r.state], r.raw if r.state == "ok" else None, r.level]
            )
        writer.writerow(
            [
                data.version,
                config.RULE_VERSION,
                b.source,
                b.label,
                b.series,
                b.unit,
                config.WEIGHTS[key],
                *values,
                diff["coverage"],
                diff["before"],
                diff["after"],
                changes.get(key, {}).get("points"),
                b.rule,
            ]
        )
    return output.getvalue().encode("utf-8-sig")
