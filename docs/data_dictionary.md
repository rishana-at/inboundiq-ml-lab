# Linked inbound data dictionary

This dictionary describes the 27 source CSVs in `data/raw/` and six derived forecast CSVs in `data/processed/`. A primary key (PK) identifies a row; a foreign key (FK) points to a row in a different table, or a different row in the same table. Blank fields are allowed only where noted.

Types: dates use YYYY-MM-DD; timestamps are local to the simulated US operations and may include HH:MM:SS (a date alone means midnight). Fractions range from 0 to 1 (for example, 0.9 means 90%). Dates describing plans, due dates, ETAs and slots may be in the future; actual receipt outcomes may not. Inventory is for reporting only.

## `appointment_asns.csv`

**Grain:** One link between a booking and a reported shipment portion.

**Primary key:** `appointment_id`, `asn_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `appointment_id` | integer | No | `dock_appointments.appointment_id` | Dock booking attached to this shipment. |
| `asn_id` | integer | No | `asns.asn_id` | Reported shipment portion booked into the slot. |

## `asns.csv`

**Grain:** One reported shipment portion for one PO line.

**Primary key:** `asn_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `asn_id` | integer | No | — | Identifier of the advance shipment notice (ASN). |
| `shipment_id` | text | No | — | Identifier of the physical shipment portion. |
| `po_line_id` | integer | No | `purchase_order_lines.po_line_id` | Line the shipment fulfils. |
| `carrier_id` | integer | No | `carriers.carrier_id` | Carrier selected by the supplier for this portion. |
| `shipped_cases` | integer | No | — | Cases dispatched in this portion. |
| `shipment_date` | date | No | `fiscal_calendar.calendar_date` | Day the shipment left the supplier. |
| `eta` | date | No | `fiscal_calendar.calendar_date` | Estimated arrival date, not an actual receipt. |
| `distance_km` | integer | No | — | Simulated route distance in kilometres. |
| `available_at` | timestamp | No | — | When the notice became visible. |

## `carriers.csv`

**Grain:** One carrier.

**Primary key:** `carrier_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `carrier_id` | integer | No | — | Carrier identifier. |
| `carrier_name` | text | No | — | Fictional carrier name. |
| `carrier_type` | text | No | — | Transport mode: Road, Air, or Ocean. |

## `categories.csv`

**Grain:** One product category.

**Primary key:** `category_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `category_id` | integer | No | — | Product category identifier. |
| `category_name` | text | No | — | Product group name. |

## `dc_capacity.csv`

**Grain:** One daily capacity record per DC.

**Primary key:** `capacity_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `capacity_id` | integer | No | — | Daily capacity record identifier. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility whose capacity is measured. |
| `capacity_date` | date | No | `fiscal_calendar.calendar_date` | Day the limit applies. |
| `cases_per_day` | integer | No | — | Facility-wide daily receiving limit, in cases. |
| `available_doors` | integer | No | — | Number of operating dock doors. |
| `available_at` | timestamp | No | — | When the limit became visible. |

## `dc_category_chambers.csv`

**Grain:** One chamber assignment for a DC and product category.

**Primary key:** `dc_id`, `category_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility receiving the product category. |
| `category_id` | integer | No | `categories.category_id` | Category routed to the chamber. |
| `chamber_id` | integer | No | `dc_chambers.chamber_id` | Chamber used by that category at this facility. |

## `dc_chamber_limits.csv`

**Grain:** One daily limit for a chamber within a DC capacity record.

**Primary key:** `capacity_id`, `chamber_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `capacity_id` | integer | No | `dc_capacity.capacity_id` | Daily facility capacity record. |
| `chamber_id` | integer | No | `dc_chambers.chamber_id` | Chamber governed by this limit. |
| `cases_per_day` | integer | No | — | Daily receiving limit for the chamber, in cases. |

## `dc_chambers.csv`

**Grain:** One chamber at one DC.

**Primary key:** `chamber_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `chamber_id` | integer | No | — | Chamber identifier. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility containing the chamber. |
| `chamber_name` | text | No | — | Storage environment: Ambient, Chilled, or Frozen. |
| `chamber_capacity` | integer | No | — | Nominal chamber limit in cases; daily receiving limits are separate. |

## `dc_doors.csv`

**Grain:** One dock door at one DC.

