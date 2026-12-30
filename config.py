import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).parent
DB_PATH = ROOT_DIR / "cache" / "data.db"
FRED_API_KEY: str = os.environ.get("FRED_API_KEY", "")
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
LOOKBACK_YEARS = 10
INCREMENTAL_DAYS = 30
UPDATE_HOUR = 8

FRED_SERIES = [
    "T10Y2Y", "ICSA", "UNRATE",
    "BAMLH0A0HYM2", "BAMLC0A0CM",
    "M2SL", "WALCL", "RRPONTSYD",
    "MANEMP", "INDPRO", "RSXFS",
    "USSLIND", "UMCSENT",
    "USREC",
]

YF_TICKERS = ["^GSPC", "^VIX"]

WEIGHTS = {
    "yield_curve":  1.5,
    "labor":        1.0,
    "credit":       1.0,
    "liquidity":    1.0,
    "real_economy": 1.0,
    "leading":      1.2,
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

RECESSION_PROB_YELLOW = 30.0
RECESSION_PROB_RED    = 60.0
