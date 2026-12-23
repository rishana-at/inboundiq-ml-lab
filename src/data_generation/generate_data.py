"""Generate linked synthetic inbound-planning CSVs without training a model."""

import json

import numpy as np
import pandas as pd

from src.utils.config import (
    ACTIVITY_START, HISTORY_END, HISTORY_START, N_PURCHASE_ORDERS, N_REPLENISHMENT_PLANS,
    PLAN_END, RANDOM_SEED, RAW_DATA_DIR, SEASONALITY_CONFIG,
)

DAY = pd.Timedelta(days=1)
HISTORY_START = pd.Timestamp(HISTORY_START)
HISTORY_END = pd.Timestamp(HISTORY_END)
ACTIVITY_START = pd.Timestamp(ACTIVITY_START)
PLAN_END = pd.Timestamp(PLAN_END)
LY_START = HISTORY_START + pd.DateOffset(years=1)
STOCK_START = HISTORY_END - 100 * DAY
# North-American suppliers ship domestically by road; overseas suppliers fly or sail.
COUNTRIES = ("United States", "Canada", "Mexico", "China", "India", "Vietnam")
NA_COUNTRIES = COUNTRIES[:3]
CATEGORIES = (
    "Grocery", "Apparel", "Homeware", "Electronics", "Health & Beauty", "Frozen",
    "Produce", "Beverages", "Seasonal", "Pet Care", "Toys", "Household",
)

# Four fictional supplier names per country, in the same order as supplier_profiles().
SUPPLIER_NAMES = (
    "Heartland Foods Corp", "BlueRidge Foods Inc", "Great Plains Provisions LLC", "Pacific Harvest Foods Inc",
    "Maple North Foods Ltd", "Ontario Provisions Inc", "Prairie Harvest Foods Ltd", "Lakeside Supply Co Ltd",
    "Azteca Foods SA de CV", "Baja Produce SA", "Monterrey Supply SA de CV", "Sonora Agro SA",
    "Pearl Delta Exports Co Ltd", "Yangtze Foods Co Ltd", "Silk Road Supply Co Ltd", "Great Wall Provisions Co Ltd",
    "Ganges Trading Pvt Ltd", "Deccan Agro Pvt Ltd", "Mumbai Merchants Pvt Ltd", "Himalaya Foods Pvt Ltd",
    "Mekong Delta Foods Co Ltd", "Saigon Supply Co", "Hanoi Provisions JSC", "Tonkin Trading Co",
)

PLANNER_NAMES = (
    "Amelia Hart", "Ravi Menon", "Sofia Marek", "Tom Okafor",
    "Lucy Chen", "Omar Haddad", "Grace Adeyemi", "Jack Doyle",
)

# Road x4, Air x4, Ocean x4 — same order as the carrier_type loop below.
CARRIER_NAMES = (
    "M6 Express Logistics", "Greenway Haulage", "Swiftline Freight", "Northstar Trucking",
    "Skylift Air Cargo", "JetStream Freight", "AeroBridge Logistics", "CloudNine Cargo",
    "BlueAnchor Shipping", "Meridian Seaways", "HarbourLine Freight", "TidalWave Shipping",
)

