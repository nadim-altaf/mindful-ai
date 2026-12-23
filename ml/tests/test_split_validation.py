import pandas as pd
import pytest

from ml.split_validation import (
    OBSERVED, PARTICIPANT, participant_split, synthetic_evaluation_fixture, temporal_split,
)


def test_grouped_split_is_disjoint_and_reproducible():
    data = synthetic_evaluation_fixture(participants=40, observations=3, seed=7)
    train, test = participant_split(data, seed=19)
    again_train, again_test = participant_split(data, seed=19)
    assert train.tolist() == again_train.tolist()
    assert test.tolist() == again_test.tolist()
    assert set(data.iloc[train][PARTICIPANT]).isdisjoint(data.iloc[test][PARTICIPANT])
    assert len(train) + len(test) == len(data)


def test_temporal_split_orders_all_observations_and_keeps_ties_together():
    data = synthetic_evaluation_fixture(participants=40, observations=3)
    data = data.iloc[::-1].reset_index(drop=True)
    train, test = temporal_split(data, test_fraction=0.3)
    times = pd.to_datetime(data[OBSERVED], utc=True)
    assert times.iloc[train].max() < times.iloc[test].min()
    assert len(train) + len(test) == len(data)
    assert temporal_split(data, test_fraction=0.3)[1].tolist() == test.tolist()


@pytest.mark.parametrize("ids", [None, [None, "b"], ["", "b"], [" a", "b"], ["a", "a"], [1, 2]])
def test_grouped_split_rejects_invalid_ids(ids):
    data = pd.DataFrame({PARTICIPANT: ids}) if ids is not None else pd.DataFrame({"value": [1, 2]})
    with pytest.raises(ValueError):
        participant_split(data)


@pytest.mark.parametrize("times", [
    None, [None, "2025-01-02T00:00:00+00:00"], ["bad", "2025-01-02T00:00:00+00:00"],
    ["2025-01-01", "2025-01-02"], ["2025-01-01T00:00:00+00:00"] * 2, [1, 2],
])
def test_temporal_split_rejects_invalid_or_insufficient_times(times):
    data = pd.DataFrame({OBSERVED: times}) if times is not None else pd.DataFrame({"value": [1, 2]})
    with pytest.raises(ValueError):
        temporal_split(data)


def test_temporal_split_normalizes_timezones():
    data = pd.DataFrame({OBSERVED: ["2025-01-01T02:00:00+02:00", "2025-01-01T01:00:00+00:00"]})
    train, test = temporal_split(data)
    assert train.tolist() == [0]
    assert test.tolist() == [1]
