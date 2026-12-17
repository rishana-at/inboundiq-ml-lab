"""Smoke-test the linked synthetic dataset; the full validator belongs to Phase 3."""

import unittest

import pandas as pd

from src.data_generation.generate_data import HISTORY_END, generate_inbound_tables


class InboundDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = generate_inbound_tables()

    def test_early_booked_trucks_can_arrive_but_not_post_before_the_slot(self):
        t = self.tables
        booked = t["appointment_asns"].merge(t["dock_appointments"], on="appointment_id")
        current = booked.sort_values("available_at").drop_duplicates("asn_id", keep="last")
        receipts = t["goods_receipts"].merge(current[["asn_id", "appointment_date"]], on="asn_id")
        self.assertTrue(receipts.actual_arrival_at.dt.normalize().lt(receipts.appointment_date).any())
        self.assertTrue(receipts.receipt_date.ge(receipts.appointment_date).all())

    def test_keys_are_present_and_unique(self):
        keys = {
            "fiscal_calendar": "calendar_date", "categories": "category_id", "skus": "sku_id",
            "planners": "planner_id", "planner_categories": "planner_id category_id",
            "suppliers": "supplier_id", "distribution_centres": "dc_id", "carriers": "carrier_id",
            "dc_doors": "door_id", "dc_chambers": "chamber_id", "dc_category_chambers": "dc_id category_id",
            "replenishment_plans": "plan_id", "planned_arrivals": "planned_arrival_id",
            "inbound_plans": "mabd_id", "purchase_orders": "po_id", "purchase_order_lines": "po_line_id",
            "planned_arrival_po_allocations": "allocation_id", "supplier_acknowledgements": "acknowledgement_id",
            "asns": "asn_id", "dock_appointments": "appointment_id", "appointment_asns": "appointment_id asn_id",
            "goods_receipts": "grn_id", "dc_capacity": "capacity_id", "dc_chamber_limits": "capacity_id chamber_id",
            "supplier_performance": "supplier_performance_id", "ly_actuals": "ly_actual_id",
            "inventory_availability": "dc_id sku_id inventory_date",
        }
        tables = self.tables
        self.assertEqual(set(tables), set(keys))
        for name, key in keys.items():
            with self.subTest(name=name):
                self.assertFalse(tables[name].empty)
                self.assertFalse(tables[name][key.split()].isna().any().any())
                self.assertFalse(tables[name].duplicated(key.split()).any())
        self.assertTrue(tables["purchase_order_lines"].po_id.duplicated().any())
        self.assertTrue(tables["asns"].po_line_id.duplicated().any())
        self.assertTrue(tables["goods_receipts"].po_line_id.duplicated().any())

    def test_foreign_keys_and_allocated_balances(self):
        tables = self.tables
        parents = {
            "po_id": "purchase_orders", "po_line_id": "purchase_order_lines",
            "supplier_id": "suppliers", "planner_id": "planners", "sku_id": "skus",
            "category_id": "categories", "dc_id": "distribution_centres",
            "door_id": "dc_doors", "chamber_id": "dc_chambers", "capacity_id": "dc_capacity",
            "carrier_id": "carriers", "plan_id": "replenishment_plans", "mabd_id": "inbound_plans",
            "planned_arrival_id": "planned_arrivals", "asn_id": "asns", "appointment_id": "dock_appointments",
        }
        for name, frame in tables.items():
            for column, parent in parents.items():
                if column in frame and name != parent:
                    with self.subTest(name=name, column=column):
                        self.assertTrue(frame[column].dropna().isin(tables[parent][column]).all())
        lots = tables["planned_arrivals"].set_index("planned_arrival_id")
        allocations = tables["planned_arrival_po_allocations"]
        allocated_cases = allocations.groupby("planned_arrival_id").allocated_cases.sum()
        self.assertTrue(allocated_cases.le(lots.planned_cases.reindex(allocated_cases.index)).all())
        allocated = allocated_cases.reindex(lots.index, fill_value=0)
        self.assertTrue(allocated.eq(0).any())
        self.assertTrue(allocated.eq(lots.planned_cases).any())
        self.assertTrue((allocated.gt(0) & allocated.lt(lots.planned_cases)).any())
        lines = tables["purchase_order_lines"].set_index("po_line_id")
        matched = allocations.join(lots[["dc_id", "category_id", "available_at"]], on="planned_arrival_id", rsuffix="_plan")
        matched = matched.join(lines[["dc_id", "category_id", "ordered_cases"]], on="po_line_id", rsuffix="_po")
        self.assertTrue(matched.dc_id.eq(matched.dc_id_po).all())
        self.assertTrue(matched.category_id.eq(matched.category_id_po).all())
        self.assertTrue(matched.available_at.ge(matched.available_at_plan).all())
        self.assertTrue(matched.allocated_cases.le(matched.ordered_cases).all())

    def test_dates_and_quantities_follow_the_order_lifecycle(self):
        tables = self.tables
        lines = tables["purchase_order_lines"].merge(tables["purchase_orders"], on="po_id").set_index("po_line_id")
        ack = tables["supplier_acknowledgements"].join(lines[["po_creation_date", "ordered_cases"]], on="po_line_id")
        self.assertTrue(ack.acknowledgement_date.gt(ack.po_creation_date).all())
        self.assertTrue(ack.revised_sta.ge(ack.acknowledgement_date).all())
        self.assertTrue(ack.acknowledged_quantity.le(ack.ordered_cases).all())
        self.assertTrue(ack.acknowledged_quantity.lt(ack.ordered_cases).any())
        asns = tables["asns"].join(lines[["po_creation_date", "ordered_cases"]], on="po_line_id")
        self.assertTrue(asns.shipment_date.gt(asns.po_creation_date).all())
        self.assertTrue(asns.eta.gt(asns.shipment_date).all())
        self.assertTrue(asns.available_at.ge(asns.shipment_date).all())
        known_totals = asns.groupby("po_line_id").shipped_cases.sum()
        self.assertTrue(known_totals.le(lines.ordered_cases.reindex(known_totals.index)).all())
        acknowledged = ack.set_index("po_line_id").acknowledged_quantity
        comparable = known_totals.index.intersection(acknowledged.index)
        self.assertTrue(known_totals.loc[comparable].le(acknowledged.loc[comparable]).all())
        receipts = tables["goods_receipts"].join(
            asns.set_index("asn_id")[["shipment_date", "shipped_cases"]], on="asn_id",
        )
        known = receipts.dropna(subset=["asn_id"])
        self.assertTrue(known.actual_arrival_at.ge(known.shipment_date).all())
        self.assertTrue(receipts.posted_at.ge(receipts.actual_arrival_at).all())
        self.assertTrue(receipts.posted_at.lt(HISTORY_END).all())
        self.assertTrue(receipts.asn_id.isna().any())
        received = known.groupby("asn_id").grn_qty.sum()
        self.assertTrue(received.le(asns.set_index("asn_id").shipped_cases.reindex(received.index)).all())
        for name, frame in tables.items():
            case_cols = frame.filter(regex=r"(_cases$|_qty$|_quantity$|^cases_per_day$)")
            with self.subTest(name=name):
                self.assertFalse(case_cols.lt(0).any().any())

    def test_rescheduled_appointments_preserve_history(self):
        appointments = self.tables["dock_appointments"].set_index("appointment_id")
        replacements = appointments.dropna(subset=["replaces_appointment_id"]).join(
            appointments[["appointment_date", "available_at", "dc_id"]], on="replaces_appointment_id", rsuffix="_previous",
        )
        self.assertFalse(replacements.empty)
        self.assertTrue(replacements.appointment_date.gt(replacements.appointment_date_previous).all())
        self.assertTrue(replacements.available_at.gt(replacements.available_at_previous).all())
        self.assertTrue(replacements.dc_id.eq(replacements.dc_id_previous).all())

    def test_historical_outputs_come_from_posted_receipts(self):
        tables = self.tables
        history = tables["ly_actuals"]
        grns = tables["goods_receipts"]
        eligible = grns.receipt_date.isin(history.prior_year_calendar_date)
        self.assertEqual(history.received_cases.sum(), grns.loc[eligible, "grn_qty"].sum())
        performance = tables["supplier_performance"]
        self.assertTrue(performance.available_at.gt(performance.performance_period).all())
        for metric in ("on_time_percentage", "fill_rate", "asn_percentage"):
            self.assertTrue(performance[metric].between(0, 1).all())
        stock = tables["inventory_availability"]
        sku = tables["purchase_order_lines"].set_index("po_line_id").sku_id
        posted = grns.join(sku, on="po_line_id")
        total = posted.groupby(["dc_id", "sku_id"]).grn_qty.sum()
        last = stock.loc[stock.inventory_date.eq(stock.inventory_date.max())].set_index(["dc_id", "sku_id"])
        pd.testing.assert_series_equal(last.on_hand_cases, total.reindex(last.index), check_names=False)

    def test_same_seed_reproduces_tables(self):
        first = generate_inbound_tables(seed=10, n_orders=200)
        second = generate_inbound_tables(seed=10, n_orders=200)
        for name in first:
            pd.testing.assert_frame_equal(first[name], second[name])
        other_seed = generate_inbound_tables(seed=11, n_orders=200)
        self.assertFalse(first["purchase_orders"].equals(other_seed["purchase_orders"]))
