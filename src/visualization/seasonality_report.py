"""Validate that configured category seasonality shows up in the generated data.

Writes reports/seasonality_report.md and seasonality PNGs. The seasonal
multipliers in config/seasonality.json are a synthetic generation driver, not
Meta Model data; this report proves they propagated into replenishment plans,
purchase orders and goods receipts — with realistic year-to-year variation.
"""

import json

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.utils.config import RAW_DATA_DIR, REPORTS_DIR, SEASONALITY_CONFIG
from src.visualization.charts import save

FIG_DIR = REPORTS_DIR / "figures"
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def load(name):
    frame = pd.read_csv(RAW_DATA_DIR / f"{name}.csv")
    for column in frame.columns:
        if "date" in column or column.endswith("_at"):
            frame[column] = pd.to_datetime(frame[column])
    return frame


def monthly(frame, date_col, qty_col):
    return frame.groupby([frame[date_col].dt.year.rename("year"),
                          frame[date_col].dt.month.rename("month")])[qty_col].sum()


def received_by_category_month(receipts, lines):
    received = receipts.merge(lines[["po_line_id", "category_id"]], on="po_line_id")
    return received.groupby(["category_id",
                             received.receipt_date.dt.year.rename("year"),
                             received.receipt_date.dt.month.rename("month")]).grn_qty.sum()


def format_cell(value):
    if isinstance(value, float):
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    return f"{value:,}" if isinstance(value, (int, np.integer)) else str(value)


def md_table(frame, index_name=None):
    """Render a DataFrame as a GitHub-flavoured markdown table (no tabulate dependency)."""
    if index_name is not None:
        frame = frame.reset_index().rename(columns={frame.index.name or "index": index_name})
    header = "| " + " | ".join(str(c) for c in frame.columns) + " |"
    divider = "|" + "|".join("---" for _ in frame.columns) + "|"
    rows = ["| " + " | ".join(format_cell(v) for v in row) + " |"
            for row in frame.itertuples(index=False)]
    return "\n".join([header, divider, *rows])


def profile_chart(config, observed, categories):
    names = categories.set_index("category_id").category_name
    fig, axes = plt.subplots(3, 4, figsize=(13, 8), sharex=True, layout="constrained")
    for ax, (cat_id, cat_name) in zip(axes.flat, names.items()):
        configured = config["categories"][cat_name]["monthly_multiplier"]
        actual = observed.loc[cat_id].groupby("month").sum()
        actual = actual / actual.mean()
        ax.plot(range(1, 13), configured, "o-", color="#126c91", label="Configured")
        ax.plot(actual.index, actual.values, "s--", color="#263525", label="Observed")
        ax.set_title(f"{cat_id} {cat_name}", fontsize=9)
        ax.set(xticks=range(1, 13), xticklabels=MONTHS, ylim=(0, None))
        ax.tick_params(labelsize=7)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Configured seasonal multiplier vs normalized received cases, all years pooled")
    save(fig, FIG_DIR / "seasonality_profile_vs_received.png")


def years_chart(observed, categories):
    names = categories.set_index("category_id").category_name
    fig, axes = plt.subplots(3, 4, figsize=(13, 8), sharex=True, layout="constrained")
    palette = ("#a9b8c6", "#5c6874", "#126c91", "#263525")
    for ax, (cat_id, cat_name) in zip(axes.flat, names.items()):
        monthly_cat = observed.loc[cat_id].unstack("year")
        monthly_cat = monthly_cat / monthly_cat.mean()
        for (year, series), color in zip(monthly_cat.items(), palette):
            ax.plot(series.index, series.values, "o-", ms=3, lw=1.4, color=color, label=year)
        ax.set_title(f"{cat_id} {cat_name}", fontsize=9)
        ax.set(xticks=range(1, 13), xticklabels=MONTHS)
        ax.tick_params(labelsize=7)
    axes[0, 0].legend(fontsize=8, title="Year")
    fig.suptitle("Normalized received cases by month, one line per year — same shape, not identical")
    save(fig, FIG_DIR / "seasonality_by_year.png")


