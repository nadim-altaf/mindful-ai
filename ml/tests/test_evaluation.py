import json
import hashlib
from copy import deepcopy

import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import train_test_split

from ml.evaluation import (
    EvaluationValidationError, build_evaluation_report, describe_pipeline, record_training_run, write_evaluation_report,
)
from ml.generate_synthetic_data import FEATURE_COLUMNS, TARGET_COLUMNS, generate_dataset
from ml.provenance import dataset_sha256, model_safety_status
from ml.train import build_pipeline, make_models, train_models


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    from unittest.mock import patch

    path = tmp_path_factory.mktemp("evaluation")
    data = generate_dataset(360, seed=7)
    # Exercise the real trainer with one inexpensive existing candidate.
    with patch("ml.train.make_models", side_effect=lambda seed=42: {
        "logistic_regression": LogisticRegression(max_iter=1500, class_weight="balanced", random_state=seed)
    }):
        metrics = train_models(data, path, seed=19, source_type="synthetic_generated", label_source="rule_derived")
    report = json.loads((path / "evaluation.json").read_text(encoding="utf-8"))
    manifest = json.loads((path / "provenance.json").read_text(encoding="utf-8"))
    return path, data, metrics, report, manifest


def report_inputs(trained):
    path, data, metrics, report, manifest = trained
    configuration = report["training_configuration"]
    diagnostics = report.get("synthetic_diagnostics")
    run = record_training_run(data=data, seed=19, configuration=configuration, provenance=manifest,
                              metrics=metrics, artifact_dir=path, diagnostics=diagnostics)
    return dict(data=data, seed=19, configuration=configuration, provenance=manifest,
                metrics=metrics, run=run, artifact_dir=path, diagnostics=diagnostics)


def test_report_schema_and_provenance(trained):
    path, data, metrics, report, manifest = trained
    assert report["evaluation_schema_version"] == 1
    assert report["dataset"]["sha256"] == dataset_sha256(data) == manifest["training_data"]["sha256"]
    assert report["dataset"]["row_count"] == len(data)
    assert report["status"] == "synthetic_research_only"
    assert report["dataset"]["declared_label_source"] == "rule_derived"
    assert report["dataset"]["origin_verification"] == "not_independently_verified"
    assert report["random_seed"] == 19
    assert report["feature_schema"] == FEATURE_COLUMNS
    assert report["artifacts_sha256"] == manifest["artifacts_sha256"]
    for name, digest in report["artifacts_sha256"].items():
        assert hashlib.sha256((path / name).read_bytes()).hexdigest() == digest
        assert hashlib.sha256((path / "model_v1" / name).read_bytes()).hexdigest() == digest
    assert report["dependency_versions"]["scikit-learn"]
    assert report["split_strategy"]["test_fraction"] == 0.2
    assert set(report["metrics"]) == set(TARGET_COLUMNS)
    assert report["metrics"]["stress_risk"]["test_metrics"]["accuracy"] == metrics["stress_risk"]["test_metrics"]["accuracy"]
    assert not report["individualized_predictions_allowed"]
    assert not model_safety_status(path)["individualized_predictions_allowed"]
    assert not model_safety_status(path / "model_v1")["individualized_predictions_allowed"]


def test_rebuild_is_deterministic_and_contains_only_aggregate_metrics(trained):
    _, data, metrics, report, manifest = trained
    rebuilt = build_evaluation_report(**report_inputs(trained))
    assert rebuilt == report
    assert dataset_sha256(data.copy()) == dataset_sha256(data)
    assert dataset_sha256(data.iloc[::-1]) != dataset_sha256(data)
    assert "classification_report" not in json.dumps(report)
    assert set(report["metrics"]["stress_risk"]["test_metrics"]) == {
        "accuracy", "precision_macro", "recall_macro", "macro_f1", "roc_auc_ovr_macro"
    }


