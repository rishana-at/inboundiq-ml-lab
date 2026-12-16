"""Generate one reproducible historical record per fictional purchase order."""

import numpy as np
import pandas as pd

from src.utils.config import N_RECORDS, RANDOM_SEED, RAW_DATA_DIR

# Approximate route distances in km to the three UK distribution centres.
DISTANCES_KM = {
    "United Kingdom": (140, 260, 340),
    "France": (460, 690, 830),
    "Germany": (740, 960, 1_110),
    "United States": (6_400, 6_550, 6_600),
    "India": (9_700, 9_850, 10_000),
    "China": (17_400, 17_650, 17_800),
}
CATEGORIES = ("Grocery", "Apparel", "Homeware", "Electronics", "Health & Beauty")


def make_supplier_profiles(rng: np.random.Generator) -> pd.DataFrame:
    """Create four different supplier profiles in each of six origin countries."""
    profiles = []
    for country in DISTANCES_KM:
        # On-time score, average delay, fill rate, partial rate, lead-time spread.
        for reliability, delay, fill_rate, partial_rate, variability in (
            (0.95, 0.5, 0.98, 0.04, 0.6),
            (0.70, 3.5, 0.94, 0.14, 1.7),
            (0.92, 0.9, 0.84, 0.23, 0.8),
            (0.80, 2.2, 0.92, 0.17, 3.2),
        ):
            profiles.append({
                "supplier_id": f"SUP-{len(profiles) + 1:03}",
                "supplier_country": country,
                "supplier_reliability_score": round(reliability + rng.uniform(-0.025, 0.025), 3),
                "supplier_historical_avg_delay_days": round(delay + rng.uniform(-0.25, 0.25), 2),
                "supplier_historical_fill_rate": round(fill_rate + rng.uniform(-0.015, 0.015), 3),
                "supplier_partial_delivery_frequency": round(partial_rate + rng.uniform(-0.02, 0.02), 3),
                "supplier_lead_time_variability_days": round(variability + rng.uniform(-0.25, 0.25), 2),
            })
    return pd.DataFrame(profiles)


