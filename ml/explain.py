"""SHAP-based explanations for saved wellbeing models."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap

FEATURE_LABELS = {
    "phq9_total": "PHQ-9 symptom score",
    "gad7_total": "GAD-7 anxiety score",
    "sleep_hours": "sleep hours",
    "social_activity_per_week": "weekly social activity",
    "attendance_percentage": "attendance percentage",
    "gpa_trend": "GPA trend",
    "stress_level": "self-reported stress level",
    "year_of_study": "year of study",
}


def top_shap_factors(
    artifact: dict[str, Any],
    student: dict[str, Any],
    limit: int = 5,
    class_index: int | None = None,
) -> list[dict[str, Any]]:
    """Return top feature contributions in plain language for one student."""
    feature_names: list[str] = artifact["feature_names"]
    frame = pd.DataFrame([student], columns=feature_names)
    pipeline = artifact["pipeline"]
    transformed = pipeline.named_steps["preprocessor"].transform(frame)
    estimator = pipeline.named_steps["model"]
    if hasattr(transformed, "toarray"):
        transformed = transformed.toarray()
    if estimator.__class__.__name__ in {"RandomForestClassifier", "XGBClassifier"}:
        explainer = shap.TreeExplainer(estimator)
    else:
        # Zero is the neutral point after standard scaling, avoiding a
        # single-row background that would make every contribution zero.
        explainer = shap.LinearExplainer(estimator, np.zeros((1, transformed.shape[1])))
    values = explainer.shap_values(transformed)
    if isinstance(values, list):
        values = values[class_index if class_index is not None else -1]
    values = np.asarray(values)
    if values.ndim == 3:
        values = values[0, :, class_index if class_index is not None else -1]
    elif values.ndim == 2:
        values = values[0]
    names = pipeline.named_steps["preprocessor"].get_feature_names_out()
    ranked = sorted(zip(names, values), key=lambda item: abs(float(item[1])), reverse=True)
    factors = []
    for name, value in ranked[:limit]:
        original_name = name.split("__", 1)[-1]
        factors.append(
            {
                "feature": original_name,
                "label": FEATURE_LABELS.get(original_name, original_name.replace("_", " ")),
                "contribution": round(float(value), 4),
                "direction": "increases risk" if value > 0 else "reduces risk",
                "explanation": (
                    "This feature is associated with the model's estimate for this "
                    "check-in; it does not establish causation."
                ),
            }
        )
    return factors
