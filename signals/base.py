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
