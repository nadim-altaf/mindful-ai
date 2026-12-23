"""Descriptive evaluation reports bound to metadata captured by the trainer."""

from __future__ import annotations

import hashlib
import json
import math
import platform
import re
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import numpy as np

from .generate_synthetic_data import FEATURE_COLUMNS, TARGET_COLUMNS
from .evaluation_metrics import validate_diagnostics
from .provenance import SCHEMA_VERSION as PROVENANCE_SCHEMA_VERSION, dataset_sha256, sha256_file

SCHEMA_VERSION = 1
DEPENDENCIES = ("numpy", "pandas", "scipy", "scikit-learn", "imbalanced-learn", "xgboost", "joblib", "threadpoolctl")
MODELS = {"logistic_regression", "random_forest", "decision_tree", "svm", "xgboost"}
ESTIMATORS = {"LogisticRegression", "RandomForestClassifier", "DecisionTreeClassifier", "SVC", "XGBClassifier"}
STEPS = ESTIMATORS | {"ColumnTransformer", "Pipeline", "SimpleImputer", "StandardScaler", "OneHotEncoder", "SMOTE"}
SELECTION = ("recall", "f1", "roc_auc")
CONFIG_STRINGS = {
    "balanced", "best", "deprecated", "gini", "hist", "lbfgs", "mlogloss",
    "multi:softprob", "ovr", "rbf", "scale", "sqrt", "median", "most_frequent",
    "ignore", "auto", "drop", "concat", *FEATURE_COLUMNS,
}


class EvaluationValidationError(ValueError):
    """The supplied evaluation inputs do not match the recorded training run."""