def plan_vs_received_chart(plans, received, categories):
    names = categories.set_index("category_id").category_name
    pick = (1, 6, 3, 5)
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.5), layout="constrained")
    for ax, cat_id in zip(axes.flat, pick):
        plan_series = plans.loc[cat_id].groupby(level="month").sum()
        got_series = received.loc[cat_id].groupby("month").sum()
        ax.plot(plan_series.index, plan_series / plan_series.mean(), "o-", color="#a9b8c6",
                label="Replenishment planned")
        ax.plot(got_series.index, got_series / got_series.mean(), "s-", color="#126c91",
                label="Received (GRN)")
        ax.set_title(names[cat_id], fontsize=10)
        ax.set(xticks=range(1, 13), xticklabels=MONTHS)
        ax.tick_params(labelsize=7)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Seasonal signal carried through: normalized planned cases vs received cases (all years pooled)")
    save(fig, FIG_DIR / "seasonality_plan_vs_received.png")


def build_report(tables, config):
    receipts, lines = tables["goods_receipts"], tables["purchase_order_lines"]
    plans, pos = tables["replenishment_plans"], tables["purchase_orders"]
    asns, acks = tables["asns"], tables["supplier_acknowledgements"]
    suppliers, categories = tables["suppliers"], tables["categories"]

    received = receipts.merge(lines[["po_line_id", "category_id"]], on="po_line_id")
    observed = received_by_category_month(receipts, lines)
    planned = plans.groupby(["category_id",
                             plans.planning_date.add(pd.Timedelta(days=60)).dt.year.rename("year"),
                             plans.planning_date.add(pd.Timedelta(days=60)).dt.month.rename("month")]
                            ).planned_cases.sum()

    lines_ = []
    add = lines_.append
    add("# Seasonality validation report")
    add("")
    add("Generated by `python -m src.visualization.seasonality_report`. The profiles in")
    add("`config/seasonality.json` drive generation only — they are not Meta Model entities.")
    add("")

    add("## 1. Records by entity and calendar year")
    date_cols = {"replenishment_plans": "planning_date", "purchase_orders": "po_creation_date",
                 "supplier_acknowledgements": "acknowledgement_date", "asns": "shipment_date",
                 "goods_receipts": "receipt_date", "dock_appointments": "appointment_date"}
    rows = []
    for name, col in date_cols.items():
        counts = tables[name].groupby(tables[name][col].dt.year).size()
        rows.append({"entity": name, **counts.to_dict(), "total": len(tables[name])})
    add(md_table(pd.DataFrame(rows).fillna(0)))
    add("")

    add("## 2–4. Monthly received cases by category, with year-over-year comparison")
    pivot = observed.rename_axis(index={"category_id": "category"}).reset_index()
    pivot["category"] = pivot.category.map(categories.set_index("category_id").category_name)
    wide = pivot.pivot_table(index=["category", "month"], columns="year",
                             values="grn_qty", aggfunc="sum").fillna(0).astype(int)
    wide["YoY (last vs first yr)"] = (wide.iloc[:, -1] / wide.iloc[:, 0].replace(0, np.nan) - 1)
    add(md_table(wide.round(2), index_name="category / month"))
    add("")
    add("Monthly replenishment plan quantities follow the same shape (planned_cases, by due month):")
    plan_wide = planned.rename_axis(index={"category_id": "category"}).reset_index()
    plan_wide["category"] = plan_wide.category.map(categories.set_index("category_id").category_name)
    add(md_table(plan_wide.pivot_table(index=["category", "month"], columns="year",
                                       values="planned_cases", aggfunc="sum").fillna(0).astype(int),
                 index_name="category / month"))
    add("")

    add("## 5. Configured seasonal profiles")
    profile_rows = [{"category": name, **{MONTHS[i]: v for i, v in enumerate(spec["monthly_multiplier"])}}
                    for name, spec in config["categories"].items()]
    add(md_table(pd.DataFrame(profile_rows)))
    add("")
    add("Observed monthly index in GRN receipts (received / mean, all years pooled):")
    obs_index = observed.groupby(["category_id", "month"]).sum().unstack("month")
    obs_index = obs_index.div(obs_index.mean(axis=1), axis=0)
    obs_index.index = obs_index.index.map(categories.set_index("category_id").category_name)
    obs_index.columns = MONTHS
    add(md_table(obs_index.round(2), index_name="category"))
    add("")
    add("Charts: `figures/seasonality_profile_vs_received.png`, `figures/seasonality_by_year.png`,")
    add("`figures/seasonality_plan_vs_received.png`.")
    add("")

    add("## 6. Received vs planned")
    planned_total = plans.planned_cases.sum()
    ordered_total = lines.ordered_cases.sum()
    received_total = received.grn_qty.sum()
    add(md_table(pd.DataFrame([
        {"measure": "Replenishment planned cases", "cases": planned_total},
        {"measure": "PO ordered cases", "cases": ordered_total},
        {"measure": "GRN received cases", "cases": received_total},
        {"measure": "Received / ordered", "cases": f"{received_total / ordered_total:.1%}"},
    ])))
    add("")

    add("## 7. Supplier fulfilment and delay by country")
    po_sup = pos[["po_id", "supplier_id"]]
    line_sup = lines.merge(po_sup, on="po_id").merge(
        suppliers[["supplier_id", "supplier_country"]], on="supplier_id")
    arrived = line_sup.merge(
        received.groupby("po_line_id").agg(received=("grn_qty", "sum"),
                                           first_receipt=("receipt_date", "min")).reset_index(),
        on="po_line_id", how="left")
    arrived["delay_days"] = (arrived.first_receipt - arrived.due_date).dt.days
    fulfil = arrived.groupby("supplier_country").agg(
        lines=("po_line_id", "size"),
        fill_rate=("received", lambda s: s.sum() / arrived.loc[s.index, "ordered_cases"].sum()),
        pct_late=("delay_days", lambda s: s.gt(0).mean() * 100),
        mean_delay=("delay_days", lambda s: s.clip(lower=0).mean()),
    )
    add(md_table(fulfil.round(2), index_name="country"))
    add("")

    add("## 8. Missing ASN frequency")
    closed = lines.loc[lines.closed_at.notna(), "po_line_id"]
    shipped = asns.po_line_id.unique()
    missing = 1 - closed.isin(shipped).mean()
    add(f"{missing:.1%} of closed PO lines have no ASN ({(~closed.isin(shipped)).sum():,} of {len(closed):,}).")
    add("")

    add("## 9. Partial shipment and partial GRN")
    merged = acks.merge(asns.groupby("po_line_id").shipped_cases.sum().rename("shipped"),
                        on="po_line_id", how="left")
    merged = merged.merge(lines.set_index("po_line_id").ordered_cases, on="po_line_id")
    add(f"- Lines where shipped < acknowledged: "
        f"{(merged.shipped.fillna(0) < merged.acknowledged_quantity).mean():.1%}")
    rcv = received.groupby("po_line_id").grn_qty.sum()
    ordered = lines.set_index("po_line_id").ordered_cases
    partial = rcv[rcv < ordered.loc[rcv.index]]
    add(f"- Lines received below ordered quantity: {len(partial):,} of {len(rcv):,} received lines "
        f"({len(partial) / len(rcv):.1%})")
    add("")

    add("## 10–12. Integrity, date/quantity and leakage checks")
    add("Covered by `python -m src.validation.validate_data` — see `reports/data_quality_report.md`.")
    add("That suite verifies primary/foreign keys, chronology, non-negative quantities, and that")
    add("every record's `available_at` respects the visibility timeline (the leakage guard).")
    add("")
    return "\n".join(lines_)


def main():
    config = json.loads(SEASONALITY_CONFIG.read_text(encoding="utf-8"))
    names = ("goods_receipts", "purchase_order_lines", "purchase_orders", "replenishment_plans",
             "asns", "supplier_acknowledgements", "suppliers", "categories", "dock_appointments")
    tables = {name: load(name) for name in names}
    receipts, lines = tables["goods_receipts"], tables["purchase_order_lines"]

    FIG_DIR.mkdir(parents=True, exist_ok=True)
    observed = received_by_category_month(receipts, lines)
    planned = tables["replenishment_plans"].groupby(
        ["category_id",
         tables["replenishment_plans"].planning_date.add(pd.Timedelta(days=60)).dt.year.rename("year"),
         tables["replenishment_plans"].planning_date.add(pd.Timedelta(days=60)).dt.month.rename("month")]
    ).planned_cases.sum()

    profile_chart(config, observed, tables["categories"])
    years_chart(observed, tables["categories"])
    plan_vs_received_chart(planned, observed, tables["categories"])

    report = build_report(tables, config)
    path = REPORTS_DIR / "seasonality_report.md"
    path.write_text(report, encoding="utf-8")
    print(f"Wrote {path} and seasonality figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
