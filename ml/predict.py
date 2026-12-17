"""Load trained wellbeing models and predict risk for one student."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from .explain import top_shap_factors
from .provenance import require_individualized_prediction_approval

TARGETS = ("stress_risk", "anxiety_risk", "depression_risk")


def load_models(
    model_dir: Path = Path("ml/artifacts"),
    public_key_path: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Verify governance and integrity before unpickling saved model files."""
    require_individualized_prediction_approval(model_dir, public_key_path)
    artifacts = {}
    for target in TARGETS:
        path = model_dir / f"{target}.joblib"
        if not path.exists():
            raise FileNotFoundError(f"Missing trained model: {path}")
        artifacts[target] = joblib.load(path)
    return artifacts


def predict_student(
    student: dict[str, Any],
    model_dir: Path = Path("ml/artifacts"),
    public_key_path: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Return risk level, confidence, and top SHAP factors for each target."""
    loaded = load_models(model_dir, public_key_path)
    return _predict_with_artifacts(student, loaded)


def _predict_with_artifacts(
    student: dict[str, Any], artifacts: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Pure inference helper for internal analysis and tests; not a trust boundary."""
    output: dict[str, dict[str, Any]] = {}
    for target in TARGETS:
        artifact = artifacts[target]
        frame = pd.DataFrame([student], columns=artifact["feature_names"])
        pipeline = artifact["pipeline"]
        probabilities = pipeline.predict_proba(frame)[0]
        index = int(np.argmax(probabilities))
        classes = artifact.get("classes", list(pipeline.classes_))
        if artifact.get("label_map"):
            classes = ["Low", "Moderate", "High"]
        output[target] = {
            "risk_level": str(classes[index]),
            "confidence": round(float(probabilities[index]), 4),
            "top_factors": top_shap_factors(artifact, student, class_index=index),
            "model": artifact["model_name"],
        }
    return output