def test_metrics_match_existing_pipeline(trained):
    _, data, _, report, _ = trained
    target = TARGET_COLUMNS[0]
    x_train, x_test, y_train, y_test = train_test_split(
        data[FEATURE_COLUMNS], data[target], test_size=0.2, stratify=data[target], random_state=19
    )
    model = build_pipeline(LogisticRegression(max_iter=1500, class_weight="balanced", random_state=19), 19)
    predicted = model.fit(x_train, y_train).predict(x_test)
    result = report["metrics"][target]["test_metrics"]
    assert result["accuracy"] == pytest.approx(accuracy_score(y_test, predicted), abs=1e-10, rel=0)
    assert result["recall_macro"] == pytest.approx(recall_score(y_test, predicted, average="macro"), abs=1e-10, rel=0)
    assert result["macro_f1"] == pytest.approx(f1_score(y_test, predicted, average="macro"), abs=1e-10, rel=0)


def test_repeated_training_is_reproducible(trained, tmp_path):
    from unittest.mock import patch

    _, data, _, report, _ = trained
    with patch("ml.train.make_models", side_effect=lambda seed=42: {
        "logistic_regression": LogisticRegression(max_iter=1500, class_weight="balanced", random_state=seed)
    }):
        train_models(data, tmp_path, seed=19, source_type="synthetic_generated", label_source="rule_derived")
    repeated = json.loads((tmp_path / "evaluation.json").read_text(encoding="utf-8"))
    assert repeated["dataset"] == report["dataset"]
    assert repeated["random_seed"] == report["random_seed"]
    for target in TARGET_COLUMNS:
        first = report["metrics"][target]
        second = repeated["metrics"][target]
        assert first["best_model"] == second["best_model"]
        assert second["test_metrics"] == pytest.approx(first["test_metrics"], abs=1e-10, rel=0)
        assert second["cross_validation"]["logistic_regression"] == pytest.approx(
            first["cross_validation"]["logistic_regression"], abs=1e-10, rel=0
        )


def test_missing_or_inconsistent_metadata_fails_closed(trained):
    _, data, metrics, _, manifest = trained
    for field in ("training_data", "artifacts_sha256", "model_bundle"):
        incomplete = deepcopy(manifest)
        del incomplete[field]
        with pytest.raises(ValueError):
            build_evaluation_report(**{**report_inputs(trained), "provenance": incomplete})
    changed = deepcopy(manifest)
    changed["training_data"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="digest"):
        build_evaluation_report(**{**report_inputs(trained), "provenance": changed})


def test_unverified_sources_never_authorize_and_free_text_is_not_reported(trained):
    _, data, metrics, _, manifest = trained
    unverified = deepcopy(manifest)
    unverified["training_data"]["source_type"] = "private source name"
    unverified["training_data"]["label_source"] = "private label"
    extra = deepcopy(metrics)
    extra[TARGET_COLUMNS[0]]["private record"] = "sensitive content"
    args = report_inputs(trained)
    args["provenance"] = unverified
    args["metrics"] = extra
    args["diagnostics"] = None
    args["run"] = record_training_run(data=data, seed=19, configuration=args["configuration"],
                                     provenance=unverified, metrics=extra, artifact_dir=args["artifact_dir"])
    report = build_evaluation_report(**args)
    assert report["status"] == "provenance_unverified"
    assert not report["individualized_predictions_allowed"]
    assert "private" not in json.dumps(report)
    assert "sensitive content" not in json.dumps(report)


def test_json_writer_rejects_nonfinite_metrics(tmp_path):
    with pytest.raises(ValueError):
        write_evaluation_report(tmp_path / "report.json", {"metric": float("nan")})


