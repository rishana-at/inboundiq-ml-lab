"""Prepare inputs that are available at each prediction point."""

from math import ceil

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.preprocessing.clean_data import CLEANED_PATH, DATE_COLUMNS
from src.utils.config import PROCESSED_DATA_DIR

ENGINEERED_PATH = PROCESSED_DATA_DIR / "engineered_purchase_orders.csv"
PO_NUMERICAL = (
    "ordered_cases", "planned_lead_time_days", "supplier_reliability_score",
    "supplier_historical_avg_delay_days", "supplier_historical_fill_rate",
    "supplier_partial_delivery_frequency", "supplier_lead_time_variability_days",
    "po_month", "po_quarter", "po_day_of_week", "is_peak_season",
    "expected_cases_from_fill_rate", "supplier_risk_score",
)
PO_CATEGORICAL = ("supplier_id", "supplier_country", "product_category", "destination_dc")

CONFIRMATION_NUMERICAL = (*PO_NUMERICAL, "confirmed_cases", "confirmed_cases_missing", "confirmed_to_ordered_ratio")
DISPATCH_NUMERICAL = (
    *CONFIRMATION_NUMERICAL, "distance_km", "shipped_cases", "carrier_historical_delay_days",
    "carrier_delay_missing", "dispatch_month", "dispatch_day_of_week", "actual_prep_days",
    "shipped_to_ordered_ratio", "shipped_to_confirmed_ratio", "is_partial_shipment",
    "distance_per_planned_day",
)
DISPATCH_CATEGORICAL = (*PO_CATEGORICAL, "transport_mode", "carrier_id", "origin_country", "destination_country")

FEATURE_SETS = {
    "delay_classification": {
        "stage": "PO creation", "numerical": PO_NUMERICAL, "categorical": PO_CATEGORICAL,
        "target": "is_delayed",
    },
    "delay_regression": {
        "stage": "PO creation", "numerical": PO_NUMERICAL, "categorical": PO_CATEGORICAL,
        "target": "delay_days",
    },
    "quantity_prediction": {
        "stage": "supplier confirmation", "numerical": CONFIRMATION_NUMERICAL, "categorical": PO_CATEGORICAL,
        "target": "actual_received_cases",
    },
    "eta_prediction": {
        "stage": "dispatch", "numerical": DISPATCH_NUMERICAL, "categorical": DISPATCH_CATEGORICAL,
        "target": "actual_transit_duration_days",
    },
}


def engineer_features(cleaned):
    """Use only the current row and the values known at each feature's stage."""
    orders = cleaned.copy()
    po_date, dispatch_date = orders["po_creation_date"], orders["dispatch_date"]
    ordered, confirmed, shipped = orders["ordered_cases"], orders["confirmed_cases"], orders["shipped_cases"]

    orders["po_month"] = po_date.dt.month
    orders["po_quarter"] = po_date.dt.quarter
    orders["po_day_of_week"] = po_date.dt.dayofweek
    orders["is_peak_season"] = po_date.dt.month.isin([10, 11, 12])
    orders["expected_cases_from_fill_rate"] = ordered * orders["supplier_historical_fill_rate"]
    orders["supplier_risk_score"] = 1 - orders["supplier_reliability_score"]

    orders["confirmed_to_ordered_ratio"] = confirmed / ordered

    orders["dispatch_month"] = dispatch_date.dt.month
    orders["dispatch_day_of_week"] = dispatch_date.dt.dayofweek
    orders["actual_prep_days"] = (dispatch_date - po_date).dt.days
    orders["shipped_to_ordered_ratio"] = shipped / ordered
    # The estimated confirmation is not evidence of a partial shipment.
    known_confirmed = confirmed.mask(orders["confirmed_cases_missing"] | confirmed.le(0))
    orders["shipped_to_confirmed_ratio"] = shipped / known_confirmed
    orders["is_partial_shipment"] = shipped.lt(known_confirmed).astype("Float64")
    orders["distance_per_planned_day"] = orders["distance_km"] / orders["planned_lead_time_days"].where(
        orders["planned_lead_time_days"].gt(0)
    )
    # The cleaned CSV uses all rows for its audit median. Model inputs must not.
    orders["carrier_historical_delay_days"] = orders["carrier_historical_delay_days"].mask(
        orders["carrier_delay_missing"]
    )
    return orders


def build_linear_preprocessor(num_cols, cat_cols):
    """Return an unfitted transformer that fills gaps, scales and one-hot encodes."""
    return ColumnTransformer([
        ("numeric", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), list(num_cols)),
        ("category", OneHotEncoder(handle_unknown="ignore"), list(cat_cols)),
    ])


def build_tree_preprocessor(num_cols, cat_cols):
    """Return an unfitted transformer without scaling; dense output also works with histogram trees."""
    return ColumnTransformer([
        ("numeric", SimpleImputer(strategy="median"), list(num_cols)),
        ("category", OneHotEncoder(handle_unknown="ignore", sparse_output=False), list(cat_cols)),
    ])


def prepare_catboost_features(df, num_cols, cat_cols):
    """Select features and keep categories as strings for CatBoost."""
    cat_cols = list(cat_cols)
    X = df.loc[:, [*num_cols, *cat_cols]].copy()
    for column in num_cols:
        # CatBoost accepts float NaN, not pandas' nullable pd.NA.
        X[column] = X[column].astype(float)
    for column in cat_cols:
        X[column] = X[column].astype("string").fillna("__missing__").astype(str)
    return X, cat_cols


def chronological_train_test_split(df, date_col="po_creation_date", test_size=0.2):
    """Hold out recent orders, keeping all orders from the cutoff day together."""
    if not 0 < test_size < 1:
        raise ValueError("test_size must be between 0 and 1.")
    dates = pd.to_datetime(df[date_col]).dt.normalize()
    if dates.isna().any() or dates.nunique() < 2:
        raise ValueError("Chronological split needs at least two distinct dates and no missing dates.")
    positions = dates.to_numpy().argsort(kind="stable")
    sorted_dates = dates.iloc[positions]
    test_start = min(len(df) - ceil(len(df) * test_size), len(df) - 1)
    test_start = max(test_start, 1)
    cutoff = max(sorted_dates.iloc[test_start], sorted_dates[sorted_dates.gt(sorted_dates.iloc[0])].iloc[0])
    train_mask = sorted_dates.lt(cutoff).to_numpy()
    return df.iloc[positions[train_mask]].copy(), df.iloc[positions[~train_mask]].copy()


def main():
    cleaned = pd.read_csv(CLEANED_PATH, parse_dates=list(DATE_COLUMNS), dtype={"confirmed_cases": "Int64"})
    engineered = engineer_features(cleaned)
    ENGINEERED_PATH.parent.mkdir(parents=True, exist_ok=True)
    engineered.to_csv(ENGINEERED_PATH, index=False, date_format="%Y-%m-%d")
    print(f"Engineered {len(engineered):,} purchase orders ({len(engineered.columns)} columns).")
    for problem, spec in FEATURE_SETS.items():
        print(f"  {problem}: {spec['stage']}; {len(spec['numerical'])} numeric + "
              f"{len(spec['categorical'])} categorical -> {spec['target']}")
    print(f"Saved engineered dataset to: {ENGINEERED_PATH}")


if __name__ == "__main__":
    main()
