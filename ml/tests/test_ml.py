from pathlib import Path

import pandas as pd

from ml.generate_synthetic_data import FEATURE_COLUMNS, generate_dataset
from ml.predict import predict_student
from ml.train import build_preprocessor, build_pipeline, make_models


def test_synthetic_data_has_expected_schema_and_labels() -> None:
    data = generate_dataset(120, seed=7)
    assert list(data.columns) == FEATURE_COLUMNS + ["stress_risk", "anxiety_risk", "depression_risk"]
    assert set(data["stress_risk"]) <= {"Low", "Moderate", "High"}
    assert len(data) == 120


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
    result = predict_student(student, {"stress_risk": artifact, "anxiety_risk": artifact, "depression_risk": artifact})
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
    result = predict_student(student, {"stress_risk": artifact, "anxiety_risk": artifact, "depression_risk": artifact})
    for target in result.values():
        assert 0 <= target["confidence"] <= 1
        for factor in target["top_factors"]:
            assert factor["feature"]
            assert factor["explanation"]
            assert "diagnos" not in factor["explanation"].lower()
            assert "caus" in factor["explanation"].lower()
