"""Rank candidates using validation only and save held-out comparison rows."""

import pandas as pd


def select_model(validation, classification):
    metric = "f1" if classification else "mae"
    return (max if classification else min)(validation, key=lambda name: validation[name][metric])


def comparison_table(validation, test, winner, baseline, selection_metric):
    return pd.DataFrame([
        {"model": name, "validation_" + selection_metric: validation[name][selection_metric],
         "selected": name == winner, "baseline": name == baseline, **scores}
        for name, scores in test.items()
    ])
