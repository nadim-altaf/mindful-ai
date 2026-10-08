"""Load trained wellbeing models and predict risk for one student."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from .explain import top_shap_factors

TARGETS = ("stress_risk", "anxiety_risk", "depression_risk")


def load_models(model_dir: Path = Path("ml/artifacts")) -> dict[str, dict[str, Any]]:
    """Load the saved artifact for each prediction target."""
    artifacts = {}
    for target in TARGETS:
        path = model_dir / f"{target}.joblib"
        if not path.exists():
            raise FileNotFoundError(f"Missing trained model: {path}")
        artifacts[target] = joblib.load(path)
    return artifacts


def predict_student(
    student: dict[str, Any],
    artifacts: dict[str, dict[str, Any]] | None = None,
    model_dir: Path = Path("ml/artifacts"),
) -> dict[str, dict[str, Any]]:
    """Return risk level, confidence, and top SHAP factors for each target."""
    loaded = artifacts or load_models(model_dir)
    output: dict[str, dict[str, Any]] = {}
    for target in TARGETS:
        artifact = loaded[target]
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