def generate_purchase_orders(n_records: int = N_RECORDS, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Simulate dates and quantities in the order they arise in the PO lifecycle."""
    rng = np.random.default_rng(seed)
    profiles = make_supplier_profiles(rng)
    supplier_weights = rng.uniform(0.6, 1.4, len(profiles))
    supplier_rows = rng.choice(len(profiles), n_records, p=supplier_weights / supplier_weights.sum())
    orders = profiles.iloc[supplier_rows].reset_index(drop=True)
    country = orders["supplier_country"].to_numpy()
    start = pd.Timestamp("2022-01-01")
    period_days = (pd.Timestamp("2025-01-01") - start).days
    creation = start + pd.to_timedelta(np.sort(rng.integers(0, period_days, n_records)), unit="D")
    peak_season = creation.month.isin([10, 11, 12])
    dc = rng.choice(3, n_records, p=[0.45, 0.35, 0.20])
    category = rng.integers(0, len(CATEGORIES), n_records)
    typical_cases = np.array([850, 450, 260, 180, 380])[category]
    order_size = typical_cases * rng.lognormal(mean=0.0, sigma=0.55, size=n_records)
    ordered = np.rint(order_size * np.where(peak_season, 1.25, 1.0)).astype(int).clip(25, 6_000)

    european = np.isin(country, ["United Kingdom", "France", "Germany"])
    road = european
    air = ~european & (rng.random(n_records) < np.where(peak_season, 0.24, 0.12))
    mode = np.select([road, air], ["Road", "Air"], default="Ocean")
    distance = np.array([DISTANCES_KM[origin][centre] for origin, centre in zip(country, dc)])
    # Air distance follows a more direct route than ocean, especially from Asia.
    air_distance = np.rint(distance * np.where(country == "China", 0.48, 0.76))
    distance = np.where(air, air_distance, distance).astype(int)
    planned_transit = np.ceil(np.select(
        [road, air], [1 + distance / 450, 2 + distance / 5_000], default=5 + distance / 650
    )).astype(int)
    planned_preparation = rng.integers(2, 8, n_records) + (ordered >= 900)
    planned_lead_time = planned_preparation + planned_transit + 1
    expected = creation + pd.to_timedelta(planned_lead_time, unit="D")

    fill_rate = orders["supplier_historical_fill_rate"].to_numpy()
    confirmed_share = np.clip(fill_rate + 0.04 + rng.normal(0, 0.045, n_records), 0.65, 1.0)
    confirmed = np.floor(ordered * confirmed_share).astype(int)
    partial = rng.random(n_records) < orders["supplier_partial_delivery_frequency"].to_numpy()
    shipped = np.where(partial, np.floor(confirmed * rng.uniform(0.60, 0.91, n_records)), confirmed).astype(int)

    reliability = orders["supplier_reliability_score"].to_numpy()
    disruption = rng.random(n_records) < (1 - reliability)
    supplier_delay = orders["supplier_historical_avg_delay_days"].to_numpy()
    variability = orders["supplier_lead_time_variability_days"].to_numpy()
    preparation = np.rint(
        planned_preparation + rng.normal(0, variability) + disruption * (2 + supplier_delay)
    ).astype(int).clip(min=1)
    dispatch = creation + pd.to_timedelta(preparation, unit="D")

    carrier_number = rng.integers(0, 4, n_records)
    carrier_prefix = np.select([road, air], ["RD", "AR"], default="OC")
    carrier_delay = np.select([road, air], [0.15, 0.25], default=0.60) + 0.45 * carrier_number
    transit_noise = rng.normal(0, np.select([road, air], [0.65, 0.85], default=2.2))
    peak_congestion = peak_season * rng.integers(0, 3, n_records)
    # Rare disruptions (such as port closures) leave a noticeable long tail.
    severe_disruption = (rng.random(n_records) < 0.009) * rng.integers(12, 32, n_records)
    actual_transit = np.rint(
        planned_transit + transit_noise + rng.poisson(carrier_delay) + peak_congestion + severe_disruption
    ).astype(int).clip(min=1)
    arrival = dispatch + pd.to_timedelta(actual_transit, unit="D")
    delay_days = (arrival - expected).days.to_numpy().clip(min=0)
    shortage = rng.random(n_records) < (0.04 + (1 - fill_rate) * 0.25)
    received = np.where(shortage, np.floor(shipped * rng.uniform(0.80, 0.99, n_records)), shipped).astype(int)

    orders = orders.assign(
        po_number=[f"PO-{i:06}" for i in range(1, n_records + 1)],
        po_creation_date=creation,
        product_category=np.array(CATEGORIES)[category],
        ordered_cases=ordered,
        confirmed_cases=pd.array(confirmed, dtype="Int64"),
        expected_delivery_date=expected,
        planned_lead_time_days=planned_lead_time,
        destination_dc=np.array(["DC-UK-SOUTH", "DC-UK-MIDLANDS", "DC-UK-NORTH"])[dc],
        shipment_id=[f"SHP-{i:06}" for i in range(1, n_records + 1)],
        dispatch_date=dispatch,
        transport_mode=mode,
        carrier_id=[f"{prefix}-{number + 1:02}" for prefix, number in zip(carrier_prefix, carrier_number)],
        origin_country=country,
        destination_country="United Kingdom",
        distance_km=distance,
        carrier_historical_delay_days=carrier_delay.round(2),
        actual_arrival_date=arrival,
        actual_received_cases=received,
        shipped_cases=shipped,
        actual_transit_duration_days=actual_transit,
        delay_days=delay_days,
        is_delayed=(delay_days > 0).astype(int),
    )
    # Simulate gaps in the recorded feeds, not physically missing quantities.
    orders.loc[rng.random(n_records) < 0.04, "confirmed_cases"] = pd.NA
    orders.loc[rng.random(n_records) < 0.02, "carrier_historical_delay_days"] = np.nan
    return orders


def main() -> None:
    orders = generate_purchase_orders()
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RAW_DATA_DIR / "synthetic_purchase_orders.csv"
    orders.to_csv(output_path, index=False, date_format="%Y-%m-%d")
    print(f"Generated {len(orders):,} purchase orders with {len(orders.columns)} columns.")
    print(f"Saved dataset to: {output_path}")


if __name__ == "__main__":
    main()
