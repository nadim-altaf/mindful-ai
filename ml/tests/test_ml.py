from pathlib import Path

import pandas as pd

from ml.generate_synthetic_data import FEATURE_COLUMNS, generate_dataset
from ml.predict import _predict_with_artifacts, load_models
from ml.provenance import ModelProvenanceError, model_safety_status, require_individualized_prediction_approval, write_provenance
from ml.train import build_preprocessor, build_pipeline, make_models


def test_synthetic_data_has_expected_schema_and_labels() -> None:
    data = generate_dataset(120, seed=7)
    assert list(data.columns) == FEATURE_COLUMNS + ["stress_risk", "anxiety_risk", "depression_risk"]
    assert set(data["stress_risk"]) <= {"Low", "Moderate", "High"}
    assert len(data) == 120


def test_checked_in_legacy_model_bundle_is_not_approved_for_students() -> None:
    bundle = Path(__file__).parents[1] / "artifacts"
    status = model_safety_status(bundle)
    assert status["status"] == "provenance_unverified"
    assert status["individualized_predictions_allowed"] is False
    assert status["model_bundle"] == "model_v1"


def test_preprocessor_handles_missing_values() -> None:
    data = generate_dataset(100, seed=8)
    features = data[FEATURE_COLUMNS].copy()
    features.loc[0, "sleep_hours"] = None
    transformed = build_preprocessor().fit_transform(features)
    assert transformed.shape[0] == 100
    assert not pd.isna(transformed).any()


def test_prediction_returns_level_confidence_and_factors(tmp_path: Path) -> None:
    data = generate_dataset(180, seed=9)
    artifact = {
        "pipeline": build_pipeline(make_models()["logistic_regression"]).fit(
            data[FEATURE_COLUMNS], data["stress_risk"]
        ),
        "feature_names": FEATURE_COLUMNS,
        "model_name": "logistic_regression",
    }
    student = data.iloc[0][FEATURE_COLUMNS].to_dict()
    result = _predict_with_artifacts(student, {"stress_risk": artifact, "anxiety_risk": artifact, "depression_risk": artifact})
    assert set(result) == {"stress_risk", "anxiety_risk", "depression_risk"}
    assert result["stress_risk"]["risk_level"] in {"Low", "Moderate", "High"}
    assert 0 <= result["stress_risk"]["confidence"] <= 1
    assert len(result["stress_risk"]["top_factors"]) == 5
    assert result["stress_risk"]["top_factors"][0]["explanation"]


def test_prediction_explanations_are_finite_and_non_clinical_for_missing_inputs() -> None:
    data = generate_dataset(180, seed=10)
    artifact = {
        "pipeline": build_pipeline(make_models()["logistic_regression"]).fit(
            data[FEATURE_COLUMNS], data["stress_risk"]
        ),
        "feature_names": FEATURE_COLUMNS,
        "model_name": "logistic_regression",
    }
    student = {name: None for name in FEATURE_COLUMNS}
    student["phq9_total"] = 6
    result = _predict_with_artifacts(student, {"stress_risk": artifact, "anxiety_risk": artifact, "depression_risk": artifact})
    for target in result.values():
        assert 0 <= target["confidence"] <= 1
        for factor in target["top_factors"]:
            assert factor["feature"]
            assert factor["explanation"]
            assert "diagnos" not in factor["explanation"].lower()
            assert "caus" in factor["explanation"].lower()


def _write_dummy_bundle(path: Path, source_type: str = "synthetic_generated") -> dict:
    path.mkdir(parents=True, exist_ok=True)
    for target in ("stress_risk", "anxiety_risk", "depression_risk"):
        (path / f"{target}.joblib").write_bytes(f"test artifact: {target}".encode())
    data = pd.DataFrame({"feature": [1, 2], "label": ["Low", "High"]})
    return write_provenance(
        path,
        data,
        source_type=source_type,
        label_source="rule_derived" if source_type == "synthetic_generated" else "unverified",
    )


def test_synthetic_rule_derived_bundle_is_demo_only_and_rejected(tmp_path: Path) -> None:
    bundle = tmp_path / "models"
    manifest = _write_dummy_bundle(bundle)
    assert manifest["use_restriction"] == "research_demo_only"
    status = model_safety_status(bundle)
    assert status["status"] == "research_demo_only"
    assert status["individualized_predictions_allowed"] is False
    assert status["model_bundle"] == "model_v1"
    try:
        require_individualized_prediction_approval(bundle)
    except ModelProvenanceError:
        pass
    else:
        raise AssertionError("Synthetic models must not produce individualized predictions")


def test_missing_and_unverifiable_provenance_fail_closed(tmp_path: Path, monkeypatch) -> None:
    missing = tmp_path / "missing"
    missing.mkdir()
    assert model_safety_status(missing)["individualized_predictions_allowed"] is False

    bundle = tmp_path / "tampered"
    _write_dummy_bundle(bundle, source_type="unverified_external_data")
    (bundle / "stress_risk.joblib").write_bytes(b"changed after provenance was recorded")
    status = model_safety_status(bundle)
    assert status["status"] == "provenance_unverified"
    assert status["individualized_predictions_allowed"] is False
    assert status["model_bundle"] is None
    assert status["manifest_sha256"] is None
    monkeypatch.setattr("ml.predict.joblib.load", lambda *_: (_ for _ in ()).throw(AssertionError("unsafe unpickle")))
    try:
        load_models(bundle)
    except ModelProvenanceError:
        pass
    else:
        raise AssertionError("Unverified model artifacts must not be loaded")


def test_external_data_requires_explicit_governance_approval(tmp_path: Path) -> None:
    import json

    bundle = tmp_path / "approved"
    manifest = _write_dummy_bundle(bundle, source_type="consented_real_data")
    manifest["training_data"]["label_source"] = "qualified_human_review"
    manifest["use_restriction"] = "approved_individual_support"
    manifest["individualized_predictions_allowed"] = True
    manifest["governance_approval"] = {
        "approved_for_individualized_use": True,
        "review_id": "TEST-ONLY",
        "reviewed_by": "test fixture",
        "reviewed_at": "2026-01-01T00:00:00Z",
    }
    (bundle / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert model_safety_status(bundle)["individualized_predictions_allowed"] is True