# Fifteen product names x two pack sizes give thirty SKU names per category.
SKU_PRODUCTS = {
    "Grocery": ("Penne Pasta", "Basmati Rice", "Olive Oil", "Chopped Tomatoes", "Baked Beans",
                "Cornflakes", "Instant Coffee", "Green Tea Bags", "Peanut Butter", "Tomato Ketchup",
                "Plain Flour", "Granulated Sugar", "Table Salt", "Apple Juice", "Coconut Milk"),
    "Apparel": ("Cotton T-Shirt", "Denim Jeans", "Hooded Sweatshirt", "Polo Shirt", "Running Shorts",
                "Winter Jacket", "Wool Scarf", "Sports Socks 3pk", "Chino Trousers", "Rain Coat",
                "Fleece Jumper", "Swim Shorts", "Baseball Cap", "Yoga Leggings", "Canvas Trainers"),
    "Homeware": ("Duvet Set", "Bath Towel", "Ceramic Mug 4pk", "Storage Box", "Table Lamp",
                 "Bath Mat", "Kitchen Knife", "Chopping Board", "Laundry Basket", "Picture Frame",
                 "Door Mat", "Cushion Cover", "Clothes Airer", "Waste Bin", "Curtain Pair"),
    "Electronics": ("Bluetooth Speaker", "USB-C Cable", "Wireless Mouse", "Power Bank", "Earbuds",
                    "HDMI Cable", "Smart Bulb", "Webcam", "Keyboard", "Phone Case",
                    "Tablet Stand", "Extension Lead", "AA Batteries 8pk", "Memory Card", "Travel Adapter"),
    "Health & Beauty": ("Shampoo", "Conditioner", "Body Wash", "Hand Cream", "Face Moisturiser",
                        "Sunscreen SPF50", "Toothpaste", "Dental Floss", "Deodorant", "Razor Blades",
                        "Vitamin C Tablets", "Multivitamins", "Lip Balm", "Hair Serum", "Cotton Pads"),
    "Frozen": ("Garden Peas", "Margherita Pizza", "Fish Fingers", "Vanilla Ice Cream", "Mixed Berries",
               "Chicken Nuggets", "Garlic Bread", "Sweetcorn", "Beef Burgers", "Oven Chips",
               "Vegetable Stir Fry", "Spring Rolls", "Frozen Yoghurt", "Hash Browns", "Berry Smoothie Mix"),
    "Produce": ("Bananas", "Gala Apples", "Cherry Tomatoes", "Carrots", "Broccoli",
                "Baby Spinach", "Red Onions", "Avocados", "Lemons", "Red Peppers",
                "Cucumber", "Sweet Potatoes", "White Mushrooms", "Spring Onions", "Ginger Root"),
    "Beverages": ("Cola", "Orange Juice", "Sparkling Water", "Energy Drink", "Apple Juice",
                  "Iced Tea", "Lemonade", "Tonic Water", "Cold Brew Coffee", "Ginger Beer",
                  "Sports Drink", "Coconut Water", "Oat Milk", "Cranberry Juice", "Mineral Water"),
    "Seasonal": ("Christmas Baubles", "Advent Calendar", "Easter Eggs", "Pumpkin Lantern", "Valentine Cards",
                 "Fireworks Selection", "Beach Bucket Set", "Picnic Blanket", "BBQ Skewers", "Gift Wrap Roll",
                 "Halloween Sweets", "Sun Hat", "Festive Wreath", "Party Poppers", "Seed Starter Kit"),
    "Pet Care": ("Dog Biscuits", "Cat Kibble", "Cat Litter", "Bird Seed Mix", "Dog Chew Sticks",
                 "Aquarium Flakes", "Rabbit Pellets", "Pet Shampoo", "Puppy Training Pads", "Cat Treats",
                 "Dog Tennis Balls", "Hamster Bedding", "Flea Collar", "Pet Wipes", "Turtle Pellets"),
    "Toys": ("Building Blocks", "Plush Bear", "Remote Control Car", "Jigsaw Puzzle", "Board Game",
             "Colouring Set", "Action Figure", "Toy Train Set", "Skipping Rope", "Water Pistol",
             "Science Kit", "Doll House Set", "Foam Football", "Play Dough 4pk", "Card Game"),
    "Household": ("Washing-Up Liquid", "Laundry Detergent", "Disinfectant Spray", "Bin Liners", "Kitchen Roll",
                  "Sponge Scourers", "Glass Cleaner", "Toilet Paper 9pk", "Air Freshener", "Bleach",
                  "Dishwasher Tablets", "Floor Cleaner", "Fabric Softener", "Microfibre Cloths", "Rubber Gloves"),
}
SKU_SIZES = {
    "Grocery": ("500 g", "1 kg"), "Apparel": ("One Size", "Multipack"), "Homeware": ("Standard", "Large"),
    "Electronics": ("Single", "Twin Pack"), "Health & Beauty": ("250 ml", "500 ml"),
    "Frozen": ("450 g", "900 g"), "Produce": ("500 g", "1 kg"), "Beverages": ("330 ml", "1 L"),
    "Seasonal": ("Single", "Set"), "Pet Care": ("1 kg", "3 kg"), "Toys": ("Single", "Deluxe"),
    "Household": ("500 ml", "1 L"),
}


