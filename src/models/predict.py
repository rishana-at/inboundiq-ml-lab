"""Load a trusted saved model and show predictions for held-out examples."""

import argparse
from pathlib import Path

import joblib
import pandas as pd

from src.forecasting.ledger import STAGES
from src.models.po_training import RUNS, predict_values, read_examples
from src.preprocessing.feature_engineering import TASKS
from src.utils.config import MODELS_DIR, PROCESSED_DATA_DIR


def predict_examples(artifact_name, data_dir, models_dir, n=None,
                     stage=None, horizon=None, date=None, top=False, model=None):
    run = RUNS[artifact_name]
    task = TASKS[run.dataset]
    if model is not None and model not in run.candidates:
        raise ValueError(f"Unknown candidate {model!r}; trained candidates: {', '.join(run.candidates)}.")
    # Non-winning candidates are saved under "<artifact>__<Name>.joblib"; the
    # validation winner keeps the canonical name.
    path = models_dir / f"{artifact_name}__{model}.joblib" if model else models_dir / f"{artifact_name}.joblib"
    if model and not path.exists():
        path = models_dir / f"{artifact_name}.joblib"
    bundle = joblib.load(path)
    if model and bundle["algorithm"] != model:
        raise ValueError(f"{model} artifact not found; retrain {artifact_name} to save every candidate.")
    if (bundle["dataset"], bundle["features"], bundle["classification"]) != (
        run.dataset, task.features, run.classification,
    ):
        raise ValueError("Saved model does not match the current feature contract; retrain it.")
    frame = read_examples(data_dir, run)
    test = frame.loc[frame.split.eq("test")].sort_values("prediction_at", kind="stable")
    if stage is not None or horizon is not None or date is not None:
        if run.dataset != "dc_inbound":
            raise ValueError("--stage, --horizon and --date only apply to dc_inbound_forecaster.")
        if stage is not None:
            test = test.loc[test.stage.eq(stage)]
        if horizon is not None:
            test = test.loc[test.forecast_horizon.eq(horizon)]
        if date is not None:
            test = test.loc[test.forecast_date.eq(pd.Timestamp(date).strftime("%Y-%m-%d"))]
    if test.empty:
        raise ValueError("No held-out test examples found for those filters.")
    values, probability = predict_values(bundle["model"], test[list(task.features)], run.classification)
    context = ["stage", "forecast_horizon", "forecast_cases"] if run.dataset == "dc_inbound" else []
    sample = test[list(task.keys) + context + [task.target]].rename(
        columns={task.target: "actual", "forecast_cases": "rule_baseline"},
    )
    sample["predicted"] = values
    if probability is not None:
        sample["probability_late"] = probability
    if top:
        sample = sample.sort_values("predicted", ascending=False)
    if n is not None:
        sample = sample.head(n)
    return bundle["algorithm"], task.target, sample


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=RUNS, required=True)
    parser.add_argument("--n", type=int, default=5)
    parser.add_argument("--stage", choices=STAGES,
                        help="dc_inbound only: keep snapshots at this visibility level")
    parser.add_argument("--horizon", type=int, choices=(1, 7),
                        help="dc_inbound only: keep this forecast horizon in days")
    parser.add_argument("--date",
                        help="dc_inbound only: keep this forecast date (YYYY-MM-DD)")
    parser.add_argument("--top", action="store_true",
                        help="rank rows by predicted value instead of prediction time")
    parser.add_argument("--model",
                        help="load a specific trained candidate (e.g. LightGBM) instead of "
                             "the validation winner; retrain the task once to create these files")
    parser.add_argument("--data-dir", type=Path, default=PROCESSED_DATA_DIR)
    parser.add_argument("--models-dir", type=Path, default=MODELS_DIR)
    args = parser.parse_args(argv)
    if args.n < 1:
        parser.error("--n must be positive")
    try:
        algorithm, target, sample = predict_examples(
            args.task, args.data_dir, args.models_dir, args.n,
            stage=args.stage, horizon=args.horizon, date=args.date, top=args.top,
            model=args.model,
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\nPrepare Phase 5 data and train the requested model first.\n")
    print(f"{args.task} ({algorithm}) — held-out test rows, target: {target}")
    display = sample.drop(columns=["rule_baseline"], errors="ignore")
    print(display.to_string(index=False, float_format=lambda value: f"{value:.3f}"))


if __name__ == "__main__":
    main()
