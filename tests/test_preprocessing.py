"""Check Phase 3 without fitting any prediction models."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import pandas as pd

from src.preprocessing.clean_data import DATE_COLUMNS, clean_data, duplicate_counts, load_raw_data
from src.preprocessing.feature_engineering import (
    FEATURE_SETS,
    build_linear_preprocessor,
    build_tree_preprocessor,
    chronological_train_test_split,
    engineer_features,
    prepare_catboost_features,
)

def legacy_orders():
    """Fixed examples for the old flat-input cleaner until revised Phase 5."""
    orders = pd.read_json(Path(__file__).with_name("legacy_purchase_orders.json"), orient="split")
    for column in DATE_COLUMNS:
        orders[column] = pd.to_datetime(orders[column])
    return orders.astype({"confirmed_cases": "Int64", "carrier_historical_delay_days": float})


class CleaningTests(unittest.TestCase):
    def setUp(self):
        self.orders = legacy_orders().dropna().reset_index(drop=True)

    def test_csv_loads_dates_and_nullable_confirmation(self):
        self.orders.loc[0, "confirmed_cases"] = pd.NA
        with TemporaryDirectory() as directory:
            path = Path(directory) / "orders.csv"
            self.orders.to_csv(path, index=False)
            loaded = load_raw_data(path)
        for column in DATE_COLUMNS:
            self.assertTrue(pd.api.types.is_datetime64_any_dtype(loaded[column]))
        self.assertEqual(str(loaded["confirmed_cases"].dtype), "Int64")
        self.assertTrue(pd.isna(loaded.loc[0, "confirmed_cases"]))

    def test_missing_flags_and_fill_values(self):
        self.orders.loc[:2, "confirmed_cases"] = pd.NA
        self.orders.loc[:2, "ordered_cases"] = [100, 2, 10]
        self.orders.loc[:2, "supplier_historical_fill_rate"] = [0.92, 0, 1.2]
        self.orders.loc[:1, "carrier_historical_delay_days"] = np.nan
        self.orders.loc[1, "transport_mode"] = "No carrier history"
        mode = self.orders.loc[0, "transport_mode"]
        mode_median = self.orders.loc[self.orders["transport_mode"].eq(mode), "carrier_historical_delay_days"].median()
        cleaned = clean_data(self.orders)
        self.assertEqual(cleaned["confirmed_cases_missing"].sum(), 3)
        self.assertEqual(cleaned["carrier_delay_missing"].sum(), 2)
        self.assertEqual(cleaned.loc[:2, "confirmed_cases"].tolist(), [92, 1, 10])
        self.assertEqual(cleaned.loc[0, "carrier_historical_delay_days"], mode_median)
        self.assertEqual(cleaned.loc[1, "carrier_historical_delay_days"],
                         self.orders["carrier_historical_delay_days"].median())
        self.assertEqual(cleaned.loc[3, "confirmed_cases"], self.orders.loc[3, "confirmed_cases"])
        self.assertTrue(self.orders.loc[:2, "confirmed_cases"].isna().all())

    def test_outliers_flagged_without_dropping_rows(self):
        self.orders.loc[0, ["delay_days", "actual_transit_duration_days", "ordered_cases"]] = [100, 125, 9500]
        cleaned = clean_data(self.orders)
        pd.testing.assert_frame_equal(cleaned[self.orders.columns], self.orders)
        for column in ("delay_days", "actual_transit_duration_days", "ordered_cases"):
            self.assertTrue(cleaned.loc[0, f"{column}_iqr_outlier"])
            self.assertTrue(cleaned.loc[0, f"{column}_above_p99"])
        self.assertFalse(cleaned["confirmed_cases_missing"].any())
        self.assertFalse(cleaned["carrier_delay_missing"].any())

    def test_invalid_schema_and_empty_input(self):
        with self.assertRaisesRegex(ValueError, "Missing required columns: shipped_cases"):
            clean_data(self.orders.drop(columns="shipped_cases"))
        with self.assertRaisesRegex(ValueError, "No purchase orders"):
            clean_data(self.orders.iloc[:0])
        with self.assertRaisesRegex(ValueError, "Expected dates in dispatch_date"):
            clean_data(self.orders.assign(dispatch_date="not a date"))

    def test_rejects_duplicate_keys_and_rows(self):
        duplicates = pd.concat([self.orders, self.orders.iloc[:1]], ignore_index=True)
        self.assertEqual(duplicate_counts(duplicates), {"po_number": 1, "shipment_id": 1, "exact_rows": 1})
        with self.assertRaisesRegex(ValueError, "Duplicate records"):
            clean_data(duplicates)
        for key in ("po_number", "shipment_id"):
            with self.subTest(key=key):
                repeated_key = self.orders.copy()
                repeated_key.loc[0, key] = repeated_key.loc[1, key]
                self.assertEqual(duplicate_counts(repeated_key)[key], 1)
                self.assertEqual(duplicate_counts(repeated_key)["exact_rows"], 0)
                with self.assertRaisesRegex(ValueError, key):
                    clean_data(repeated_key)

    def test_rejects_missing_carrier_baseline(self):
        with self.assertRaisesRegex(ValueError, "No observed carrier delay history"):
            clean_data(self.orders.assign(carrier_historical_delay_days=np.nan))


class FeatureTests(unittest.TestCase):
    def test_features_use_only_values_known_at_the_prediction_stage(self):
        engineered = engineer_features(clean_data(legacy_orders()))
        expected_targets = {
            "delay_classification": "is_delayed",
            "delay_regression": "delay_days",
            "quantity_prediction": "actual_received_cases",
            "eta_prediction": "actual_transit_duration_days",
        }
        after_arrival = {"actual_arrival_date", *expected_targets.values()}
        confirmation = {"confirmed_cases", "confirmed_cases_missing", "confirmed_to_ordered_ratio"}
        dispatch = {
            "shipment_id", "dispatch_date", "transport_mode", "carrier_id", "origin_country",
            "destination_country", "distance_km", "carrier_historical_delay_days", "shipped_cases",
            "carrier_delay_missing", "dispatch_month", "dispatch_day_of_week", "actual_prep_days",
            "shipped_to_ordered_ratio", "shipped_to_confirmed_ratio", "is_partial_shipment",
            "distance_per_planned_day",
        }
        self.assertEqual(set(FEATURE_SETS), set(expected_targets))
        for problem, spec in FEATURE_SETS.items():
            with self.subTest(problem=problem):
                features = set(spec["numerical"]) | set(spec["categorical"])
                self.assertEqual(spec["target"], expected_targets[problem])
                self.assertTrue(features <= set(engineered))
                self.assertFalse(features & after_arrival)
                self.assertFalse(any("outlier" in column or "above_p99" in column for column in features))
                if problem.startswith("delay_"):
                    self.assertFalse(features & confirmation)
                else:
                    self.assertTrue(confirmation <= features)
                if problem != "eta_prediction":
                    self.assertFalse(features & dispatch)
                else:
                    self.assertIn("transport_mode", features)

    def test_calendar_quantity_route_features_and_unknown_confirmation(self):
        orders = legacy_orders()
        orders.loc[0, ["ordered_cases", "confirmed_cases", "shipped_cases"]] = [100, 80, 60]
        orders.loc[0, ["distance_km", "planned_lead_time_days"]] = [300, 10]
        orders.loc[0, "supplier_reliability_score"] = 0.8
        orders.loc[0, "supplier_historical_fill_rate"] = 0.92
        orders.loc[0, "po_creation_date"] = pd.Timestamp("2024-10-14")
        orders.loc[0, "dispatch_date"] = pd.Timestamp("2024-10-17")
        orders.loc[1, "confirmed_cases"] = pd.NA
        orders.loc[1, "carrier_historical_delay_days"] = np.nan
        cleaned = clean_data(orders)
        engineered = engineer_features(cleaned)
        row = engineered.loc[0]
        self.assertEqual([row["po_month"], row["po_quarter"], row["po_day_of_week"]], [10, 4, 0])
        self.assertTrue(row["is_peak_season"])
        self.assertEqual([row["dispatch_month"], row["dispatch_day_of_week"], row["actual_prep_days"]], [10, 3, 3])
        self.assertEqual([row["confirmed_to_ordered_ratio"], row["shipped_to_ordered_ratio"],
                          row["shipped_to_confirmed_ratio"]], [0.8, 0.6, 0.75])
        self.assertTrue(row["is_partial_shipment"])
        self.assertAlmostEqual(row["supplier_risk_score"], 0.2)
        self.assertEqual(row["expected_cases_from_fill_rate"], 92)
        self.assertEqual(row["distance_per_planned_day"], 30)
        self.assertTrue(pd.isna(engineered.loc[1, "is_partial_shipment"]))
        self.assertTrue(pd.isna(engineered.loc[1, "shipped_to_confirmed_ratio"]))
        self.assertTrue(pd.isna(engineered.loc[1, "carrier_historical_delay_days"]))
        self.assertTrue(pd.notna(cleaned.loc[1, "carrier_historical_delay_days"]))

    def test_sklearn_preprocessors_impute_and_ignore_unseen_categories(self):
        train = pd.DataFrame({"number": [2., 6., np.nan], "mode": ["Road", "Air", "Road"]})
        test = pd.DataFrame({"number": [np.nan, 6.], "mode": ["Ocean", "Road"]})
        for builder, expected in ((build_linear_preprocessor, [0., np.sqrt(1.5)]),
                                  (build_tree_preprocessor, [4., 6.])):
            with self.subTest(builder=builder.__name__):
                transformer = builder(["number"], ["mode"]).fit(train)
                result = transformer.transform(test)
                np.testing.assert_allclose(result[:, 0], expected)
                np.testing.assert_array_equal(result[:, 1:], [[0, 0], [0, 1]])

    def test_catboost_inputs_keep_categories_and_numeric_missing(self):
        frame = pd.DataFrame({"number": pd.Series([2, pd.NA], dtype="Int64"),
                              "mode": pd.Categorical(["Air", None]), "target": [7, 9]})
        result, categories = prepare_catboost_features(frame, ["number"], ["mode"])
        self.assertEqual(list(result.columns), ["number", "mode"])
        self.assertEqual(categories, ["mode"])
        self.assertEqual(result["mode"].tolist(), ["Air", "__missing__"])
        self.assertTrue(np.isnan(result.loc[1, "number"]))
        empty, _ = prepare_catboost_features(frame.iloc[:0], ["number"], ["mode"])
        self.assertEqual(empty.shape, (0, 2))

    def test_chronological_split_holds_cutoff_day_together(self):
        orders = pd.DataFrame({"po_creation_date": ["2024-12-31", "2024-11-30", "2024-12-31",
                                                    "2024-12-01", "2024-10-01"]})
        train, test = chronological_train_test_split(orders)
        self.assertEqual(train.index.tolist(), [4, 1, 3])
        self.assertEqual(test.index.tolist(), [0, 2])
        self.assertLess(train["po_creation_date"].max(), test["po_creation_date"].min())

    def test_chronological_split_rejects_invalid_dates_or_fraction(self):
        same_day = pd.DataFrame({"po_creation_date": ["2024-12-31", "2024-12-31 09:00"]})
        same_day["po_creation_date"] = pd.to_datetime(same_day["po_creation_date"], format="mixed")
        for frame in (same_day, same_day.iloc[:0], same_day.assign(po_creation_date=[pd.NaT, pd.Timestamp("2024-12-31")])):
            with self.assertRaisesRegex(ValueError, "at least two distinct dates and no missing dates"):
                chronological_train_test_split(frame)
        with self.assertRaisesRegex(ValueError, "test_size"):
            chronological_train_test_split(same_day, test_size=1)


if __name__ == "__main__":
    unittest.main()