def table(columns, rows):
    return pd.DataFrame.from_records(rows, columns=columns.split())


def us_holidays(years):
    """Major US business holidays by calendar year (fixed + observed weekday rules)."""
    days = {}
    for year in years:
        days[pd.Timestamp(year, 1, 1)] = "New Year's Day"
        days[pd.Timestamp(year, 7, 4)] = "Independence Day"
        days[pd.Timestamp(year, 11, 11)] = "Veterans Day"
        days[pd.Timestamp(year, 12, 25)] = "Christmas Day"
        may = pd.date_range(f"{year}-05-01", f"{year}-05-31")
        days[may[may.dayofweek == 0][-1]] = "Memorial Day"           # last Monday of May
        sep = pd.date_range(f"{year}-09-01", f"{year}-09-07")
        days[sep[sep.dayofweek == 0][0]] = "Labor Day"               # first Monday of September
        nov = pd.date_range(f"{year}-11-01", f"{year}-11-28")
        days[nov[nov.dayofweek == 3][3]] = "Thanksgiving"            # fourth Thursday of November
    return days


def reference_tables():
    dates = pd.date_range(HISTORY_START, PLAN_END + 60 * DAY)
    iso = dates.isocalendar()
    # The lab uses ISO weeks as its synthetic fiscal calendar, not a retailer's fiscal rule.
    holidays = {d.strftime("%m-%d"): name for d, name in us_holidays(dates.year.unique()).items()}
    fiscal = pd.DataFrame({
        "calendar_date": dates, "fiscal_year": iso.year.to_numpy(),
        "fiscal_week": iso.week.to_numpy(),
        "fiscal_period": np.minimum(np.searchsorted((4, 8, 13, 17, 21, 26, 30, 34, 39, 43, 47, 52), iso.week) + 1, 12),
        "day_of_week": dates.dayofweek + 1,
        "holiday_name": dates.strftime("%m-%d").map(holidays),
    })
    fiscal["holiday_flag"] = fiscal["holiday_name"].notna()

    categories = table("category_id category_name", enumerate(CATEGORIES, 1))
    # Five US DCs spanning the four continental time zones. Business timestamps are
    # recorded in the local time of the DC that owns the record.
    dcs = table("dc_id dc_name location time_zone", [
        (1, "Atlanta DC", "Atlanta, GA", "America/New_York"),
        (2, "Columbus DC", "Columbus, OH", "America/New_York"),
        (3, "Dallas DC", "Dallas, TX", "America/Chicago"),
        (4, "Denver DC", "Denver, CO", "America/Denver"),
        (5, "Reno DC", "Reno, NV", "America/Los_Angeles"),
    ])
    return {
        "fiscal_calendar": fiscal,
        "categories": categories,
        "skus": table("sku_id category_id sku_name", (
            (100 * category + variant, category, f"{product} {size}")
            for category, name in categories.itertuples(index=False, name=None)
            for variant, (product, size) in enumerate(
                ((p, s) for p in SKU_PRODUCTS[name] for s in SKU_SIZES[name]), 1
            )
        )),
        "planners": table("planner_id planner_name", enumerate(PLANNER_NAMES, 1)),
        "planner_categories": table("planner_id category_id", (
            (1 + (category - 1) % 8, category) for category in categories.category_id
        )),
        "distribution_centres": dcs,
        "carriers": table("carrier_id carrier_name carrier_type", (
            (i, carrier_name, mode)
            for i, (carrier_name, mode) in enumerate(
                zip(CARRIER_NAMES, ("Road",) * 4 + ("Air",) * 4 + ("Ocean",) * 4), 1
            )
        )),
        "dc_doors": table("door_id dc_id door_type", (
            (dc * 10 + i, dc, "Chilled" if i <= 2 else "General")
            for dc in dcs.dc_id for i in range(1, 9)
        )),
        "dc_chambers": table("chamber_id dc_id chamber_name chamber_capacity", (
            (dc * 10 + i, dc, name, maximum)
            for dc in dcs.dc_id
            for i, (name, maximum) in enumerate((("Ambient", 13_000), ("Chilled", 5_000), ("Frozen", 3_000)), 1)
        )),
        "dc_category_chambers": table("dc_id category_id chamber_id", (
            (dc, category, dc * 10 + {6: 3, 7: 2}.get(category, 1))
            for dc in dcs.dc_id for category in categories.category_id
        )),
    }


