"""One schema for both the CSV validator and the published dictionary."""

from dataclasses import dataclass

from src.utils.config import PROJECT_ROOT

DICTIONARY_PATH = PROJECT_ROOT / "docs" / "data_dictionary.md"


@dataclass(frozen=True)
class Field:
    name: str
    kind: str
    description: str
    nullable: bool
    reference: str


@dataclass(frozen=True)
class Table:
    grain: str
    primary_key: tuple[str, ...]
    fields: tuple[Field, ...]


def schema(grain, primary_key, columns):
    fields = []
    for line in columns.strip().splitlines():
        name, kind, description, *reference = line.strip().split("|")
        fields.append(Field(name, kind.rstrip("?"), description, kind.endswith("?"), reference[0] if reference else ""))
    return Table(grain, tuple(primary_key.split()), tuple(fields))


SOURCE_SCHEMAS = {
    "appointment_asns": schema("One link between a booking and a reported shipment portion.", "appointment_id asn_id", """
appointment_id|integer|Dock booking attached to this shipment.|dock_appointments.appointment_id
asn_id|integer|Reported shipment portion booked into the slot.|asns.asn_id
"""),
    "asns": schema("One reported shipment portion for one PO line.", "asn_id", """
asn_id|integer|Identifier of the advance shipment notice (ASN).
shipment_id|text|Identifier of the physical shipment portion.
po_line_id|integer|Line the shipment fulfils.|purchase_order_lines.po_line_id
carrier_id|integer|Carrier selected by the supplier for this portion.|carriers.carrier_id
shipped_cases|integer|Cases dispatched in this portion.
shipment_date|date|Day the shipment left the supplier.|fiscal_calendar.calendar_date
eta|date|Estimated arrival date, not an actual receipt.|fiscal_calendar.calendar_date
distance_km|integer|Simulated route distance in kilometres.
available_at|timestamp|When the notice became visible.
"""),
    "carriers": schema("One carrier.", "carrier_id", """
carrier_id|integer|Carrier identifier.
carrier_name|text|Fictional carrier name.
carrier_type|text|Transport mode: Road, Air, or Ocean.
"""),
    "categories": schema("One product category.", "category_id", """
category_id|integer|Product category identifier.
category_name|text|Product group name.
"""),
    "dc_capacity": schema("One daily capacity record per DC.", "capacity_id", """
capacity_id|integer|Daily capacity record identifier.
dc_id|integer|Facility whose capacity is measured.|distribution_centres.dc_id
capacity_date|date|Day the limit applies.|fiscal_calendar.calendar_date
cases_per_day|integer|Facility-wide daily receiving limit, in cases.
available_doors|integer|Number of operating dock doors.
available_at|timestamp|When the limit became visible.
"""),
    "dc_category_chambers": schema("One chamber assignment for a DC and product category.", "dc_id category_id", """
dc_id|integer|Facility receiving the product category.|distribution_centres.dc_id
category_id|integer|Category routed to the chamber.|categories.category_id
chamber_id|integer|Chamber used by that category at this facility.|dc_chambers.chamber_id
"""),
    "dc_chamber_limits": schema("One daily limit for a chamber within a DC capacity record.", "capacity_id chamber_id", """
capacity_id|integer|Daily facility capacity record.|dc_capacity.capacity_id
chamber_id|integer|Chamber governed by this limit.|dc_chambers.chamber_id
cases_per_day|integer|Daily receiving limit for the chamber, in cases.
"""),
    "dc_chambers": schema("One chamber at one DC.", "chamber_id", """
chamber_id|integer|Chamber identifier.
dc_id|integer|Facility containing the chamber.|distribution_centres.dc_id
chamber_name|text|Storage environment: Ambient, Chilled, or Frozen.
chamber_capacity|integer|Nominal chamber limit in cases; daily receiving limits are separate.
"""),
    "dc_doors": schema("One dock door at one DC.", "door_id", """
door_id|integer|Dock door identifier.
dc_id|integer|Facility containing the door.|distribution_centres.dc_id
door_type|text|General or chilled receiving door.
"""),
    "distribution_centres": schema("One distribution centre (DC).", "dc_id", """
dc_id|integer|Facility identifier.
dc_name|text|Fictional distribution centre name.
location|text|US city and state where the DC is based.
time_zone|text|IANA time zone of the DC; business timestamps are local to it.
"""),
    "dock_appointments": schema("One dock appointment version, including each rebooking.", "appointment_id", """
appointment_id|integer|Booking version identifier.
dc_id|integer|Facility booked for receiving.|distribution_centres.dc_id
carrier_id|integer|Carrier bringing the shipment.|carriers.carrier_id
door_id|integer|Selected dock door at the facility.|dc_doors.door_id
appointment_date|date|Day the door is booked.|fiscal_calendar.calendar_date
slot_time|time|Local slot start in 24-hour HH:MM form.
appointment_status|text|Status at creation; use replacement links to determine supersession.
replaces_appointment_id|integer?|Previous booking if this is a rebooking.|dock_appointments.appointment_id
recommendation_id|integer?|Originating accepted recommendation, if any.|ai_recommendations.recommendation_id
available_at|timestamp|When the specific booking version became visible.
"""),
    "fiscal_calendar": schema("One local calendar date.", "calendar_date", """
calendar_date|date|Date covered by the synthetic fiscal calendar.
fiscal_year|integer|ISO week-year; can differ from the calendar year near New Year.
fiscal_week|integer|ISO week number, 1 to 53.
fiscal_period|integer|Synthetic 4-4-5 period (1 to 12); period 12 includes week 53.
day_of_week|integer|ISO weekday: Monday is 1 and Sunday is 7.
holiday_name|text?|Holiday name where one is simulated.
holiday_flag|boolean|True on a simulated holiday, False otherwise.
"""),
    "goods_receipts": schema("One posted goods receipt (GRN), or partial receipt, for a PO line.", "grn_id", """
grn_id|integer|Goods receipt identifier.
po_line_id|integer|PO line against which the receipt posted.|purchase_order_lines.po_line_id
dc_id|integer|Facility posting the receipt.|distribution_centres.dc_id
receipt_date|date|Business receipt date used for DC daily actuals.|fiscal_calendar.calendar_date
asn_id|integer?|Shipment notice when a matching one is available.|asns.asn_id
shipment_id|text|Physical shipment portion identifier, even if an ASN is missing.
grn_qty|integer|Cases posted by this receipt; multiple receipts can share a shipment.
actual_arrival_at|timestamp|Physical arrival at the DC before posting.
posted_at|timestamp|When the GRN became available; do not use it as input before this time.
"""),
    "inbound_plans": schema("One MABD baseline per DC, category and planned date with plan coverage.", "mabd_id", """
mabd_id|integer|Daily inbound plan identifier.
dc_id|integer|Destination facility.|distribution_centres.dc_id
category_id|integer|Product category planned.|categories.category_id
mabd|date|Business date named MABD in the Meta Model.|fiscal_calendar.calendar_date
planned_cases|integer|Sum of known planned lots in the date/category/DC group.
available_at|timestamp|When the plan became visible.
fiscal_week|integer|Fiscal week of MABD.
"""),
    "inventory_availability": schema("One reporting stock snapshot per selected DC, SKU and date.", "dc_id sku_id inventory_date", """
dc_id|integer|Facility holding the stock.|distribution_centres.dc_id
sku_id|integer|Product identifier for the stock.|skus.sku_id
inventory_date|date|End-of-day stock date.|fiscal_calendar.calendar_date
on_hand_cases|integer|Cumulative posted receipts for the selected DC and SKU.
available_cases|integer|Cases available; equals on-hand in this receipt-only simulation.
"""),
    "ly_actuals": schema("One historical DC, category and date with known receipt coverage.", "ly_actual_id", """
ly_actual_id|integer|Historical daily actual identifier.
dc_id|integer|Facility that received the cases.|distribution_centres.dc_id
category_id|integer|Category received.|categories.category_id
prior_year_calendar_date|date|Recorded receipt day for prior-year alignment.|fiscal_calendar.calendar_date
received_cases|integer|Total posted GRN cases for that day; zero when covered with no receipts.
fiscal_year|integer|Week-year of the receipt date.
fiscal_week|integer|Week of the receipt date.
day_of_week|integer|ISO weekday for alignment; no invented match for an absent week 53.
"""),
    "planned_arrival_po_allocations": schema("One allocation of cases from a planned lot to a PO line.", "allocation_id", """
allocation_id|integer|Allocation identifier.
planned_arrival_id|integer|Planned lot from which the cases convert.|planned_arrivals.planned_arrival_id
po_line_id|integer|PO line covering the allocated cases.|purchase_order_lines.po_line_id
allocated_cases|integer|Cases that moved from the plan into the PO line.
available_at|timestamp|When the conversion became visible.
"""),
    "planned_arrivals": schema("One planned lot, including lots subsequently converted to a PO.", "planned_arrival_id", """
planned_arrival_id|integer|Planned lot identifier.
plan_id|integer|Replenishment plan that produced the lot.|replenishment_plans.plan_id
dc_id|integer|Expected receiving facility.|distribution_centres.dc_id
category_id|integer|Product category of the lot.|categories.category_id
planned_arrival_date|date|Expected receiving day without using shipment information.|fiscal_calendar.calendar_date
planned_cases|integer|Original lot size before allocations.
available_at|timestamp|When the lot became visible.
"""),
    "planner_categories": schema("One category owned by one planner.", "planner_id category_id", """
planner_id|integer|Planner responsible for the category.|planners.planner_id
category_id|integer|Category assigned to the planner.|categories.category_id
"""),
    "planners": schema("One planner or buyer.", "planner_id", """
planner_id|integer|Planner identifier.
planner_name|text|Fictional planner name.
"""),
    "purchase_order_lines": schema("One SKU line of a purchase order.", "po_line_id", """
po_line_id|integer|Purchase order line identifier.
po_id|integer|PO header containing the line.|purchase_orders.po_id
sku_id|integer|Item ordered.|skus.sku_id
category_id|integer|Item's product category.|categories.category_id
dc_id|integer|Expected receiving facility.|distribution_centres.dc_id
ordered_cases|integer|Cases requested on the line.
due_date|date|Original promised arrival date; used to label lateness.|fiscal_calendar.calendar_date
mabd_id|integer?|Matching daily MABD plan when present.|inbound_plans.mabd_id
closed_at|timestamp?|Last posting time after all simulated portions were received; blank if still open.
"""),
    "purchase_orders": schema("One PO header, potentially containing several lines.", "po_id", """
po_id|integer|Purchase order identifier.
supplier_id|integer|Supplier that received the PO.|suppliers.supplier_id
planner_id|integer|Buyer responsible for the PO.|planners.planner_id
po_creation_date|date|Day the PO was recorded.|fiscal_calendar.calendar_date
"""),
    "replenishment_plans": schema("One replenishment plan from one planner for a DC and category.", "plan_id", """
plan_id|integer|Replenishment plan identifier.
dc_id|integer|Facility expected to receive the cases.|distribution_centres.dc_id
category_id|integer|Product category planned.|categories.category_id
planning_date|date|Date the plan was created.|fiscal_calendar.calendar_date
planned_cases|integer|Total planned quantity before lots are split.
planner_id|integer|Planner who owns the plan.|planners.planner_id
"""),
    "skus": schema("One stock keeping unit (SKU).", "sku_id", """
sku_id|integer|Identifier of a distinct product item.
category_id|integer|Product category of the item.|categories.category_id
sku_name|text|Fictional product name.
"""),
    "supplier_acknowledgements": schema("One recorded supplier acknowledgement for a PO line.", "acknowledgement_id", """
acknowledgement_id|integer|Acknowledgement event identifier.
po_line_id|integer|Line acknowledged by the supplier.|purchase_order_lines.po_line_id
acknowledged_quantity|integer|Cases confirmed by the supplier.
acknowledgement_date|date|Day the supplier acknowledged the line.|fiscal_calendar.calendar_date
revised_sta|date|Supplier-confirmed ship date, not an arrival date.|fiscal_calendar.calendar_date
available_at|timestamp|When the acknowledgement became visible.
"""),
    "supplier_performance": schema("One supplier's observed performance in one completed month.", "supplier_performance_id", """
supplier_performance_id|integer|Monthly scorecard row identifier.
supplier_id|integer|Supplier measured.|suppliers.supplier_id
performance_period|date|First calendar day of the month in which the eligible PO lines closed.|fiscal_calendar.calendar_date
on_time_percentage|fraction|Share of closed lines first received by the original due date.
asn_percentage|fraction|Share of distinct received shipment portions on those lines with an ASN.
fill_rate|fraction|Cases received divided by cases ordered across those closed lines.
available_at|timestamp|First day after the month closes; earlier cutoffs cannot use the row.
"""),
    "suppliers": schema("One fictional supplier and its dated warm-up scorecard.", "supplier_id", """
supplier_id|integer|Supplier identifier.
supplier_name|text|Fictional supplier name.
supplier_country|text|Country driving the simulated shipping route.
historical_on_time_percentage|fraction?|Mean on-time score in eligible warm-up months.
historical_fill_rate|fraction?|Mean of the eligible warm-up monthly fill rates.
historical_asn_percentage|fraction?|Mean ASN coverage across eligible warm-up months.
supplier_reliability|fraction?|Warm-up on-time score used as the reliability indicator.
history_available_at|timestamp|Earliest cutoff at which the master scores are available.
"""),
}


