"""Generate a reproducible synthetic student wellbeing dataset.

Important: every row and label produced here is synthetic. The labels are
rule-derived research-demo targets, not clinical ground truth, and must not be
used to make decisions about real students.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

FEATURE_COLUMNS = [
    *[f"phq9_item_{index}" for index in range(1, 10)],
    "phq9_total",
    *[f"gad7_item_{index}" for index in range(1, 8)],
    "gad7_total",
    "sleep_hours",
    "sleep_regularity",
    "social_activity_per_week",
    "attendance_percentage",
    "gpa_trend",
    "stress_level",
    "year_of_study",
    "department_group",
]
TARGET_COLUMNS = ["stress_risk", "anxiety_risk", "depression_risk"]


def _risk_level(score: float, moderate: float, high: float, rng: np.random.Generator) -> str:
    """Map a score to a noisy Low/Moderate/High demo label."""
    noise = rng.normal(0, 1.1)
    adjusted = score + noise
    if adjusted >= high:
        return "High"
    if adjusted >= moderate:
        return "Moderate"
    return "Low"


def generate_dataset(n_students: int = 3000, seed: int = 42) -> pd.DataFrame:
    """Return synthetic student records with survey-derived risk labels."""
    if n_students < 30:
        raise ValueError("n_students must be at least 30 for stratified experiments.")
    rng = np.random.default_rng(seed)
    stress = np.clip(
        np.round(rng.normal(2.8, 1.15, n_students)), 1, 5
    ).astype(int)
    phq9 = np.clip(
        np.round(2.5 + stress * 2.1 + rng.normal(0, 3.6, n_students)), 0, 27
    ).astype(int)
    gad7 = np.clip(
        np.round(2.2 + stress * 1.8 + rng.normal(0, 3.1, n_students)), 0, 21
    ).astype(int)
    sleep = np.clip(rng.normal(7.0 - (stress - 1) * 0.35, 1.15, n_students), 3.0, 10.0)
    social = np.clip(np.round(rng.poisson(3.2 - stress * 0.25, n_students)), 0, 14).astype(int)
    attendance = np.clip(96 - stress * 4.0 + rng.normal(0, 7, n_students), 45, 100).round(2)
    gpa_trend = rng.choice(["improving", "stable", "declining"], n_students, p=[0.25, 0.5, 0.25])
    year = rng.integers(1, 5, n_students)
    department = rng.choice(["engineering", "science", "humanities", "management"], n_students)
    sleep_regularity = np.clip(rng.normal(3.5 - (stress - 1) * 0.3, 1.0, n_students), 1, 5).round(1)

    def split_items(total: np.ndarray, count: int, maximum: int) -> np.ndarray:
        raw = rng.random((n_students, count))
        values = np.floor(raw / raw.sum(axis=1, keepdims=True) * total[:, None]).astype(int)
        values = np.minimum(values, maximum)
        difference = total - values.sum(axis=1)
        for row_index, remainder in enumerate(difference):
            for item_index in range(abs(int(remainder))):
                column = item_index % count
                if remainder > 0 and values[row_index, column] < maximum:
                    values[row_index, column] += 1
                elif remainder < 0 and values[row_index, column] > 0:
                    values[row_index, column] -= 1
        return values

    phq_items = split_items(phq9, 9, 3)
    gad_items = split_items(gad7, 7, 3)

    depression_score = phq9
    anxiety_score = gad7
    stress_score = stress * 3 + (8 - sleep) * 0.8 + (70 - attendance) * 0.06
    data = pd.DataFrame(
        {
            **{f"phq9_item_{index + 1}": phq_items[:, index] for index in range(9)},
            "phq9_total": phq9,
            **{f"gad7_item_{index + 1}": gad_items[:, index] for index in range(7)},
            "gad7_total": gad7,
            "sleep_hours": sleep.round(1),
            "sleep_regularity": sleep_regularity,
            "social_activity_per_week": social,
            "attendance_percentage": attendance,
            "gpa_trend": gpa_trend,
            "stress_level": stress,
            "year_of_study": year,
            "department_group": department,
            "stress_risk": [_risk_level(v, 8, 12, rng) for v in stress_score],
            "anxiety_risk": [_risk_level(v, 5, 10, rng) for v in anxiety_score],
            "depression_risk": [_risk_level(v, 5, 10, rng) for v in depression_score],
        }
    )
    return data[FEATURE_COLUMNS + TARGET_COLUMNS]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic wellbeing data.")
    parser.add_argument("--output", type=Path, default=Path("data/processed/synthetic_students.csv"))
    parser.add_argument("--rows", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    generate_dataset(args.rows, args.seed).to_csv(args.output, index=False)
    print(f"Wrote {args.rows} synthetic records to {args.output}")


if __name__ == "__main__":
    main()
