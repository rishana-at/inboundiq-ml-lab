"""Validate, flag and fill gaps in the synthetic purchase orders."""

import pandas as pd

from src.utils.config import PROCESSED_DATA_DIR, RAW_DATA_DIR

RAW_PATH = RAW_DATA_DIR / "synthetic_purchase_orders.csv"
CLEANED_PATH = PROCESSED_DATA_DIR / "cleaned_purchase_orders.csv"
DATE_COLUMNS = ("po_creation_date", "expected_delivery_date", "dispatch_date", "actual_arrival_date")
ID_COLUMNS = ("po_number", "shipment_id")
CATEGORY_COLUMNS = (
    "supplier_id", "supplier_country", "product_category", "destination_dc",
    "transport_mode", "carrier_id", "origin_country", "destination_country",
)
NUMERIC_COLUMNS = (
    "supplier_reliability_score", "supplier_historical_avg_delay_days",
    "supplier_historical_fill_rate", "supplier_partial_delivery_frequency",
    "supplier_lead_time_variability_days", "ordered_cases", "confirmed_cases",
    "planned_lead_time_days", "distance_km", "carrier_historical_delay_days",
    "actual_received_cases", "shipped_cases", "actual_transit_duration_days",
    "delay_days", "is_delayed",
)
OUTLIER_COLUMNS = ("delay_days", "actual_transit_duration_days", "ordered_cases")
NULLABLE_COLUMNS = ("confirmed_cases", "carrier_historical_delay_days")


def load_raw_data(path=RAW_PATH):
    """Read dates as timestamps and confirmations as integers that can be blank."""
    return pd.read_csv(path, parse_dates=list(DATE_COLUMNS), dtype={"confirmed_cases": "Int64"})


def duplicate_counts(orders):
    """Count records repeated after the first occurrence of each ID or row."""
    return {
        **{column: int(orders[column].duplicated().sum()) for column in ID_COLUMNS},
        "exact_rows": int(orders.duplicated().sum()),
    }


def validate_schema(orders):
    """Reject broken input rather than silently deleting or guessing at records."""
    required = (*DATE_COLUMNS, *ID_COLUMNS, *CATEGORY_COLUMNS, *NUMERIC_COLUMNS)
    missing = [column for column in required if column not in orders]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    if orders.empty:
        raise ValueError("No purchase orders to clean.")
    for column in DATE_COLUMNS:
        if not pd.api.types.is_datetime64_any_dtype(orders[column]):
            raise ValueError(f"Expected dates in {column}.")
    for column in NUMERIC_COLUMNS:
        if not pd.api.types.is_numeric_dtype(orders[column]):
            raise ValueError(f"Expected numbers in {column}.")
    for column in required:
        if column not in NULLABLE_COLUMNS and orders[column].isna().any():
            raise ValueError(f"Unexpected missing values in {column}.")
    duplicates = duplicate_counts(orders)
    if any(duplicates.values()):
        raise ValueError(f"Duplicate records: {duplicates}")
    if orders["ordered_cases"].lt(1).any():
        raise ValueError("ordered_cases must be positive.")


def outlier_checks(orders):
    """Return two independent flags per column and the thresholds behind them."""
    flags = pd.DataFrame(index=orders.index)
    thresholds = {}
    for column in OUTLIER_COLUMNS:
        values = orders[column]
        q1, q3, p99 = values.quantile([0.25, 0.75, 0.99])
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        flags[f"{column}_iqr_outlier"] = values.lt(lower) | values.gt(upper)
        flags[f"{column}_above_p99"] = values.gt(p99)
        thresholds[column] = {"IQR lower": lower, "IQR upper": upper, "99th percentile": p99}
    return flags, pd.DataFrame.from_dict(thresholds, orient="index")


def clean_data(orders):
    """Return a copy with filled values and audit flags, keeping every valid row."""
    validate_schema(orders)
    cleaned = orders.copy()
    cleaned["confirmed_cases_missing"] = cleaned["confirmed_cases"].isna()
    cleaned["carrier_delay_missing"] = cleaned["carrier_historical_delay_days"].isna()

    # Estimate from the supplier profile, not shipped or received cases.
    ordered = cleaned["ordered_cases"]
    estimated = (ordered * cleaned["supplier_historical_fill_rate"]).round().clip(1, ordered)
    cleaned["confirmed_cases"] = cleaned["confirmed_cases"].fillna(estimated.astype("Int64"))

    carrier_delay = cleaned["carrier_historical_delay_days"]
    if not carrier_delay.notna().any():
        raise ValueError("No observed carrier delay history for the median fallback.")
    mode_median = cleaned.groupby("transport_mode")["carrier_historical_delay_days"].transform("median")
    cleaned["carrier_historical_delay_days"] = carrier_delay.fillna(mode_median).fillna(carrier_delay.median())

    flags, _ = outlier_checks(orders)
    return pd.concat([cleaned, flags], axis=1)


def main():
    orders = load_raw_data()
    cleaned = clean_data(orders)
    CLEANED_PATH.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(CLEANED_PATH, index=False, date_format="%Y-%m-%d")
    print(f"Cleaned {len(cleaned):,} purchase orders ({len(cleaned.columns)} columns); no rows dropped.")
    print(f"Duplicate counts: {duplicate_counts(orders)}")
    print(f"Confirmed cases imputed: {cleaned['confirmed_cases_missing'].sum():,}")
    print(f"Carrier delay histories imputed: {cleaned['carrier_delay_missing'].sum():,}")
    print("Outlier flags (IQR / above 99th percentile; counts can overlap):")
    for column in OUTLIER_COLUMNS:
        print(f"  {column}: {cleaned[f'{column}_iqr_outlier'].sum():,} / "
              f"{cleaned[f'{column}_above_p99'].sum():,}")
    print(f"Saved cleaned dataset to: {CLEANED_PATH}")


if __name__ == "__main__":
    main()