**Primary key:** `door_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `door_id` | integer | No | — | Dock door identifier. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility containing the door. |
| `door_type` | text | No | — | General or chilled receiving door. |

## `distribution_centres.csv`

**Grain:** One distribution centre (DC).

**Primary key:** `dc_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `dc_id` | integer | No | — | Facility identifier. |
| `dc_name` | text | No | — | Fictional distribution centre name. |
| `location` | text | No | — | US city and state where the DC is based. |
| `time_zone` | text | No | — | IANA time zone of the DC; business timestamps are local to it. |

## `dock_appointments.csv`

**Grain:** One dock appointment version, including each rebooking.

**Primary key:** `appointment_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `appointment_id` | integer | No | — | Booking version identifier. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility booked for receiving. |
| `carrier_id` | integer | No | `carriers.carrier_id` | Carrier bringing the shipment. |
| `door_id` | integer | No | `dc_doors.door_id` | Selected dock door at the facility. |
| `appointment_date` | date | No | `fiscal_calendar.calendar_date` | Day the door is booked. |
| `slot_time` | time | No | — | Local slot start in 24-hour HH:MM form. |
| `appointment_status` | text | No | — | Status at creation; use replacement links to determine supersession. |
| `replaces_appointment_id` | integer | Yes | `dock_appointments.appointment_id` | Previous booking if this is a rebooking. |
| `recommendation_id` | integer | Yes | `ai_recommendations.recommendation_id` | Originating accepted recommendation, if any. |
| `available_at` | timestamp | No | — | When the specific booking version became visible. |

## `fiscal_calendar.csv`

**Grain:** One local calendar date.

**Primary key:** `calendar_date`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `calendar_date` | date | No | — | Date covered by the synthetic fiscal calendar. |
| `fiscal_year` | integer | No | — | ISO week-year; can differ from the calendar year near New Year. |
| `fiscal_week` | integer | No | — | ISO week number, 1 to 53. |
| `fiscal_period` | integer | No | — | Synthetic 4-4-5 period (1 to 12); period 12 includes week 53. |
| `day_of_week` | integer | No | — | ISO weekday: Monday is 1 and Sunday is 7. |
| `holiday_name` | text | Yes | — | Holiday name where one is simulated. |
| `holiday_flag` | boolean | No | — | True on a simulated holiday, False otherwise. |

## `goods_receipts.csv`

**Grain:** One posted goods receipt (GRN), or partial receipt, for a PO line.

**Primary key:** `grn_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `grn_id` | integer | No | — | Goods receipt identifier. |
| `po_line_id` | integer | No | `purchase_order_lines.po_line_id` | PO line against which the receipt posted. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility posting the receipt. |
| `receipt_date` | date | No | `fiscal_calendar.calendar_date` | Business receipt date used for DC daily actuals. |
| `asn_id` | integer | Yes | `asns.asn_id` | Shipment notice when a matching one is available. |
| `shipment_id` | text | No | — | Physical shipment portion identifier, even if an ASN is missing. |
| `grn_qty` | integer | No | — | Cases posted by this receipt; multiple receipts can share a shipment. |
| `actual_arrival_at` | timestamp | No | — | Physical arrival at the DC before posting. |
| `posted_at` | timestamp | No | — | When the GRN became available; do not use it as input before this time. |

## `inbound_plans.csv`

**Grain:** One MABD baseline per DC, category and planned date with plan coverage.

**Primary key:** `mabd_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `mabd_id` | integer | No | — | Daily inbound plan identifier. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Destination facility. |
| `category_id` | integer | No | `categories.category_id` | Product category planned. |
| `mabd` | date | No | `fiscal_calendar.calendar_date` | Business date named MABD in the Meta Model. |
| `planned_cases` | integer | No | — | Sum of known planned lots in the date/category/DC group. |
| `available_at` | timestamp | No | — | When the plan became visible. |
| `fiscal_week` | integer | No | — | Fiscal week of MABD. |

## `inventory_availability.csv`

**Grain:** One reporting stock snapshot per selected DC, SKU and date.

**Primary key:** `dc_id`, `sku_id`, `inventory_date`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility holding the stock. |
| `sku_id` | integer | No | `skus.sku_id` | Product identifier for the stock. |
| `inventory_date` | date | No | `fiscal_calendar.calendar_date` | End-of-day stock date. |
| `on_hand_cases` | integer | No | — | Cumulative posted receipts for the selected DC and SKU. |
| `available_cases` | integer | No | — | Cases available; equals on-hand in this receipt-only simulation. |

## `ly_actuals.csv`

**Grain:** One historical DC, category and date with known receipt coverage.

**Primary key:** `ly_actual_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `ly_actual_id` | integer | No | — | Historical daily actual identifier. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility that received the cases. |
| `category_id` | integer | No | `categories.category_id` | Category received. |
| `prior_year_calendar_date` | date | No | `fiscal_calendar.calendar_date` | Recorded receipt day for prior-year alignment. |
| `received_cases` | integer | No | — | Total posted GRN cases for that day; zero when covered with no receipts. |
| `fiscal_year` | integer | No | — | Week-year of the receipt date. |
| `fiscal_week` | integer | No | — | Week of the receipt date. |
| `day_of_week` | integer | No | — | ISO weekday for alignment; no invented match for an absent week 53. |

