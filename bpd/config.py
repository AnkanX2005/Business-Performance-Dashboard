"""Central settings. Every other module reads paths and constants from here,
so nothing is hard-coded in more than one place."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # project folder
RAW_DIR = ROOT / "data" / "raw"                        # messy source files
PROCESSED_DIR = ROOT / "data" / "processed"            # cleaned files
WAREHOUSE_DIR = ROOT / "warehouse"
DB_PATH = WAREHOUSE_DIR / "bpd.sqlite"                 # the "data warehouse"
SQL_DIR = ROOT / "sql"
INSIGHTS_DIR = ROOT / "insights"

# ---- synthetic data settings -------------------------------------------------
SEED = 42                       # same seed -> same data every run (reproducible)
START_DATE = "2025-01-01"
END_DATE = "2026-11-30"
BASE_ORDERS_PER_DAY = 70
ANNUAL_GROWTH = 0.06            # business grows 6 % a year "normally"
DROP_START = "2026-07-01"       # when the hidden problem starts (East Electronics)

# ---- incremental load --------------------------------------------------------
LOOKBACK_DAYS = 3               # re-read the last N days to catch late-arriving rows
DATE_DIM_START = "2025-01-01"
DATE_DIM_END = "2026-12-31"

# ---- row-level security: who may see which regions ---------------------------
# "ALL" = every region. In a real company this comes from your identity system.
USERS = {
    "ceo":            {"label": "Asha Rao (CEO)",            "regions": "ALL"},
    "head_of_sales":  {"label": "Rohit Mehta (Head of Sales)", "regions": "ALL"},
    "north_manager":  {"label": "Rahul Verma (North)",       "regions": ["North"]},
    "south_manager":  {"label": "Priya Nair (South)",        "regions": ["South"]},
    "east_manager":   {"label": "Amit Sen (East)",           "regions": ["East"]},
    "west_manager":   {"label": "Neha Kulkarni (West)",      "regions": ["West"]},
    "central_manager":{"label": "Vikram Singh (Central)",    "regions": ["Central"]},
}
SYSTEM_USER = "__system__"      # used only by the pipeline itself (sees everything)
