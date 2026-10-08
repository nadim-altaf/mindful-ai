"""Explainable wellbeing risk model.

This prototype trains on synthetic examples only. The feature contract and
model interface are ready for replacement with institution-approved data.
"""

from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

FEATURE_NAMES = ("mood", "stress", "sleep", "connection", "habits")
TRAINING_FEATURES = np.array(
    [
        [5, 0, 0, 0, 4], [4, 0, 1, 0, 3], [5, 1, 0, 1, 4],
        [4, 1, 1, 1, 2], [3, 1, 1, 0, 3], [4, 0, 0, 1, 2],
        [3, 1, 2, 1, 2], [2, 2, 1, 2, 2], [3, 2, 2, 2, 1],
        [2, 2, 2, 1, 1], [2, 3, 2, 2, 0], [1, 3, 3, 3, 0],
        [2, 3, 3, 2, 1], [1, 2, 3, 3, 0], [3, 2, 3, 2, 1],
        [4, 2, 1, 2, 3], [3, 2, 1, 2, 2], [2, 1, 2, 1, 2],
        [3, 3, 2, 2, 2], [4, 1, 2, 1, 3], [2, 2, 3, 3, 1],
        [5, 1, 1, 0, 4], [1, 3, 3, 2, 0], [3, 1, 0, 2, 3],
    ],
    dtype=float,
)
TRAINING_LABELS = np.array(
    [0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 1, 0, 1, 0, 1, 0],
    dtype=int,
)


@dataclass(frozen=True)
class Prediction:
    wellbeing_score: int
    risk_probability: float
    confidence: int
    contributions: dict[str, float]


def build_model() -> Pipeline:
    model = Pipeline(
        [("scaler", StandardScaler()), ("classifier", LogisticRegression(random_state=42))]
    )
    model.fit(TRAINING_FEATURES, TRAINING_LABELS)
    return model


MODEL = build_model()


def predict(features: list[int]) -> Prediction:
    values = np.asarray(features, dtype=float).reshape(1, -1)
    risk_probability = float(MODEL.predict_proba(values)[0, 1])
    classifier = MODEL.named_steps["classifier"]
    scaled = MODEL.named_steps["scaler"].transform(values)[0]
    contributions = {
        name: round(float(weight * value), 4)
        for name, weight, value in zip(FEATURE_NAMES, classifier.coef_[0], scaled)
    }
    return Prediction(
        wellbeing_score=round((1 - risk_probability) * 100),
        risk_probability=round(risk_probability, 4),
        confidence=round(max(risk_probability, 1 - risk_probability) * 100),
        contributions=contributions,
    )
