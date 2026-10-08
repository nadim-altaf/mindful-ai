from pathlib import Path

from ml.generate_synthetic_data import generate_dataset


def test_synthetic_dataset_contains_item_and_subgroup_features():
    data = generate_dataset(60, seed=11)
    assert "phq9_item_9" in data
    assert "gad7_item_7" in data
    assert "department_group" in data
    assert data["department_group"].nunique() > 1