def _canonical(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise EvaluationValidationError("Invalid evaluation structure") from exc


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _bounded(value: Any) -> Any:
    """Allow plain bounded configuration values only, never reprs or paths."""
    if value is np.float64:
        return "numpy_float64"
    if value is None or type(value) in (bool, int):
        return value
    if type(value) is float:
        if math.isnan(value):
            return {"special": "nan_missing_value"}
        if not math.isfinite(value):
            raise EvaluationValidationError("Non-finite configuration value")
        return value
    if type(value) is str and value in CONFIG_STRINGS:
        return value
    if type(value) in (list, tuple) and len(value) <= 100:
        return [_bounded(item) for item in value]
    if type(value) is dict and len(value) <= 100:
        if all(type(key) is str and re.fullmatch(r"[A-Za-z0-9_]{1,80}", key) for key in value):
            return {key: _bounded(item) for key, item in value.items()}
    raise EvaluationValidationError("Unsupported configuration value")


def _describe_step(step: Any) -> dict:
    name = type(step).__name__
    if name not in STEPS:
        raise EvaluationValidationError("Unsupported pipeline component")
    if name == "Pipeline":
        return {"type": name, "steps": [{"name": _step_name(key), **_describe_step(value)} for key, value in step.steps]}
    if name == "ColumnTransformer":
        params = step.get_params(deep=False)
        return {"type": name, "parameters": _bounded({key: value for key, value in params.items() if key != "transformers"}),
                "transformers": [{"name": _step_name(key), "transformer": _describe_step(value),
                                  "columns": _bounded(columns)} for key, value, columns in step.transformers]}
    return {"type": name, "parameters": _bounded(step.get_params(deep=False))}


def _step_name(name: str) -> str:
    if name not in {"preprocessor", "smote", "model", "numeric", "categorical", "imputer", "scaler", "onehot"}:
        raise EvaluationValidationError("Unsupported pipeline step name")
    return name


def describe_pipeline(pipeline: Any) -> dict:
    """Capture the actual unfitted pipeline configuration before fitting."""
    return _describe_step(pipeline)


def _validate_configuration(configuration: Any, seed: int) -> None:
    """Accept only the trainer's supported settings and bounded pipeline descriptions."""
    def check_json(value: Any, depth: int = 0) -> None:
        if depth > 16:
            raise EvaluationValidationError("Invalid configuration structure")
        if value is None or type(value) in (bool, int, str):
            return
        if type(value) is float and math.isfinite(value):
            return
        if type(value) is list and len(value) <= 100:
            for item in value:
                check_json(item, depth + 1)
            return
        if type(value) is dict and len(value) <= 100 and all(type(key) is str for key in value):
            for item in value.values():
                check_json(item, depth + 1)
            return
        raise EvaluationValidationError("Invalid configuration value")

    if type(seed) is not int or type(configuration) is not dict:
        raise EvaluationValidationError("Invalid training configuration")
    check_json(configuration)
    pipelines = configuration.get("pipelines")
    if type(pipelines) is not dict or not pipelines or not set(pipelines) <= MODELS:
        raise EvaluationValidationError("Invalid candidate configuration")

    # Compare against the actual supported constructors. This also rejects extra
    # nested fields and strings that could carry paths or arbitrary objects.
    from .train import build_pipeline, make_models

    models = make_models(seed)
    expected = {
        "seed": seed,
        "holdout": {"test_fraction": 0.2, "stratify": "per_target", "random_state": seed},
        "cross_validation": {"type": "StratifiedKFold", "folds": 5, "shuffle": True, "random_state": seed},
        "selection": list(SELECTION),
        "scoring": ["accuracy", "precision_macro", "recall_macro", "f1_macro", "roc_auc_ovr_macro"],
        "pipelines": {name: describe_pipeline(build_pipeline(models[name], seed)) for name in pipelines},
    }
    if _canonical(configuration) != _canonical(expected):
        raise EvaluationValidationError("Unsupported training configuration")


@dataclass(frozen=True)
class TrainingRun:
    """In-process training receipt. This is not a signed governance attestation."""
    seed: int
    dataset_digest: str
    configuration_json: str
    configuration_digest: str
    manifest_digest: str
    metrics_digest: str
    artifact_hashes: tuple[tuple[str, str], ...]
    diagnostics_digest: str


def _metrics(metrics: Any) -> dict:
    def numbers(values: Any, keys: tuple[str, ...]) -> dict:
        if not isinstance(values, dict):
            raise EvaluationValidationError("Invalid metric structure")
        result = {}
        for key in keys:
            value = values.get(key)
            if type(value) not in (int, float) or not math.isfinite(value):
                raise EvaluationValidationError("Metric must be a finite number")
            # All metrics currently emitted are scores in [0, 1].
            if key not in {"accuracy", "precision", "recall", "f1", "roc_auc", "precision_macro",
                           "recall_macro", "macro_f1", "roc_auc_ovr_macro"} or not 0 <= value <= 1:
                raise EvaluationValidationError("Metric outside its supported range")
            result[key] = float(value)
        return result

    if not isinstance(metrics, dict) or not set(TARGET_COLUMNS) <= metrics.keys():
        raise EvaluationValidationError("Missing target metrics")
    result = {}
    for target in TARGET_COLUMNS:
        item = metrics[target]
        if not isinstance(item, dict):
            raise EvaluationValidationError("Invalid target metrics")
        cv = item.get("cross_validation")
        best = item.get("best_model")
        if not isinstance(cv, dict) or not cv or not set(cv) <= MODELS or not isinstance(best, str) or best not in cv:
            raise EvaluationValidationError("Invalid candidate results")
        result[target] = {
            "best_model": best,
            "cross_validation": {name: numbers(scores, ("accuracy", "precision", "recall", "f1", "roc_auc"))
                                 for name, scores in cv.items()},
            "test_metrics": numbers(item.get("test_metrics"), (
                "accuracy", "precision_macro", "recall_macro", "macro_f1", "roc_auc_ovr_macro")),
        }
    return result


def _manifest(provenance: Any, data: Any, artifact_dir: Path) -> tuple[dict, dict]:
    if (not isinstance(provenance, dict) or type(provenance.get("schema_version")) is not int
            or provenance["schema_version"] != PROVENANCE_SCHEMA_VERSION):
        raise EvaluationValidationError("Invalid provenance schema")
    training = provenance.get("training_data")
    hashes = provenance.get("artifacts_sha256")
    if not isinstance(training, dict) or not isinstance(hashes, dict):
        raise EvaluationValidationError("Incomplete provenance")
    if training.get("sha256") != dataset_sha256(data):
        raise EvaluationValidationError("Dataset digest mismatch")
    if (type(training.get("row_count")) is not int
            or training["row_count"] != len(data) or training.get("records_embedded") is not False
            or not isinstance(training.get("source_type"), str) or not isinstance(training.get("label_source"), str)
            or not isinstance(provenance.get("model_bundle"), str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", provenance["model_bundle"])):
        raise EvaluationValidationError("Inconsistent dataset provenance")
    if set(hashes) != {f"{target}.joblib" for target in TARGET_COLUMNS}:
        raise EvaluationValidationError("Invalid artifact set")
    for name, expected in hashes.items():
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise EvaluationValidationError("Invalid artifact digest")
        try:
            actual = sha256_file(artifact_dir / name)
        except OSError as exc:
            raise EvaluationValidationError("Artifact unavailable") from exc
        if actual != expected:
            raise EvaluationValidationError("Artifact digest mismatch")
    return training, hashes


def record_training_run(*, data: Any, seed: int, configuration: dict, provenance: dict,
                        metrics: dict, artifact_dir: Path, diagnostics: dict | None = None) -> TrainingRun:
    """Create the receipt at the end of the training process."""
    _validate_configuration(configuration, seed)
    training, hashes = _manifest(provenance, data, artifact_dir)
    if diagnostics is not None:
        if (training["source_type"], training["label_source"]) != ("synthetic_generated", "rule_derived"):
            raise EvaluationValidationError("Diagnostics require a synthetic declaration")
        validate_diagnostics(diagnostics)
    if type(seed) is not int or configuration.get("seed") != seed:
        raise EvaluationValidationError("Training seed mismatch")
    return TrainingRun(seed, training["sha256"], _canonical(configuration), _digest(configuration),
                       _digest(provenance), _digest(_metrics(metrics)), tuple(sorted(hashes.items())),
                       _digest(diagnostics))


def build_evaluation_report(data: Any, *, seed: int, configuration: dict, provenance: dict,
                            metrics: dict, run: TrainingRun, artifact_dir: Path,
                            diagnostics: dict | None = None) -> dict:
    """Validate inputs against the trainer's receipt before producing a report."""
    if not isinstance(run, TrainingRun) or not isinstance(configuration, dict):
        raise EvaluationValidationError("Training receipt required")
    _validate_configuration(configuration, seed)
    training, hashes = _manifest(provenance, data, artifact_dir)
    clean_metrics = _metrics(metrics)
    if (type(seed) is not int or seed != run.seed or configuration.get("seed") != seed
            or training["sha256"] != run.dataset_digest or _canonical(configuration) != run.configuration_json
            or _digest(configuration) != run.configuration_digest or _digest(provenance) != run.manifest_digest
            or _digest(clean_metrics) != run.metrics_digest or tuple(sorted(hashes.items())) != run.artifact_hashes
            or _digest(diagnostics) != run.diagnostics_digest):
        raise EvaluationValidationError("Training receipt mismatch")
    source = training["source_type"]
    label = training["label_source"]
    declared = (source, label) == ("synthetic_generated", "rule_derived")
    versions = {"python": platform.python_version()}
    for package in DEPENDENCIES:
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = None
    report = {
        "evaluation_schema_version": SCHEMA_VERSION,
        "dataset": {"sha256": training["sha256"], "row_count": training["row_count"],
                    "declared_source_type": source if declared else "unverified",
                    "declared_label_source": label if declared else "unverified",
                    "origin_verification": "not_independently_verified"},
        "random_seed": seed, "feature_schema": list(FEATURE_COLUMNS),
        "split_strategy": {"test_fraction": configuration["holdout"]["test_fraction"],
                           "holdout": configuration["holdout"]["stratify"],
                           "cross_validation": configuration["cross_validation"]["type"],
                           "folds": configuration["cross_validation"]["folds"]},
        "model_bundle": provenance["model_bundle"], "artifacts_sha256": dict(hashes),
        "training_configuration": json.loads(run.configuration_json),
        "configuration_sha256": run.configuration_digest, "metrics": clean_metrics,
        "dependency_versions": versions,
        "status": "synthetic_research_only" if declared else "provenance_unverified",
        "individualized_predictions_allowed": False,
        "limitations": ["Dataset origin is declared, not independently verified.",
                        "Evaluation does not establish clinical validity, real-world accuracy or fairness.",
                        "Model probabilities are not clinical certainty.",
                        "Row-level splits do not establish participant or temporal independence."],
    }
    if diagnostics is not None:
        if not declared:
            raise EvaluationValidationError("Diagnostics require a synthetic declaration")
        validate_diagnostics(diagnostics)
        report["synthetic_diagnostics"] = diagnostics
    return report


def write_evaluation_report(path: Path, report: dict[str, Any]) -> None:
    """Write strict JSON, rejecting non-finite values."""
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
