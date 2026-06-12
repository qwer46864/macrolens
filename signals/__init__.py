# signals/__init__.py
from pathlib import Path
import config
from signals.base import SignalResult
from signals import yield_curve, labor, credit, liquidity, real_economy, leading, equity

_MODULES = {
    "yield_curve":  yield_curve,
    "labor":        labor,
    "credit":       credit,
    "liquidity":    liquidity,
    "real_economy": real_economy,
    "leading":      leading,
    "equity":       equity,
}


def compute_all(db_path: Path) -> dict[str, SignalResult]:
    return {key: mod.compute(db_path) for key, mod in _MODULES.items()}


def recession_probability(results: dict[str, SignalResult]) -> float:
    weights = config.WEIGHTS
    max_score = sum(weights[k] for k in results) * 2
    weighted_sum = sum(
        weights[k] * max(0, r.status) for k, r in results.items()
    )
    return min(100.0, weighted_sum / max_score * 100) if max_score else 0.0