@pytest.mark.parametrize("case", [
    "schema", "best_missing", "empty_cv", "artifact_hash", "artifact_bytes", "seed",
    "configuration", "nan", "infinity", "negative", "over_one", "boolean",
    "missing_metric", "bad_structure", "missing_run", "bad_configuration",
])
def test_rejects_inconsistent_or_malformed_inputs(trained, tmp_path, case):
    args = report_inputs(trained)
    args["provenance"] = deepcopy(args["provenance"])
    args["metrics"] = deepcopy(args["metrics"])
    args["configuration"] = deepcopy(args["configuration"])
    target = TARGET_COLUMNS[0]
    item = args["metrics"][target]
    if case == "schema":
        args["provenance"]["schema_version"] = 999
    elif case == "best_missing":
        item["best_model"] = "svm"
    elif case == "empty_cv":
        item["cross_validation"] = {}
    elif case == "artifact_hash":
        args["provenance"]["artifacts_sha256"][f"{target}.joblib"] = "0" * 64
    elif case == "artifact_bytes":
        for name in args["provenance"]["artifacts_sha256"]:
            (tmp_path / name).write_bytes((args["artifact_dir"] / name).read_bytes())
        (tmp_path / f"{target}.joblib").write_bytes(b"changed")
        args["artifact_dir"] = tmp_path
    elif case == "seed":
        args["seed"] = 20
    elif case == "configuration":
        args["configuration"]["holdout"]["test_fraction"] = 0.3
    elif case in ("nan", "infinity", "negative", "over_one", "boolean"):
        item["test_metrics"]["accuracy"] = {
            "nan": float("nan"), "infinity": float("inf"), "negative": -0.1,
            "over_one": 1.1, "boolean": True,
        }[case]
    elif case == "missing_metric":
        del item["test_metrics"]["accuracy"]
    elif case == "bad_structure":
        args["metrics"] = []
    elif case == "missing_run":
        args["run"] = None
    elif case == "bad_configuration":
        args["configuration"] = None
    with pytest.raises(EvaluationValidationError):
        build_evaluation_report(**args)


def test_digest_matches_fixed_csv_reference():
    import pandas as pd

    # Independently calculated SHA-256 of the UTF-8 bytes b"x,y\n1,2\n3,4\n".
    fixture = pd.DataFrame({"x": [1, 3], "y": [2, 4]})
    assert dataset_sha256(fixture) == "2a2b86e74ffd5e6a9b75e52a105cf9d02920837179f8e8961aa15411d380f7a3"


def test_receipt_rejects_replaced_artifacts_and_matching_manifest(trained, tmp_path):
    args = report_inputs(trained)
    args["provenance"] = deepcopy(args["provenance"])
    for name in args["provenance"]["artifacts_sha256"]:
        (tmp_path / name).write_bytes((args["artifact_dir"] / name).read_bytes())
    name = f"{TARGET_COLUMNS[0]}.joblib"
    replacement = b"replacement artifact"
    (tmp_path / name).write_bytes(replacement)
    args["provenance"]["artifacts_sha256"][name] = hashlib.sha256(replacement).hexdigest()
    args["artifact_dir"] = tmp_path
    with pytest.raises(EvaluationValidationError, match="receipt"):
        build_evaluation_report(**args)


def test_receipt_rejects_changed_metrics(trained):
    args = report_inputs(trained)
    args["metrics"] = deepcopy(args["metrics"])
    args["metrics"][TARGET_COLUMNS[0]]["test_metrics"]["accuracy"] = 0.123
    with pytest.raises(EvaluationValidationError, match="receipt"):
        build_evaluation_report(**args)


def test_record_rejects_injected_configuration_path(trained):
    args = report_inputs(trained)
    configuration = deepcopy(args["configuration"])
    configuration["pipelines"]["logistic_regression"]["unexpected_path"] = "C:/private/local/file"
    with pytest.raises(EvaluationValidationError):
        record_training_run(data=args["data"], seed=args["seed"], configuration=configuration,
                            provenance=args["provenance"], metrics=args["metrics"],
                            artifact_dir=args["artifact_dir"])


def test_all_existing_candidates_have_stable_bounded_configuration():
    import json
    from sklearn.base import clone

    for model in make_models(seed=19).values():
        pipeline = build_pipeline(model, seed=19)
        description = describe_pipeline(pipeline)
        assert description == describe_pipeline(clone(pipeline))
        serialized = json.dumps(description, allow_nan=False)
        assert "preprocessor" in serialized
        assert "SMOTE" in serialized
        assert '"random_state": 19' in serialized