def supplier_profiles():
    # These profiles drive behaviour. The exported historical rates come from actual events.
    return [
        (country, on_time, fill, asn_rate)
        for country in COUNTRIES
        for on_time, fill, asn_rate in (
            (.95, .99, .99), (.67, .96, .88), (.88, .80, .93), (.75, .88, .72),
        )
    ]


SEASONALITY = json.loads(SEASONALITY_CONFIG.read_text(encoding="utf-8"))


def seasonal_profile():
    """Monthly multipliers per category id — a synthetic driver, not output data."""
    return {i + 1: SEASONALITY["categories"][c]["monthly_multiplier"] for i, c in enumerate(CATEGORIES)}


def year_variation(rng):
    """One drift factor per category per calendar year so seasons differ year to year."""
    lo, hi = (SEASONALITY["yearly_variation"][k] for k in ("min", "max"))
    years = range(HISTORY_START.year, PLAN_END.year + 1)
    return {(cat, year): rng.uniform(lo, hi) for cat in range(1, len(CATEGORIES) + 1) for year in years}


def seasonal_factor(profile, drift, category, date):
    return profile[category][date.month - 1] * drift[category, date.year]


def build_plans(rng, tables, season, drift):
    dates = pd.date_range(ACTIVITY_START, PLAN_END)
    dc_choices = (.32, .25, .19, .14, .10)
    plan_rows, arrival_rows = [], []
    for plan_id in range(1, N_REPLENISHMENT_PLANS + 1):
        due = pd.Timestamp(rng.choice(dates))
        dc = int(rng.choice(range(1, 6), p=dc_choices))
        category = int(rng.integers(1, 13))
        peak = seasonal_factor(season, drift, category, due)
        cases = round(rng.lognormal(6.8, .55) * peak)
        planning_date = due - 60 * DAY
        planner = 1 + (category - 1) % 8
        plan_rows.append((plan_id, dc, category, planning_date, cases, planner))
        portions = [cases // 2, cases - cases // 2] if plan_id % 4 == 0 else [cases]
        for portion in portions:
            arrival_rows.append((len(arrival_rows) + 1, plan_id, dc, category, due, portion, planning_date))

    plans = table("plan_id dc_id category_id planning_date planned_cases planner_id", plan_rows)
    arrivals = table(
        "planned_arrival_id plan_id dc_id category_id planned_arrival_date planned_cases available_at", arrival_rows,
    )
    baseline = arrivals.groupby(["dc_id", "category_id", "planned_arrival_date"], as_index=False).agg(
        planned_cases=("planned_cases", "sum"), available_at=("available_at", "min"),
    ).rename(columns={"planned_arrival_date": "mabd"})
    baseline.insert(0, "mabd_id", range(1, len(baseline) + 1))
    baseline["fiscal_week"] = baseline["mabd"].dt.isocalendar().week
    tables.update(replenishment_plans=plans, planned_arrivals=arrivals, inbound_plans=baseline)


def generate_orders(rng, tables, profiles, n_orders, season, drift):
    orders, lines, acknowledgements, allocations = [], [], [], []
    shipments, receipts, appointments, bookings = [], [], [], []
    plan_lots = list(tables["planned_arrivals"].itertuples(index=False))
    eligible = rng.permutation([i for i, lot in enumerate(plan_lots) if lot.planned_arrival_date < HISTORY_END + 30 * DAY])
    mabd_ids = tables["inbound_plans"].set_index(["dc_id", "category_id", "mabd"]).mabd_id.to_dict()
    holiday_dates = set(tables["fiscal_calendar"].loc[lambda frame: frame.holiday_flag, "calendar_date"])
    history_dates = pd.date_range(ACTIVITY_START, HISTORY_END - DAY)
    last_slot = {}

    for po_id in range(1, n_orders + 1):
        supplier = int(rng.integers(1, len(profiles) + 1))
        country, on_time, fill, asn_rate = profiles[supplier - 1]
        lot = plan_lots[eligible[po_id - 1]] if po_id <= min(round(n_orders * .20), len(eligible)) else None
        dc = lot.dc_id if lot else int(rng.choice(range(1, 6), p=(.32, .25, .19, .14, .10)))
        first_category = lot.category_id if lot else int(rng.integers(1, 13))
        planner = 1 + (first_category - 1) % 8
        mode = "Road" if country in NA_COUNTRIES else ("Air" if rng.random() < .16 else "Ocean")
        # US road ~3d; Canada/Mexico add a customs day; overseas ocean ~3 weeks (Vietnam longer).
        route_days = {"Road": 3, "Air": 5, "Ocean": 21}[mode]
        route_days += 1 if country in ("Canada", "Mexico") else (3 if country == "Vietnam" and mode == "Ocean" else 0) + int(rng.integers(0, 4))
        lead_days = route_days + int(rng.integers(5, 11))
        created = lot.planned_arrival_date - lead_days * DAY if lot else pd.Timestamp(rng.choice(history_dates))
        if created >= HISTORY_END:
            continue
        orders.append((po_id, supplier, planner, created))
        n_lines = int(rng.choice((1, 2, 3), p=(.53, .34, .13)))
        remaining_plan = lot.planned_cases if lot else 0
        for line_no in range(n_lines):
            line_id = len(lines) + 1
            category = first_category
            sku = 100 * category + int(rng.integers(1, 17))
            due = created + lead_days * DAY
            linked = lot is not None and remaining_plan > 0 and (line_no == 0 or po_id % 3 == 0)
            peak = seasonal_factor(season, drift, category, due)
            ordered = max(12, round(rng.lognormal(5.9, .62) * peak))
            if linked:
                share = rng.uniform(.55, 1)
                planned_allocation = remaining_plan if share >= .80 else int(remaining_plan * share)
                allocated = max(1, min(ordered, planned_allocation))
                allocations.append((len(allocations) + 1, lot.planned_arrival_id, line_id, allocated, created))
                remaining_plan -= allocated
            mabd = mabd_ids.get((dc, category, due))
            ack_date = created + int(rng.integers(1, 4)) * DAY
            confirmed_ship_date = due - route_days * DAY
            partial_ack = rng.random() < (1 - fill) * 2 + .10
            confirmed = max(1, int(ordered * rng.uniform(.55, .95))) if partial_ack else ordered
            if ack_date < HISTORY_END and rng.random() < .81:
                acknowledgements.append((len(acknowledgements) + 1, line_id, confirmed, ack_date, confirmed_ship_date, ack_date))

            # A missing ASN only hides the notification. The goods can still arrive.
            closed_at = None
            if rng.random() < .94:
                prep_delay = 0 if rng.random() < on_time else int(rng.integers(2, 8))
                shipped = max(1, int(confirmed * rng.uniform(.62, .94))) if rng.random() < .17 else confirmed
                splits = [shipped]
                if shipped >= 4 and rng.random() < .22:
                    splits = [shipped // 2, shipped - shipped // 2]
                posted_times = []
                for part, quantity in enumerate(splits):
                    dispatched = confirmed_ship_date + (prep_delay + part * 2) * DAY
                    if dispatched >= HISTORY_END:
                        break
                    carrier = int(rng.choice({"Road": (1, 2, 3, 4), "Air": (5, 6, 7, 8), "Ocean": (9, 10, 11, 12)}[mode]))
                    eta = dispatched + route_days * DAY
                    disruption = int(rng.integers(12, 28)) if rng.random() < .012 else 0
                    congestion = int(eta.month in (10, 11, 12) and rng.random() < .3)
                    actual = eta + (int(rng.integers(-2, 2)) + congestion + (carrier % 4 == 0) + disruption) * DAY
                    actual += DAY if actual in holiday_dates else pd.Timedelta(0)
                    receiving_day = actual
                    reported_at = dispatched + int(rng.integers(0, 2)) * DAY
                    shipment_id = f"SHP-{line_id:05}-{part + 1}"
                    asn = None
                    if reported_at < HISTORY_END and rng.random() < asn_rate:
                        asn = len(shipments) + 1
                        distance = int(rng.integers(150, 1500) if mode == "Road" else rng.integers(3500, 16000))
                        shipments.append((asn, shipment_id, line_id, carrier, quantity, dispatched, eta, distance, reported_at))
                    if asn is not None and rng.random() < .24:
                        slot_day = max(eta, reported_at + DAY)
                        replacement = None
                        for rebook in range(1 + int(rng.random() < .16)):
                            booked_at = reported_at if rebook == 0 else slot_day - DAY
                            if booked_at >= HISTORY_END or booked_at > receiving_day:
                                break
                            if rebook:
                                slot_day += DAY
                            # Move to the next date if all matching door slots are booked.
                            doors = [dc * 10 + i for i in (range(1, 3) if category in (6, 7) else range(3, 9))]
                            while True:
                                open_slots = [(door, hour) for door in doors for hour in range(7, 19, 2)
                                              if (door, slot_day, hour) not in last_slot]
                                if open_slots:
                                    break
                                slot_day += DAY
                            door, hour = open_slots[int(rng.integers(0, len(open_slots)))]
                            appt_id = len(appointments) + 1
                            last_slot[door, slot_day, hour] = appt_id
                            appointments.append((appt_id, dc, carrier, door, slot_day, f"{hour:02}:00", "booked",
                                                 replacement, None, booked_at))
                            bookings.append((appt_id, asn))
                            replacement = appt_id
                            receiving_day = max(receiving_day, slot_day)

                    arrived_at = actual + pd.Timedelta(hours=8)
                    posted = receiving_day + int(rng.random() < .20) * DAY
                    received = max(1, int(quantity * rng.uniform(.78, .96))) if rng.random() < (1 - fill) else quantity
                    receipt_parts = [received // 2, received - received // 2] if received >= 4 and rng.random() < .19 else [received]
                    for offset, grn_qty in enumerate(receipt_parts):
                        receipt_date = posted + offset * DAY
                        posted_at = receipt_date + pd.Timedelta(hours=15)
                        if posted_at < HISTORY_END:
                            receipts.append((len(receipts) + 1, line_id, dc, receipt_date, asn if reported_at <= posted_at else None,
                                             shipment_id, grn_qty, arrived_at, posted_at))
                            posted_times.append(posted_at)
                        else:
                            break
                    else:
                        continue
                    break
                else:
                    if len(posted_times) >= len(splits):
                        closed_at = max(posted_times)
            lines.append((line_id, po_id, sku, category, dc, ordered, due, mabd, closed_at))

    tables.update(
        purchase_orders=table("po_id supplier_id planner_id po_creation_date", orders),
        purchase_order_lines=table("po_line_id po_id sku_id category_id dc_id ordered_cases due_date mabd_id closed_at", lines),
        planned_arrival_po_allocations=table("allocation_id planned_arrival_id po_line_id allocated_cases available_at", allocations),
        supplier_acknowledgements=table("acknowledgement_id po_line_id acknowledged_quantity acknowledgement_date revised_sta available_at", acknowledgements),
        asns=table("asn_id shipment_id po_line_id carrier_id shipped_cases shipment_date eta distance_km available_at", shipments),
        goods_receipts=table("grn_id po_line_id dc_id receipt_date asn_id shipment_id grn_qty actual_arrival_at posted_at", receipts),
        dock_appointments=table("appointment_id dc_id carrier_id door_id appointment_date slot_time appointment_status replaces_appointment_id recommendation_id available_at", appointments),
        appointment_asns=table("appointment_id asn_id", bookings),
    )
    for name, key in (("purchase_order_lines", "mabd_id"), ("goods_receipts", "asn_id"),
                      ("dock_appointments", "replaces_appointment_id"), ("dock_appointments", "recommendation_id")):
        tables[name][key] = tables[name][key].astype("Int64")



def build_capacity(rng, tables):
    capacity, limits = [], []
    for dc in tables["distribution_centres"].dc_id:
        chambers = tables["dc_chambers"].loc[lambda frame: frame.dc_id.eq(dc)]
        for date in pd.date_range(HISTORY_START, PLAN_END):
            doors = 8 if date.dayofweek < 5 else 5
            doors -= int(rng.random() < .12)
            cases = round((3400 - (dc - 1) * 240) * doors / 8 * rng.uniform(.82, 1.18))
            if rng.random() < .06:
                cases = round(cases * .38)
            capacity_id = len(capacity) + 1
            capacity.append((capacity_id, dc, date, cases, doors, date - 14 * DAY))
            for index, chamber_id in enumerate(chambers.chamber_id):
                limits.append((capacity_id, chamber_id, round(cases * (.77, .33, .23)[index])))
    tables["dc_capacity"] = table("capacity_id dc_id capacity_date cases_per_day available_doors available_at", capacity)
    tables["dc_chamber_limits"] = table("capacity_id chamber_id cases_per_day", limits)


def build_receipt_history(tables, profiles):
    receipts = tables["goods_receipts"].merge(
        tables["purchase_order_lines"][["po_line_id", "sku_id", "category_id", "po_id", "due_date", "ordered_cases", "closed_at"]],
        on="po_line_id",
    )
    receipts = receipts.merge(tables["purchase_orders"][["po_id", "supplier_id"]], on="po_id")
    # A supplier period only includes lines closed in that month, not future receipts.
    completed = receipts.dropna(subset=["closed_at"])
    by_line = completed.groupby(
        ["supplier_id", "po_line_id", "closed_at", "due_date", "ordered_cases"], as_index=False,
    ).agg(first_arrival=("actual_arrival_at", "min"), received_cases=("grn_qty", "sum"))
    by_line["on_time"] = by_line.first_arrival.dt.normalize().le(by_line.due_date)
    by_line["performance_period"] = by_line.closed_at.dt.to_period("M").dt.start_time
    performance = by_line.groupby(["supplier_id", "performance_period"], as_index=False).agg(
        on_time_percentage=("on_time", "mean"), received_cases=("received_cases", "sum"),
        ordered_cases=("ordered_cases", "sum"),
    )
    completed = completed.assign(
        performance_period=completed.closed_at.dt.to_period("M").dt.start_time,
        has_asn=completed.asn_id.notna(),
    )
    coverage = completed.groupby(["supplier_id", "performance_period", "shipment_id"]).has_asn.max()
    coverage = coverage.groupby(level=[0, 1]).mean().rename("asn_percentage")
    performance = performance.join(coverage, on=["supplier_id", "performance_period"])
    performance["fill_rate"] = performance.received_cases / performance.ordered_cases
    performance["available_at"] = performance.performance_period + pd.offsets.MonthBegin(1)
    performance.insert(0, "supplier_performance_id", range(1, len(performance) + 1))
    tables["supplier_performance"] = performance.drop(columns=["received_cases", "ordered_cases"])

    suppliers = table("supplier_id supplier_name supplier_country", (
        (i, supplier_name, profile[0])
        for i, (supplier_name, profile) in enumerate(zip(SUPPLIER_NAMES, profiles), 1)
    ))
    # Master history is a dated warm-up scorecard, not an end-of-dataset value.
    warmup = performance.loc[performance.available_at.le(LY_START)].groupby("supplier_id").agg(
        historical_on_time_percentage=("on_time_percentage", "mean"),
        historical_fill_rate=("fill_rate", "mean"),
        historical_asn_percentage=("asn_percentage", "mean"),
    )
    suppliers = suppliers.join(warmup, on="supplier_id")
    suppliers["supplier_reliability"] = suppliers.historical_on_time_percentage
    suppliers["history_available_at"] = LY_START
    tables["suppliers"] = suppliers

    dimensions = tables["distribution_centres"].dc_id, tables["categories"].category_id
    ly_days = pd.date_range(LY_START, HISTORY_END - DAY)
    history = pd.MultiIndex.from_product(
        (*dimensions, ly_days), names=["dc_id", "category_id", "prior_year_calendar_date"],
    ).to_frame(index=False)
    daily = receipts.groupby(["dc_id", "category_id", "receipt_date"]).grn_qty.sum().rename("received_cases")
    daily.index = daily.index.set_names("prior_year_calendar_date", level="receipt_date")
    history = history.join(daily, on=["dc_id", "category_id", "prior_year_calendar_date"])
    history["received_cases"] = history.received_cases.fillna(0).astype("int64")
    calendar = tables["fiscal_calendar"].set_index("calendar_date")
    history = history.join(calendar[["fiscal_year", "fiscal_week", "day_of_week"]], on="prior_year_calendar_date")
    history.insert(0, "ly_actual_id", range(1, len(history) + 1))
    tables["ly_actuals"] = history

    # This receipt-only stock view has no reservations, demand or outbound movements.
    stock_keys = receipts.groupby(["dc_id", "sku_id"]).size().rename("count").reset_index()
    stock_keys = stock_keys.sort_values(["dc_id", "count", "sku_id"], ascending=[True, False, True])
    stock_keys = stock_keys.groupby("dc_id").head(80)[["dc_id", "sku_id"]]
    stock_days = pd.DataFrame({"inventory_date": pd.date_range(STOCK_START, HISTORY_END - DAY)})
    stock = stock_keys.merge(stock_days, how="cross")
    stock_daily = receipts.groupby(["dc_id", "sku_id", "receipt_date"]).grn_qty.sum().rename("received_today")
    stock_daily.index = stock_daily.index.set_names("inventory_date", level="receipt_date")
    stock = stock.join(stock_daily, on=["dc_id", "sku_id", "inventory_date"])
    opening = receipts.loc[receipts.receipt_date.lt(STOCK_START)].groupby(["dc_id", "sku_id"]).grn_qty.sum()
    stock["on_hand_cases"] = (
        stock.join(opening, on=["dc_id", "sku_id"]).grn_qty.fillna(0)
        + stock.received_today.fillna(0).groupby([stock.dc_id, stock.sku_id]).cumsum()
    ).astype("int64")
    stock["available_cases"] = stock.on_hand_cases
    tables["inventory_availability"] = stock.drop(columns="received_today")


def generate_inbound_tables(seed=RANDOM_SEED, n_orders=N_PURCHASE_ORDERS):
    """Return source tables from one repeatable order-to-receipt simulation."""
    rng = np.random.default_rng(seed)
    tables = reference_tables()
    profiles = supplier_profiles()
    season = seasonal_profile()
    drift = year_variation(rng)
    build_plans(rng, tables, season, drift)
    generate_orders(rng, tables, profiles, n_orders, season, drift)
    build_capacity(rng, tables)
    build_receipt_history(tables, profiles)
    return tables


def main():
    tables = generate_inbound_tables()
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name, records in sorted(tables.items()):
        records.to_csv(RAW_DATA_DIR / f"{name}.csv", index=False)
        print(f"{name}.csv: {len(records):,} rows")
    print(f"Saved {len(tables)} linked source tables to {RAW_DATA_DIR}")


if __name__ == "__main__":
    main()