## `planned_arrival_po_allocations.csv`

**Grain:** One allocation of cases from a planned lot to a PO line.

**Primary key:** `allocation_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `allocation_id` | integer | No | — | Allocation identifier. |
| `planned_arrival_id` | integer | No | `planned_arrivals.planned_arrival_id` | Planned lot from which the cases convert. |
| `po_line_id` | integer | No | `purchase_order_lines.po_line_id` | PO line covering the allocated cases. |
| `allocated_cases` | integer | No | — | Cases that moved from the plan into the PO line. |
| `available_at` | timestamp | No | — | When the conversion became visible. |

## `planned_arrivals.csv`

**Grain:** One planned lot, including lots subsequently converted to a PO.

**Primary key:** `planned_arrival_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `planned_arrival_id` | integer | No | — | Planned lot identifier. |
| `plan_id` | integer | No | `replenishment_plans.plan_id` | Replenishment plan that produced the lot. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Expected receiving facility. |
| `category_id` | integer | No | `categories.category_id` | Product category of the lot. |
| `planned_arrival_date` | date | No | `fiscal_calendar.calendar_date` | Expected receiving day without using shipment information. |
| `planned_cases` | integer | No | — | Original lot size before allocations. |
| `available_at` | timestamp | No | — | When the lot became visible. |

## `planner_categories.csv`

**Grain:** One category owned by one planner.

**Primary key:** `planner_id`, `category_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `planner_id` | integer | No | `planners.planner_id` | Planner responsible for the category. |
| `category_id` | integer | No | `categories.category_id` | Category assigned to the planner. |

## `planners.csv`

**Grain:** One planner or buyer.

**Primary key:** `planner_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `planner_id` | integer | No | — | Planner identifier. |
| `planner_name` | text | No | — | Fictional planner name. |

## `purchase_order_lines.csv`

**Grain:** One SKU line of a purchase order.

**Primary key:** `po_line_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `po_line_id` | integer | No | — | Purchase order line identifier. |
| `po_id` | integer | No | `purchase_orders.po_id` | PO header containing the line. |
| `sku_id` | integer | No | `skus.sku_id` | Item ordered. |
| `category_id` | integer | No | `categories.category_id` | Item's product category. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Expected receiving facility. |
| `ordered_cases` | integer | No | — | Cases requested on the line. |
| `due_date` | date | No | `fiscal_calendar.calendar_date` | Original promised arrival date; used to label lateness. |
| `mabd_id` | integer | Yes | `inbound_plans.mabd_id` | Matching daily MABD plan when present. |
| `closed_at` | timestamp | Yes | — | Last posting time after all simulated portions were received; blank if still open. |

## `purchase_orders.csv`

**Grain:** One PO header, potentially containing several lines.

**Primary key:** `po_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `po_id` | integer | No | — | Purchase order identifier. |
| `supplier_id` | integer | No | `suppliers.supplier_id` | Supplier that received the PO. |
| `planner_id` | integer | No | `planners.planner_id` | Buyer responsible for the PO. |
| `po_creation_date` | date | No | `fiscal_calendar.calendar_date` | Day the PO was recorded. |

## `replenishment_plans.csv`

**Grain:** One replenishment plan from one planner for a DC and category.

**Primary key:** `plan_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `plan_id` | integer | No | — | Replenishment plan identifier. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Facility expected to receive the cases. |
| `category_id` | integer | No | `categories.category_id` | Product category planned. |
| `planning_date` | date | No | `fiscal_calendar.calendar_date` | Date the plan was created. |
| `planned_cases` | integer | No | — | Total planned quantity before lots are split. |
| `planner_id` | integer | No | `planners.planner_id` | Planner who owns the plan. |

## `skus.csv`

**Grain:** One stock keeping unit (SKU).

**Primary key:** `sku_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `sku_id` | integer | No | — | Identifier of a distinct product item. |
| `category_id` | integer | No | `categories.category_id` | Product category of the item. |
| `sku_name` | text | No | — | Fictional product name. |