FORECAST_SCHEMAS = {
    "forecast_snapshots": schema("One stage-specific view of a target date and horizon at a cutoff.", "snapshot_id", """
snapshot_id|integer|Snapshot identifier.
forecast_created_at|timestamp|Exclusive cutoff in local time.
forecast_horizon|integer|Calendar days from cutoff to target.
forecast_date|date|Target receiving day.|fiscal_calendar.calendar_date
stage|text|Planning, confirmation, shipment, or dock; each adds eligible inputs.
"""),
    "inbound_forecasts": schema("One DC × forecast date × category × snapshot, including zero estimates.", "forecast_id", """
forecast_id|integer|Forecast identifier.
snapshot_id|integer|Information cutoff and stage.|forecast_snapshots.snapshot_id
dc_id|integer|Forecast DC.|distribution_centres.dc_id
category_id|integer|Product category.|categories.category_id
forecast_date|date|Target receiving day.|fiscal_calendar.calendar_date
forecast_created_at|timestamp|Exclusive information cutoff.
forecast_horizon|integer|Calendar days from cutoff to target.
planned_cases|integer|Visible unconverted planned cases assigned to target.
ordered_cases|integer|Remaining open, unconfirmed cases assigned to target.
acknowledged_cases|integer|Confirmed cases not already received or reserved in a visible shipment.
shipped_cases|integer|Visible shipped cases not yet received.
planned_estimate_cases|number|Planned portion after applying arrival confidence.
ordered_estimate_cases|number|Order portion after applying supplier confidence.
acknowledged_estimate_cases|number|Confirmed portion after applying supplier confidence.
shipped_estimate_cases|number|Shipment portion; counted at full weight.
raw_forecast_cases|number|Sum of expected cases across the four non-overlapping portions.
bias_adjustment_cases|number|Signed change from past raw forecast bias; zero without sufficient feedback.
forecast_cases|number|Raw expected cases plus bias adjustment.
confirmed_percentage|fraction|Acknowledged and shipped share of unadjusted expected cases.
run_rate|number|Posted cases per day over the trailing 28 calendar days known at cutoff.
latest_source_at|timestamp?|Latest contributing source timestamp including receipt run rate.
feedback_available_at|timestamp?|Latest accuracy timestamp used for recalibration.
"""),
    "capacity_breaches": schema("One overloaded facility or chamber for a dock snapshot and target date.", "exception_id", """
exception_id|integer|Breach identifier.
dc_id|integer|Overloaded facility.|distribution_centres.dc_id
exception_date|date|Affected receiving day.|fiscal_calendar.calendar_date
snapshot_id|integer|Dock snapshot that detects the overload.|forecast_snapshots.snapshot_id
capacity_id|integer|Capacity version visible at the cutoff.|dc_capacity.capacity_id
chamber_id|integer?|Affected chamber, or blank for facility-wide breach.|dc_chambers.chamber_id
forecast_cases|number|Sum of category forecasts in the affected scope.
available_capacity|integer|Visible facility or chamber limit in cases.
excess_cases|number|Forecast cases minus the visible limit, only when positive.
capacity_available_at|timestamp|When the capacity version became visible.
"""),
    "breach_categories": schema("One positive category contribution to a facility or chamber breach.", "exception_id category_id", """
exception_id|integer|Breach this category contributes to.|capacity_breaches.exception_id
category_id|integer|Contributing product category.|categories.category_id
forecast_cases|number|Forecast cases from this category in the affected scope.
"""),
    "ai_recommendations": schema("One rule-based suggestion for the largest contributing category of a breach.", "recommendation_id", """
recommendation_id|integer|Suggestion identifier.
exception_id|integer|Breach prompting the suggestion.|capacity_breaches.exception_id
owner_planner_id|integer?|Planner for the largest contributing category, when assigned.|planners.planner_id
action|text|Proposed action for human review.
owner|text|Responsible role.
impact|text|Cases to review; not a guaranteed reduction.
status|text|Suggestion status; no booking is changed by generating a suggestion.
"""),
    "forecast_accuracy": schema("One scored forecast for a covered, closed target day.", "accuracy_id", """
accuracy_id|integer|Score identifier.
forecast_id|integer|Forecast being scored.|inbound_forecasts.forecast_id
dc_id|integer|Matched receipt DC.|distribution_centres.dc_id
category_id|integer|Matched receipt category.|categories.category_id
forecast_date|date|Matched receipt business day.|fiscal_calendar.calendar_date
forecast_cases|number|Adjusted forecast cases.
actual_cases|integer|Total GRN cases on the matched covered day, zero if none posted.
lag_days|integer|Calendar days from cutoff to target, either 1 or 7.
mape|number?|Absolute percentage error as a ratio; undefined for zero actuals.
wmape|number?|Single-row absolute error over actual; aggregate using the ratio of sums.
mad|number|Single-row absolute deviation in cases.
bias|number|Signed error in cases, forecast minus actual.
evaluated_at|timestamp|Time both the target day and its posted GRN totals were available.
"""),
}
SCHEMAS = SOURCE_SCHEMAS | FORECAST_SCHEMAS


