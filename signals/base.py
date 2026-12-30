# signals/base.py
from dataclasses import dataclass


@dataclass
class SignalResult:
    status: int        # -1=no data, 0=green, 1=yellow, 2=red
    value: float
    label: str
    description: str

    @property
    def emoji(self) -> str:
        return {-1: "🔘", 0: "🟢", 1: "🟡", 2: "🔴"}.get(self.status, "🔘")


@dataclass(frozen=True)
class Evidence:
    id: str
    key: str
    series: str
    label: str
    unit: str
    source: str
    cutoff: str
    observed: str | None
    fetched: str | None
    raw: float | None
    state: str
    level: int | None
    detail: str
    rule: str
