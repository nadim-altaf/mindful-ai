"""Evaluate synthetic-model performance across year and department groups."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import recall_score

from .generate_synthetic_data import FEATURE_COLUMNS, TARGET_COLUMNS


def evaluate_subgroups(data: pd.DataFrame, artifact_dir: Path) -> dict:
    report: dict[str, dict] = {}
    for target in TARGET_COLUMNS:
        artifact = joblib.load(artifact_dir / f"{target}.joblib")
        predictions = artifact["pipeline"].predict(data[FEATURE_COLUMNS])
        frame = data[["year_of_study", "department_group", target]].copy()
        frame["prediction"] = predictions
        groups = {}
        for column in ("year_of_study", "department_group"):
            values = {}
            for value, group in frame.groupby(column, observed=True):
                values[str(value)] = {
                    "macro_recall": float(recall_score(group[target], group["prediction"], average="macro", zero_division=0)),
                    "rows": int(len(group)),
                }
            recalls = [item["macro_recall"] for item in values.values()]
            groups[column] = {"groups": values, "recall_gap": float(max(recalls) - min(recalls)) if recalls else 0.0}
        report[target] = groups
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, default=Path("ml/artifacts"))
    args = parser.parse_args()
    output = evaluate_subgroups(pd.read_csv(args.data), args.artifacts)
    (args.artifacts / "fairness.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
