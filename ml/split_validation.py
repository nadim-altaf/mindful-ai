"""Opt-in split checks for synthetic evaluation; never infer missing identities."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from .generate_synthetic_data import generate_dataset

PARTICIPANT = "participant_id"
OBSERVED = "observed_at"


def synthetic_evaluation_fixture(participants: int = 60, observations: int = 3, seed: int = 42) -> pd.DataFrame:
    """Generate fictional repeated observations with explicitly synthetic metadata."""
    if type(participants) is not int or participants < 30 or type(observations) is not int or observations < 1:
        raise ValueError("At least 30 synthetic participants and one observation are required")
    data = generate_dataset(participants * observations, seed)
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    data[PARTICIPANT] = [f"synthetic-{i % participants}" for i in range(len(data))]
    data[OBSERVED] = [
        (start + timedelta(days=i // participants, minutes=i % participants)).isoformat()
        for i in range(len(data))
    ]
    return data


def _groups(data: pd.DataFrame) -> np.ndarray:
    if not data.columns.is_unique or PARTICIPANT not in data:
        raise ValueError("Participant IDs are required")
    ids = data[PARTICIPANT]
    if not all(isinstance(value, str) and value.strip() and value == value.strip() for value in ids):
        raise ValueError("Participant IDs must be nonempty, trimmed strings")
    if ids.nunique() < 2:
        raise ValueError("At least two distinct participants are required")
    return ids.to_numpy()


def _fraction(test_fraction: float) -> None:
    if type(test_fraction) not in (int, float) or not 0 < test_fraction < 1:
        raise ValueError("Test fraction must be between zero and one")


def participant_split(data: pd.DataFrame, *, seed: int = 42, test_fraction: float = 0.2) -> tuple[np.ndarray, np.ndarray]:
    """Return positional indices with disjoint participants."""
    _fraction(test_fraction)
    groups = _groups(data)
    return next(GroupShuffleSplit(n_splits=1, test_size=test_fraction, random_state=seed).split(data, groups=groups))


def temporal_split(data: pd.DataFrame, *, test_fraction: float = 0.2) -> tuple[np.ndarray, np.ndarray]:
    """Hold out the latest times; this mode does not guarantee participant separation."""
    _fraction(test_fraction)
    if not data.columns.is_unique or OBSERVED not in data:
        raise ValueError("Observation timestamps are required")

    def parse(value: Any) -> datetime:
        if not isinstance(value, (str, datetime)):
            raise ValueError("Timestamps must be timezone-aware ISO timestamps")
        try:
            parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError("Timezone required")
            return parsed.astimezone(timezone.utc)
        except (ValueError, OverflowError) as exc:
            raise ValueError("Timestamps must be timezone-aware ISO timestamps") from exc

    times = [parse(value) for value in data[OBSERVED]]
    distinct = sorted(set(times))
    if len(distinct) < 2:
        raise ValueError("At least two distinct observation times are required")
    # Keep equal timestamps together. The fraction applies to distinct time points.
    n_test = min(len(distinct) - 1, max(1, int(np.ceil(len(distinct) * test_fraction))))
    cutoff = distinct[-n_test]
    test = np.array([i for i, time in enumerate(times) if time >= cutoff], dtype=int)
    train = np.array([i for i, time in enumerate(times) if time < cutoff], dtype=int)
    if not len(train) or not len(test):
        raise ValueError("Insufficient data for a time-ordered, participant-disjoint split")
    return train, test
