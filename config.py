import os
from pathlib import Path
from dotenv import dotenv_values, load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

ROOT_DIR = Path(__file__).parent
DB_PATH = ROOT_DIR / "cache" / "data.db"
FRED_API_KEY: str = os.environ.get("FRED_API_KEY", "")
# Optional local reference for an existing FRED configuration. No key duplication.
if not FRED_API_KEY and os.getenv("MACROLENS_FRED_ENV"):
    FRED_API_KEY = dotenv_values(Path(os.environ["MACROLENS_FRED_ENV"]).expanduser()).get("FRED_API_KEY") or ""
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
LOOKBACK_YEARS = 10
INCREMENTAL_DAYS = 30

# series identifier, Chinese label, native unit, observation frequency
SERIES = {
    "yield_curve": ("T10Y2Y", "收益率曲线", "个百分点", "daily"),
    "labor": ("ICSA", "初请失业金", "人", "weekly"),
    "credit": ("BAMLH0A0HYM2", "信用利差", "%", "daily"),
    "liquidity": ("M2SL", "货币供应 M2", "十亿美元", "monthly"),
    "real_economy": ("MANEMP", "制造业就业", "千人", "monthly"),
    "equity": ("^VIX", "波动率 VIX", "点", "daily"),
}
MAX_AGE = {"daily": 7, "weekly": 14, "monthly": 75}
MIN_COVERAGE = 0.80
RULE_VERSION = "v0.1"
FRED_SERIES = [v[0] for v in SERIES.values() if not v[0].startswith("^")] + ["USREC"]
YF_TICKERS = ["^VIX"]

WEIGHTS = {
    "yield_curve":  1.5,
    "labor":        1.0,
    "credit":       1.0,
    "liquidity":    1.0,
    "real_economy": 1.0,
    "equity":       0.8,
}

# All thresholds in native series units
THRESHOLDS = {
    "yield_curve":  {"red_weeks": 10,   "yellow_weeks": 2},
    "labor":        {"red_yoy": 20.0,   "yellow_yoy": 10.0},
    "credit":       {"red": 5.0,        "yellow": 3.5},
    "liquidity":    {"red_yoy": -2.0,   "yellow_yoy": 0.0},
    "real_economy": {"red_mom": -0.3,   "yellow_mom": 0.0},
    "leading":      {"red_yoy": -4.0,   "yellow_yoy": -1.0},
    "equity":       {"red_vix": 30.0,   "yellow_vix": 25.0, "red_weeks": 2},
}
