"""All scoring lives here. Both endpoints use exactly the same denominator."""
import json
from dataclasses import asdict
from datetime import date
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import pandas as pd
import config
from signals import compute_all


def prior_months(end: date, months=3):
    stamp = pd.Timestamp(end)
    prior = stamp - pd.DateOffset(months=months)
    return (prior + pd.offsets.MonthEnd(0) if stamp.is_month_end else prior).date()


def summarize(left, right):
    keys = [k for k in config.SERIES if left[k].state == right[k].state == "ok"]
    weight = sum(config.WEIGHTS[k] for k in keys)
    coverage = weight / sum(config.WEIGHTS.values())
    allowed = coverage >= config.MIN_COVERAGE and weight > 0

    def score(rows):
        if allowed:
            return 50 * sum(config.WEIGHTS[k] * rows[k].level for k in keys) / weight

    before, after = score(left), score(right)
    changes = []
    for k in keys:
        a, b = left[k], right[k]
        points = 50 * config.WEIGHTS[k] * (b.level - a.level) / weight if allowed else None
        changes.append(dict(key=k, raw_delta=b.raw - a.raw, points=points, evidence=[a.id, b.id]))
    changes.sort(key=lambda item: -abs(item["points"] or 0))
    return dict(
        coverage=coverage,
        before=before,
        after=after,
        delta=after - before if allowed else None,
        changes=changes,
        excluded={k: [left[k].state, right[k].state] for k in config.SERIES if k not in keys},
    )


class Research:
    """One immutable SQLite copy per refresh. Never open the live writer here."""

    def __init__(self, path: Path, synthetic: bool):
        self.path = path
        self.synthetic = synthetic
        # Bind evidence to both the data and the policy used to interpret it.
        policy = dict(
            version=config.RULE_VERSION,
            synthetic=synthetic,
            series=config.SERIES,
            weights=config.WEIGHTS,
            thresholds=config.THRESHOLDS,
            max_age=config.MAX_AGE,
            minimum=config.MIN_COVERAGE,
        )
        digest = sha256(json.dumps(policy, sort_keys=True).encode())
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        self.version = digest.hexdigest()[:12]
        self.rows = lru_cache(maxsize=32)(self._read)

    def _read(self, cutoff):
        return compute_all(
            self.path, date.fromisoformat(cutoff), synthetic=self.synthetic, version=self.version
        )

    def get_snapshot(self, cutoff: str):
        rows = self.rows(cutoff)
        summary = summarize(rows, rows)
        return dict(
            version=self.version,
            cutoff=cutoff,
            score=summary["after"],
            coverage=summary["coverage"],
            rows={k: asdict(v) for k, v in rows.items()},
        )

    def compare_periods(self, start: str, end: str):
        if date.fromisoformat(start) >= date.fromisoformat(end):
            raise ValueError("起始日期应早于截止日期")
        return dict(
            version=self.version,
            start=start,
            end=end,
            **summarize(self.rows(start), self.rows(end))
        )

    def get_evidence(self, evidence_ids: list[str]):
        if not 1 <= len(evidence_ids) <= 12:
            raise ValueError("一次可核对 1 至 12 条证据")
        records = []
        for ref in evidence_ids:
            version, cutoff, key = ref.split(":")
            if version != self.version or key not in config.SERIES:
                raise ValueError("证据不属于当前快照")
            records.append(asdict(self.rows(cutoff)[key]))
        return dict(version=self.version, records=records)
