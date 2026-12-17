"""Train, compare, and persist synthetic-data wellbeing risk models."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from .generate_synthetic_data import FEATURE_COLUMNS, TARGET_COLUMNS, generate_dataset
from .provenance import write_provenance

CATEGORICAL_FEATURES = ["gpa_trend", "department_group"]
NUMERIC_FEATURES = [column for column in FEATURE_COLUMNS if column not in CATEGORICAL_FEATURES]


def build_preprocessor() -> ColumnTransformer:
    """Build a leakage-safe imputation, encoding, and scaling transformer."""
    numeric = Pipeline(
        [("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]
    )
    categorical = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        [("numeric", numeric, NUMERIC_FEATURES), ("categorical", categorical, CATEGORICAL_FEATURES)],
        remainder="drop",
    )


def make_models(seed: int = 42) -> dict[str, Any]:
    """Return the three required candidate classifiers."""
    return {
        "logistic_regression": LogisticRegression(max_iter=1500, class_weight="balanced", random_state=seed),
        "random_forest": RandomForestClassifier(n_estimators=180, class_weight="balanced", random_state=seed, n_jobs=-1),
        "decision_tree": DecisionTreeClassifier(max_depth=8, class_weight="balanced", random_state=seed),
        "svm": SVC(probability=True, class_weight="balanced", random_state=seed),
        "xgboost": XGBClassifier(
            n_estimators=180, max_depth=4, learning_rate=0.06, subsample=0.9,
            colsample_bytree=0.9, objective="multi:softprob", eval_metric="mlogloss",
            tree_method="hist", random_state=seed, n_jobs=2,
        ),
    }


def build_pipeline(model: Any, seed: int = 42) -> Pipeline:
    """Create a pipeline where SMOTE is fitted only on each training fold."""
    return Pipeline(
        [
            ("preprocessor", build_preprocessor()),
            ("smote", SMOTE(random_state=seed)),
            ("model", model),
        ]
    )


def _roc_auc(estimator: Pipeline, x: pd.DataFrame, y: pd.Series) -> float:
    probabilities = estimator.predict_proba(x)
    return float(roc_auc_score(y, probabilities, multi_class="ovr", average="macro"))


def train_models(
    data: pd.DataFrame,
    artifact_dir: Path = Path("ml/artifacts"),
    seed: int = 42,
    source_type: str = "unverified_external_data",
    label_source: str = "unverified",
) -> dict[str, Any]:
    """Train all candidates, save best artifacts, metrics, and confusion plots."""
    artifact_dir.mkdir(parents=True, exist_ok=True)
    x = data[FEATURE_COLUMNS]
    report: dict[str, Any] = {}
    x_train, x_test, y_train, y_test = {}, {}, {}, {}
    for target in TARGET_COLUMNS:
        x_train[target], x_test[target], y_train[target], y_test[target] = train_test_split(
            x, data[target], test_size=0.2, stratify=data[target], random_state=seed
        )
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        candidates: dict[str, Any] = {}
        label_map = {"Low": 0, "Moderate": 1, "High": 2}
        encoded_train = y_train[target].map(label_map)
        for name, estimator in make_models(seed).items():
            pipeline = build_pipeline(estimator, seed)
            candidate_y = encoded_train if name == "xgboost" else y_train[target]
            scores = cross_validate(
                pipeline, x_train[target], candidate_y, cv=cv,
                scoring={
                    "accuracy": "accuracy",
                    "precision": "precision_macro",
                    "recall": "recall_macro",
                    "f1": "f1_macro",
                    "roc_auc": _roc_auc,
                },
                n_jobs=1,
            )
            candidates[name] = {metric: float(np.mean(scores[f"test_{metric}"])) for metric in ["accuracy", "precision", "recall", "f1", "roc_auc"]}
        best_name = max(candidates, key=lambda name: (candidates[name]["recall"], candidates[name]["f1"], candidates[name]["roc_auc"]))
        best_pipeline = build_pipeline(make_models(seed)[best_name], seed).fit(
            x_train[target], encoded_train if best_name == "xgboost" else y_train[target]
        )
        predictions = best_pipeline.predict(x_test[target])
        if best_name == "xgboost":
            predictions = pd.Series(predictions).map({0: "Low", 1: "Moderate", 2: "High"}).to_numpy()
        metrics = {
            "accuracy": float(accuracy_score(y_test[target], predictions)),
            "precision_macro": float(precision_score(y_test[target], predictions, average="macro", zero_division=0)),
            "recall_macro": float(recall_score(y_test[target], predictions, average="macro", zero_division=0)),
            "macro_f1": float(f1_score(y_test[target], predictions, average="macro", zero_division=0)),
            "roc_auc_ovr_macro": _roc_auc(
                best_pipeline,
                x_test[target],
                y_test[target].map(label_map) if best_name == "xgboost" else y_test[target],
            ),
            "classification_report": classification_report(y_test[target], predictions, output_dict=True, zero_division=0),
        }
        matrix = confusion_matrix(y_test[target], predictions, labels=["Low", "Moderate", "High"])
        figure, axis = plt.subplots(figsize=(5, 4))
        axis.imshow(matrix, cmap="Blues")
        axis.set(title=f"{target} confusion matrix", xlabel="Predicted", ylabel="Actual")
        axis.set_xticks(range(3), ["Low", "Moderate", "High"])
        axis.set_yticks(range(3), ["Low", "Moderate", "High"])
        for row in range(3):
            for column in range(3):
                axis.text(column, row, matrix[row, column], ha="center", va="center")
        figure.tight_layout()
        figure.savefig(artifact_dir / f"{target}_confusion_matrix.png", dpi=150)
        plt.close(figure)
        figure, axis = plt.subplots(figsize=(5, 4))
        probabilities = best_pipeline.predict_proba(x_test[target])
        for class_index, class_name in enumerate(["Low", "Moderate", "High"]):
            actual = (y_test[target] == class_name).astype(int)
            from sklearn.metrics import RocCurveDisplay
            RocCurveDisplay.from_predictions(actual, probabilities[:, class_index], name=class_name, ax=axis)
        axis.set(title=f"{target} one-vs-rest ROC", xlabel="False positive rate", ylabel="True positive rate")
        figure.tight_layout()
        figure.savefig(artifact_dir / f"{target}_roc.png", dpi=150)
        plt.close(figure)
        version_dir = artifact_dir / "model_v1"
        version_dir.mkdir(exist_ok=True)
        joblib.dump(
            {
                "pipeline": best_pipeline,
                "feature_names": FEATURE_COLUMNS,
                "model_name": best_name,
                "model_version": "model_v1",
                "classes": (
                    ["Low", "Moderate", "High"]
                    if best_name == "xgboost"
                    else list(best_pipeline.classes_)
                ),
                "label_map": label_map if best_name == "xgboost" else None,
            },
            artifact_dir / f"{target}.joblib",
        )
        joblib.dump(
            {
                "pipeline": best_pipeline,
                "feature_names": FEATURE_COLUMNS,
                "model_name": best_name,
                "model_version": "model_v1",
                "classes": (
                    ["Low", "Moderate", "High"]
                    if best_name == "xgboost"
                    else list(best_pipeline.classes_)
                ),
                "label_map": label_map if best_name == "xgboost" else None,
            },
            version_dir / f"{target}.joblib",
        )
        report[target] = {"best_model": best_name, "cross_validation": candidates, "test_metrics": metrics}
    (artifact_dir / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_provenance(
        artifact_dir,
        data,
        source_type=source_type,
        label_source=label_source,
    )
    write_provenance(
        artifact_dir / "model_v1",
        data,
        source_type=source_type,
        label_source=label_source,
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Train wellbeing risk models.")
    parser.add_argument("--data", type=Path)
    parser.add_argument("--artifacts", type=Path, default=Path("ml/artifacts"))
    args = parser.parse_args()
    if args.data:
        data = pd.read_csv(args.data)
        source_type, label_source = "unverified_external_data", "unverified"
    else:
        data = generate_dataset()
        source_type, label_source = "synthetic_generated", "rule_derived"
    train_models(data, args.artifacts, source_type=source_type, label_source=label_source)


if __name__ == "__main__":
    main()