## `supplier_acknowledgements.csv`

**Grain:** One recorded supplier acknowledgement for a PO line.

**Primary key:** `acknowledgement_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `acknowledgement_id` | integer | No | — | Acknowledgement event identifier. |
| `po_line_id` | integer | No | `purchase_order_lines.po_line_id` | Line acknowledged by the supplier. |
| `acknowledged_quantity` | integer | No | — | Cases confirmed by the supplier. |
| `acknowledgement_date` | date | No | `fiscal_calendar.calendar_date` | Day the supplier acknowledged the line. |
| `revised_sta` | date | No | `fiscal_calendar.calendar_date` | Supplier-confirmed ship date, not an arrival date. |
| `available_at` | timestamp | No | — | When the acknowledgement became visible. |

## `supplier_performance.csv`

**Grain:** One supplier's observed performance in one completed month.

**Primary key:** `supplier_performance_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `supplier_performance_id` | integer | No | — | Monthly scorecard row identifier. |
| `supplier_id` | integer | No | `suppliers.supplier_id` | Supplier measured. |
| `performance_period` | date | No | `fiscal_calendar.calendar_date` | First calendar day of the month in which the eligible PO lines closed. |
| `on_time_percentage` | fraction | No | — | Share of closed lines first received by the original due date. |
| `asn_percentage` | fraction | No | — | Share of distinct received shipment portions on those lines with an ASN. |
| `fill_rate` | fraction | No | — | Cases received divided by cases ordered across those closed lines. |
| `available_at` | timestamp | No | — | First day after the month closes; earlier cutoffs cannot use the row. |

## `suppliers.csv`

**Grain:** One fictional supplier and its dated warm-up scorecard.

**Primary key:** `supplier_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `supplier_id` | integer | No | — | Supplier identifier. |
| `supplier_name` | text | No | — | Fictional supplier name. |
| `supplier_country` | text | No | — | Country driving the simulated shipping route. |
| `historical_on_time_percentage` | fraction | Yes | — | Mean on-time score in eligible warm-up months. |
| `historical_fill_rate` | fraction | Yes | — | Mean of the eligible warm-up monthly fill rates. |
| `historical_asn_percentage` | fraction | Yes | — | Mean ASN coverage across eligible warm-up months. |
| `supplier_reliability` | fraction | Yes | — | Warm-up on-time score used as the reliability indicator. |
| `history_available_at` | timestamp | No | — | Earliest cutoff at which the master scores are available. |

## `forecast_snapshots.csv`

**Grain:** One stage-specific view of a target date and horizon at a cutoff.

**Primary key:** `snapshot_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `snapshot_id` | integer | No | — | Snapshot identifier. |
| `forecast_created_at` | timestamp | No | — | Exclusive cutoff in local time. |
| `forecast_horizon` | integer | No | — | Calendar days from cutoff to target. |
| `forecast_date` | date | No | `fiscal_calendar.calendar_date` | Target receiving day. |
| `stage` | text | No | — | Planning, confirmation, shipment, or dock; each adds eligible inputs. |

## `inbound_forecasts.csv`

**Grain:** One DC × forecast date × category × snapshot, including zero estimates.

