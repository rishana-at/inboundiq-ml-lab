"""Train DC inbound case forecasts and compare them with the identical-row rule baseline."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from src.evaluation.model_comparison import comparison_table
from src.evaluation.regression_metrics import regression_scores
from src.forecasting.baseline import HORIZONS
from src.forecasting.ledger import STAGES
from src.models.po_training import (
    RUNS, THREADS, fit_candidates, predict_values, read_examples, save_artifacts, split_examples,
)
from src.preprocessing.feature_engineering import CAPACITY, TASKS
from src.utils.config import EVALUATION_RESULTS_DIR, MODELS_DIR, PROCESSED_DATA_DIR

ARTIFACT = "dc_inbound_forecaster"
RULE = "RuleBaseline"


def checked_splits(frame, run):
    task = TASKS[run.dataset]
    if frame[list(task.keys)].isna().any().any() or frame.duplicated(list(task.keys)).any():
        raise ValueError("Each DC, forecast date, category and snapshot must identify one row.")
    if not frame.stage.isin(STAGES).all() or not frame.forecast_horizon.isin(HORIZONS).all():
        raise ValueError("Unknown snapshot stage or forecast horizon.")
    if frame.loc[frame.stage.ne("dock"), list(CAPACITY)].notna().any().any():
        raise ValueError("Capacity inputs are only available to dock-stage snapshots.")
    if not np.isfinite(frame[[task.target, "forecast_cases"]]).all().all() or (
        frame[[task.target, "forecast_cases"]].lt(0).any().any()
    ):
        raise ValueError("Expected finite, nonnegative actual cases and rule forecasts.")
    splits = split_examples(frame, run)
    for rows in splits.values():
        date = pd.to_datetime(rows.forecast_date, format="ISO8601")
        lag = (date - rows.prediction_at.dt.normalize()).dt.days
        if not lag.eq(rows.forecast_horizon).all() or not rows.label_available_at.ge(date + pd.Timedelta(days=1)).all():
            raise ValueError("Snapshot horizon and label timestamps must match the forecast date.")
    return splits


def score_cases(actual, prediction):
    actual, prediction = np.asarray(actual), np.asarray(prediction)
    nonzero = actual > 0
    scores = dict(rows=len(actual), nonzero_rows=int(nonzero.sum()), actual_cases=actual.sum(),
                  predicted_on_zero_rows=prediction[~nonzero].sum())
    if not len(actual):
        return {**scores, **dict.fromkeys(("mae", "rmse", "wmape", "total_signed_bias", "r2"), np.nan)}
    common = regression_scores(actual, prediction, case_volume=True)
    return {**scores, "mae": common["mae"], "rmse": common["rmse"], "wmape": common["wmape"],
            "total_signed_bias": (prediction - actual).sum(),
            "r2": common["r2"] if np.unique(actual).size > 1 else np.nan}


def breakdown(rows, predictions):
    groups = [("all", "all", rows)]
    for key, values in rows.groupby(["stage", "forecast_horizon"], sort=False):
        groups.append((*key, values))
    for stage, values in rows.groupby("stage", sort=False):
        groups.append((stage, "all", values))
    for horizon, values in rows.groupby("forecast_horizon", sort=False):
        groups.append(("all", horizon, values))
    result = []
    for stage, horizon, values in groups:
        for population, subset in (("all", values), ("nonzero", values.loc[values.actual_cases.gt(0)])):
            for name, prediction in predictions.items():
                scores = score_cases(subset.actual_cases, prediction.loc[subset.index])
                result.append({"stage": stage, "horizon": horizon, "population": population, "model": name, **scores})
    return pd.DataFrame(result)


def train_dc(data_dir, models_dir, results_dir):
    run = RUNS[ARTIFACT]
    task = TASKS[run.dataset]
    data = checked_splits(read_examples(data_dir, run), run)
    trained, validation, importance, winner = fit_candidates(run, data)
    held_out = data["test"]
    predictions = {RULE: held_out.forecast_cases}
    with threadpool_limits(limits=THREADS):
        for name, model in trained.items():
            values, _ = predict_values(model, held_out[list(task.features)], classification=False)
            predictions[name] = pd.Series(values, index=held_out.index)

    validation[RULE] = score_cases(data["validation"].actual_cases, data["validation"].forecast_cases)
    test = {name: score_cases(held_out.actual_cases, values) for name, values in predictions.items()}
    table = comparison_table(validation, test, winner, RULE, "mae")
    details = breakdown(held_out, predictions)
    save_artifacts(ARTIFACT, models_dir, results_dir, trained[winner], winner, table, importance)
    details.to_csv(results_dir / f"{ARTIFACT}_breakdown.csv", index=False)

    print("Rows: " + ", ".join(f"{key}={len(value):,}" for key, value in data.items()))
    print(table.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print(f"Saved {winner} (selected by validation MAE among ML candidates) as {ARTIFACT}.joblib.")
    change = test[winner]["mae"] - test[RULE]["mae"]
    print(f"Selected ML minus rule test MAE: {change:+.4f} cases per row (negative is better).")
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=PROCESSED_DATA_DIR)
    parser.add_argument("--models-dir", type=Path, default=MODELS_DIR)
    parser.add_argument("--results-dir", type=Path, default=EVALUATION_RESULTS_DIR)
    args = parser.parse_args()
    try:
        train_dc(args.data_dir, args.models_dir, args.results_dir)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\nRun Phase 5 first and use its validated CSV exports.\n")


if __name__ == "__main__":
    main()
