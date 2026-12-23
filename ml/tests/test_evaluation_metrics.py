import numpy as np
import pytest

from ml.evaluation_metrics import calibration_summary, subgroup_summary, uncertainty_summary

CLASSES = ["a", "b"]


def test_calibration_and_entropy_known_values():
    probabilities = [[1, 0], [0.5, 0.5]]
    labels = ["a", "b"]
    result = calibration_summary(labels, probabilities, CLASSES, min_samples=2)
    assert result["brier_sum"] == pytest.approx(0.25)
    assert result["top_label_ece"] == pytest.approx(0.25)
    assert uncertainty_summary(labels, probabilities, CLASSES)["mean_normalized_entropy"] == pytest.approx(0.5)
    assert calibration_summary(labels, probabilities, CLASSES)["status"] == "insufficient_samples"


@pytest.mark.parametrize("probabilities", [
    [[0.1, 0.1]], [[-0.1, 1.1]], [[float("nan"), 0.5]], [[float("inf"), 0]], [[1]], [0.5, 0.5],
])
def test_invalid_probabilities_are_rejected(probabilities):
    with pytest.raises(ValueError):
        calibration_summary(["a"], probabilities, CLASSES)


def test_subgroup_metrics_and_insufficient_groups():
    labels = ["a", "b", "a"]
    probabilities = [[1, 0], [0.5, 0.5], [0, 1]]
    result = subgroup_summary(labels, probabilities, CLASSES, ["x", "x", "y"], min_samples=2)
    assert result["groups"]["x"]["accuracy"] == pytest.approx(0.5)
    assert result["groups"]["x"]["brier_sum"] == pytest.approx(0.25)
    assert result["groups"]["y"] == {"status": "insufficient_samples", "count": 1}
    assert subgroup_summary(labels, probabilities, CLASSES, ["x", None, "y"])["status"] == "missing_groups"


def test_empty_and_unknown_outcomes():
    assert uncertainty_summary([], np.empty((0, 2)), CLASSES)["status"] == "insufficient_samples"
    with pytest.raises(ValueError, match="Unknown outcome"):
        uncertainty_summary(["unknown"], [[1, 0]], CLASSES)