**Primary key:** `forecast_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `forecast_id` | integer | No | — | Forecast identifier. |
| `snapshot_id` | integer | No | `forecast_snapshots.snapshot_id` | Information cutoff and stage. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Forecast DC. |
| `category_id` | integer | No | `categories.category_id` | Product category. |
| `forecast_date` | date | No | `fiscal_calendar.calendar_date` | Target receiving day. |
| `forecast_created_at` | timestamp | No | — | Exclusive information cutoff. |
| `forecast_horizon` | integer | No | — | Calendar days from cutoff to target. |
| `planned_cases` | integer | No | — | Visible unconverted planned cases assigned to target. |
| `ordered_cases` | integer | No | — | Remaining open, unconfirmed cases assigned to target. |
| `acknowledged_cases` | integer | No | — | Confirmed cases not already received or reserved in a visible shipment. |
| `shipped_cases` | integer | No | — | Visible shipped cases not yet received. |
| `planned_estimate_cases` | number | No | — | Planned portion after applying arrival confidence. |
| `ordered_estimate_cases` | number | No | — | Order portion after applying supplier confidence. |
| `acknowledged_estimate_cases` | number | No | — | Confirmed portion after applying supplier confidence. |
| `shipped_estimate_cases` | number | No | — | Shipment portion; counted at full weight. |
| `raw_forecast_cases` | number | No | — | Sum of expected cases across the four non-overlapping portions. |
| `bias_adjustment_cases` | number | No | — | Signed change from past raw forecast bias; zero without sufficient feedback. |
| `forecast_cases` | number | No | — | Raw expected cases plus bias adjustment. |
| `confirmed_percentage` | fraction | No | — | Acknowledged and shipped share of unadjusted expected cases. |
| `run_rate` | number | No | — | Posted cases per day over the trailing 28 calendar days known at cutoff. |
| `latest_source_at` | timestamp | Yes | — | Latest contributing source timestamp including receipt run rate. |
| `feedback_available_at` | timestamp | Yes | — | Latest accuracy timestamp used for recalibration. |

## `capacity_breaches.csv`

**Grain:** One overloaded facility or chamber for a dock snapshot and target date.

**Primary key:** `exception_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `exception_id` | integer | No | — | Breach identifier. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Overloaded facility. |
| `exception_date` | date | No | `fiscal_calendar.calendar_date` | Affected receiving day. |
| `snapshot_id` | integer | No | `forecast_snapshots.snapshot_id` | Dock snapshot that detects the overload. |
| `capacity_id` | integer | No | `dc_capacity.capacity_id` | Capacity version visible at the cutoff. |
| `chamber_id` | integer | Yes | `dc_chambers.chamber_id` | Affected chamber, or blank for facility-wide breach. |
| `forecast_cases` | number | No | — | Sum of category forecasts in the affected scope. |
| `available_capacity` | integer | No | — | Visible facility or chamber limit in cases. |
| `excess_cases` | number | No | — | Forecast cases minus the visible limit, only when positive. |
| `capacity_available_at` | timestamp | No | — | When the capacity version became visible. |

## `breach_categories.csv`

**Grain:** One positive category contribution to a facility or chamber breach.

**Primary key:** `exception_id`, `category_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `exception_id` | integer | No | `capacity_breaches.exception_id` | Breach this category contributes to. |
| `category_id` | integer | No | `categories.category_id` | Contributing product category. |
| `forecast_cases` | number | No | — | Forecast cases from this category in the affected scope. |

## `ai_recommendations.csv`

**Grain:** One rule-based suggestion for the largest contributing category of a breach.

**Primary key:** `recommendation_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `recommendation_id` | integer | No | — | Suggestion identifier. |
| `exception_id` | integer | No | `capacity_breaches.exception_id` | Breach prompting the suggestion. |
| `owner_planner_id` | integer | Yes | `planners.planner_id` | Planner for the largest contributing category, when assigned. |
| `action` | text | No | — | Proposed action for human review. |
| `owner` | text | No | — | Responsible role. |
| `impact` | text | No | — | Cases to review; not a guaranteed reduction. |
| `status` | text | No | — | Suggestion status; no booking is changed by generating a suggestion. |

## `forecast_accuracy.csv`

**Grain:** One scored forecast for a covered, closed target day.

**Primary key:** `accuracy_id`

| Column | Type | May be blank? | Foreign key | Meaning |
| --- | --- | --- | --- | --- |
| `accuracy_id` | integer | No | — | Score identifier. |
| `forecast_id` | integer | No | `inbound_forecasts.forecast_id` | Forecast being scored. |
| `dc_id` | integer | No | `distribution_centres.dc_id` | Matched receipt DC. |
| `category_id` | integer | No | `categories.category_id` | Matched receipt category. |
| `forecast_date` | date | No | `fiscal_calendar.calendar_date` | Matched receipt business day. |
| `forecast_cases` | number | No | — | Adjusted forecast cases. |
| `actual_cases` | integer | No | — | Total GRN cases on the matched covered day, zero if none posted. |
| `lag_days` | integer | No | — | Calendar days from cutoff to target, either 1 or 7. |
| `mape` | number | Yes | — | Absolute percentage error as a ratio; undefined for zero actuals. |
| `wmape` | number | Yes | — | Single-row absolute error over actual; aggregate using the ratio of sums. |
| `mad` | number | No | — | Single-row absolute deviation in cases. |
| `bias` | number | No | — | Signed error in cases, forecast minus actual. |
| `evaluated_at` | timestamp | No | — | Time both the target day and its posted GRN totals were available. |
