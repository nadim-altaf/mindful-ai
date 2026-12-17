import base64
import json
from pathlib import Path

import pandas as pd
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ml.generate_synthetic_data import FEATURE_COLUMNS, generate_dataset
from ml.predict import _predict_with_artifacts, load_models
from ml.provenance import (
    ModelProvenanceError,
    governance_signature_payload,
    model_safety_status,
    require_individualized_prediction_approval,
    write_provenance,
)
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


def _signed_approved_bundle(
    tmp_path: Path, source_type: str = "consented_real_data"
) -> tuple[Path, Path, dict]:
    bundle = tmp_path / "models"
    manifest = _write_dummy_bundle(bundle, source_type=source_type)
    manifest["training_data"]["label_source"] = (
        "rule_derived" if source_type == "synthetic_generated" else "qualified_human_review"
    )
    manifest["use_restriction"] = "approved_individual_support"
    manifest["individualized_predictions_allowed"] = True
    manifest["model_bundle"] = "approved_model_v2"
    manifest["governance_approval"] = {
        "approved_for_individualized_use": True,
        "review_id": "GOV-TEST-2026-001",
        "approval_record_id": "record-001",
        "reviewed_by": "Independent Governance Reviewer",
        "reviewed_at": "2026-01-01T00:00:00Z",
        "intended_use": "individualized_student_wellbeing_support",
    }
    private_key = Ed25519PrivateKey.generate()
    public_key_path = tmp_path / "trusted-keys" / "governance-ed25519.pem"
    public_key_path.parent.mkdir()
    public_key_path.write_bytes(private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ))
    manifest["governance_signature"] = {
        "algorithm": "Ed25519",
        "signature_b64": base64.b64encode(private_key.sign(governance_signature_payload(manifest))).decode("ascii"),
    }
    (bundle / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    return bundle, public_key_path, manifest


def test_external_data_requires_a_valid_trusted_governance_signature(tmp_path: Path) -> None:
    bundle, public_key_path, _ = _signed_approved_bundle(tmp_path)
    status = model_safety_status(bundle, public_key_path)
    assert status["status"] == "approved_individual_support"
    assert status["individualized_predictions_allowed"] is True
    assert status["model_bundle"] == "approved_model_v2"


def test_forged_json_approval_fields_without_signature_fail_closed(tmp_path: Path) -> None:
    bundle = tmp_path / "forged"
    manifest = _write_dummy_bundle(bundle, source_type="consented_real_data")
    manifest["training_data"]["label_source"] = "qualified_human_review"
    manifest["use_restriction"] = "approved_individual_support"
    manifest["individualized_predictions_allowed"] = True
    manifest["governance_approval"] = {
        "approved_for_individualized_use": True,
        "review_id": "FORGED",
        "approval_record_id": "forged-record",
        "reviewed_by": "Claimed Reviewer",
        "reviewed_at": "2026-01-01T00:00:00Z",
        "intended_use": "individualized_student_wellbeing_support",
    }
    (bundle / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    key_path = tmp_path / "missing-trust-anchor.pem"
    key_path.write_text("missing", encoding="utf-8")
    assert model_safety_status(bundle, key_path)["individualized_predictions_allowed"] is False


def test_invalid_signature_and_missing_trusted_key_fail_closed(tmp_path: Path) -> None:
    bundle, public_key_path, manifest = _signed_approved_bundle(tmp_path)
    assert model_safety_status(bundle)["individualized_predictions_allowed"] is False

    other_key = Ed25519PrivateKey.generate()
    manifest["governance_signature"]["signature_b64"] = base64.b64encode(
        other_key.sign(governance_signature_payload(manifest))
    ).decode("ascii")
    (bundle / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert model_safety_status(bundle, public_key_path)["individualized_predictions_allowed"] is False


def test_approval_signature_is_bound_to_model_version_and_artifact_hashes(tmp_path: Path) -> None:
    bundle, public_key_path, manifest = _signed_approved_bundle(tmp_path)
    manifest["model_bundle"] = "different_model_version"
    (bundle / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert model_safety_status(bundle, public_key_path)["individualized_predictions_allowed"] is False

    bundle, public_key_path, _ = _signed_approved_bundle(tmp_path / "altered")
    (bundle / "anxiety_risk.joblib").write_bytes(b"modified model artifact")
    assert model_safety_status(bundle, public_key_path)["individualized_predictions_allowed"] is False


def test_trusted_key_inside_model_artifact_directory_is_rejected(tmp_path: Path) -> None:
    bundle, _, manifest = _signed_approved_bundle(tmp_path)
    internal_key = bundle / "untrusted-public-key.pem"
    internal_key.write_text("not trusted", encoding="utf-8")
    assert model_safety_status(bundle, internal_key)["individualized_predictions_allowed"] is False


def test_valid_signature_cannot_approve_synthetic_or_unknown_provenance(tmp_path: Path) -> None:
    synthetic_bundle, synthetic_key, _ = _signed_approved_bundle(
        tmp_path / "synthetic", source_type="synthetic_generated"
    )
    synthetic_status = model_safety_status(synthetic_bundle, synthetic_key)
    assert synthetic_status["status"] == "research_demo_only"
    assert synthetic_status["individualized_predictions_allowed"] is False

    unknown_bundle, unknown_key, _ = _signed_approved_bundle(
        tmp_path / "unknown", source_type="unknown_legacy_source"
    )
    unknown_status = model_safety_status(unknown_bundle, unknown_key)
    assert unknown_status["status"] == "provenance_unverified"
    assert unknown_status["individualized_predictions_allowed"] is False


def test_loader_uses_verified_bytes_after_artifact_and_manifest_replacement(
    tmp_path: Path, monkeypatch
) -> None:
    from ml.predict import TARGETS, load_models

    bundle, public_key_path, _ = _signed_approved_bundle(tmp_path)
    original_artifacts = {
        target: (bundle / f"{target}.joblib").read_bytes() for target in TARGETS
    }
    calls: list[bytes] = []

    def replace_files_then_read(stream):
        if not calls:
            (bundle / "stress_risk.joblib").write_bytes(b"replacement after verification")
            (bundle / "provenance.json").write_text("{}", encoding="utf-8")
        contents = stream.read()
        calls.append(contents)
        return {"verified_bytes": contents}

    monkeypatch.setattr("ml.predict.joblib.load", replace_files_then_read)
    loaded = load_models(bundle, public_key_path)

    assert calls == [original_artifacts[target] for target in TARGETS]
    assert loaded["stress_risk"]["verified_bytes"] == original_artifacts["stress_risk"]


def test_all_artifacts_are_verified_before_any_unpickle(tmp_path: Path, monkeypatch) -> None:
    from ml.predict import load_models

    bundle, public_key_path, _ = _signed_approved_bundle(tmp_path)
    (bundle / "depression_risk.joblib").write_bytes(b"tampered after signing")
    unpickle_called = False

    def forbidden_load(_stream):
        nonlocal unpickle_called
        unpickle_called = True
        raise AssertionError("No artifact should be unpickled if any digest fails")

    monkeypatch.setattr("ml.predict.joblib.load", forbidden_load)
    try:
        load_models(bundle, public_key_path)
    except ModelProvenanceError:
        pass
    else:
        raise AssertionError("Altered artifacts must fail closed")
    assert unpickle_called is False
