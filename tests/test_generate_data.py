"""Check the reproducibility and business rules of the synthetic orders."""

import unittest

import pandas as pd

from src.data_generation.generate_data import generate_purchase_orders
from src.utils.config import N_RECORDS


class SyntheticOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orders = generate_purchase_orders()

    def test_unique_records_and_varied_supplier_profiles(self):
        orders = self.orders
        self.assertEqual(len(orders), N_RECORDS)
        self.assertTrue(orders["po_number"].is_unique)
        self.assertTrue(orders["shipment_id"].is_unique)
        self.assertGreaterEqual(orders["supplier_id"].nunique(), 20)
        reliability = orders.groupby("supplier_id")["supplier_reliability_score"]
        self.assertTrue(reliability.nunique().eq(1).all())
        self.assertGreater(reliability.first().nunique(), 3)

    def test_date_and_target_consistency(self):
        orders = self.orders
        self.assertTrue((orders["dispatch_date"] > orders["po_creation_date"]).all())
        self.assertTrue((orders["actual_arrival_date"] > orders["dispatch_date"]).all())
        planned = orders["expected_delivery_date"] - orders["po_creation_date"]
        transit = orders["actual_arrival_date"] - orders["dispatch_date"]
        delay = orders["actual_arrival_date"] - orders["expected_delivery_date"]
        self.assertTrue(planned.dt.days.eq(orders["planned_lead_time_days"]).all())
        self.assertTrue(transit.dt.days.eq(orders["actual_transit_duration_days"]).all())
        self.assertTrue(delay.dt.days.clip(lower=0).eq(orders["delay_days"]).all())
        self.assertTrue(orders["delay_days"].gt(0).astype(int).eq(orders["is_delayed"]).all())
        self.assertEqual(set(orders["is_delayed"]), {0, 1})

    def test_quantity_flow_and_missing_values(self):
        orders = self.orders
        known_confirmations = orders.dropna(subset=["confirmed_cases"])
        self.assertTrue((known_confirmations["confirmed_cases"] <= known_confirmations["ordered_cases"]).all())
        self.assertTrue((known_confirmations["shipped_cases"] <= known_confirmations["confirmed_cases"]).all())
        self.assertTrue((known_confirmations["shipped_cases"] < known_confirmations["confirmed_cases"]).any())
        self.assertTrue((orders["actual_received_cases"] <= orders["shipped_cases"]).all())
        self.assertTrue((orders["actual_received_cases"] < orders["shipped_cases"]).any())
        self.assertTrue(orders["actual_received_cases"].gt(0).all())
        missing = orders.columns[orders.isna().any()]
        self.assertEqual(set(missing), {"confirmed_cases", "carrier_historical_delay_days"})

    def test_business_patterns_in_default_dataset(self):
        orders = self.orders
        transit = orders.groupby("transport_mode")["actual_transit_duration_days"].median()
        self.assertEqual(set(transit.index), {"Road", "Air", "Ocean"})
        self.assertGreater(transit["Ocean"], transit["Air"])
        peak = orders["po_creation_date"].dt.month.isin([10, 11, 12])
        delay_rate = orders.groupby(peak)["is_delayed"].mean()
        self.assertGreater(delay_rate[True], delay_rate[False])
        carrier_rows = orders.dropna(subset=["carrier_historical_delay_days"])
        road = carrier_rows[carrier_rows["transport_mode"] == "Road"]
        road_transit = road.groupby("carrier_historical_delay_days")["actual_transit_duration_days"].mean()
        self.assertGreater(road_transit.iloc[-1], road_transit.iloc[0])
        self.assertGreater(orders["delay_days"].max(), orders["delay_days"].quantile(0.99) + 10)

    def test_seed_reproduces_orders(self):
        first = generate_purchase_orders(n_records=200, seed=10)
        pd.testing.assert_frame_equal(first, generate_purchase_orders(n_records=200, seed=10))
        self.assertFalse(first.equals(generate_purchase_orders(n_records=200, seed=11)))