def render_dictionary():
    lines = [
        "# Linked inbound data dictionary",
        "",
        "This dictionary describes the 27 source CSVs in `data/raw/` and six derived "
        "forecast CSVs in `data/processed/`. "
        "A primary key (PK) identifies a row; a foreign key (FK) points to a row in a different table, "
        "or a different row in the same table. Blank fields are allowed only where noted.",
        "",
        "Types: dates use YYYY-MM-DD; timestamps are local to the simulated US operations "
        "and may include HH:MM:SS (a date alone means midnight). Fractions range from 0 to 1 "
        "(for example, 0.9 means 90%). Dates describing plans, due dates, ETAs and slots may be "
        "in the future; actual receipt outcomes may not. Inventory is for reporting only.",
    ]
    for name, definition in SCHEMAS.items():
        key = ", ".join(f"`{column}`" for column in definition.primary_key)
        lines.extend([
            "", f"## `{name}.csv`", "", f"**Grain:** {definition.grain}",
            "", f"**Primary key:** {key}", "",
            "| Column | Type | May be blank? | Foreign key | Meaning |",
            "| --- | --- | --- | --- | --- |",
        ])
        for field in definition.fields:
            ref = f"`{field.reference}`" if field.reference else "—"
            blank = "Yes" if field.nullable else "No"
            lines.append(f"| `{field.name}` | {field.kind} | {blank} | {ref} | {field.description} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    DICTIONARY_PATH.write_text(render_dictionary(), encoding="utf-8")
    print(f"Wrote {DICTIONARY_PATH}")
