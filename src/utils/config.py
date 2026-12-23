"""Shared settings for the lab; defining paths does not create any files."""

from pathlib import Path

# Start at this file and walk up to the project root, not the terminal's folder.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"
MODELS_DIR = PROJECT_ROOT / "artifacts" / "models"
EVALUATION_RESULTS_DIR = PROJECT_ROOT / "artifacts" / "evaluation_results"
REPORTS_DIR = PROJECT_ROOT / "reports"

# Later phases will reuse this seed so repeated experiments are easier to compare.
RANDOM_SEED = 42
# Around 20,000 PO headers spread over the four-year window below (~14 orders
# per day across five DCs) — enough density for monthly per-category trends.
N_PURCHASE_ORDERS = 20_000
N_REPLENISHMENT_PLANS = 6_000

# Four consecutive calendar years of simulated history (2022-01-01 to 2025-12-31).
# Receipts are recorded strictly before HISTORY_END; plans extend past it so
# forward-looking snapshots still have open positions to forecast.
HISTORY_START = "2022-01-01"
HISTORY_END = "2026-01-01"
ACTIVITY_START = "2022-04-01"
PLAN_END = "2026-04-30"

# Category monthly demand profiles read by the generator (a synthetic driver,
# not a Meta Model entity — see docs/revised_data_architecture.md).
SEASONALITY_CONFIG = PROJECT_ROOT / "config" / "seasonality.json"

REQUIRED_DIRECTORIES = (
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    NOTEBOOKS_DIR,
    PROJECT_ROOT / "src" / "data_generation",
    PROJECT_ROOT / "src" / "preprocessing",
    PROJECT_ROOT / "src" / "models",
    PROJECT_ROOT / "src" / "evaluation",
    PROJECT_ROOT / "src" / "visualization",
    PROJECT_ROOT / "src" / "utils",
    MODELS_DIR,
    EVALUATION_RESULTS_DIR,
    REPORTS_DIR,
)
