"""Aggregate research diagnostics for synthetic held-out predictions."""

from __future__ import annotations

import numpy as np
from .generate_synthetic_data import TARGET_COLUMNS


def _probabilities(labels, probabilities, classes):
    p = np.asarray(probabilities, dtype=float)
    y = np.asarray(labels)
    classes = list(classes)
    if (p.ndim != 2 or y.ndim != 1 or p.shape != (len(y), len(classes))
            or len(classes) < 2 or len(set(classes)) != len(classes)
            or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any()
            or not np.allclose(p.sum(axis=1), 1, atol=1e-6, rtol=0)):
        raise ValueError("Invalid probability matrix")
    lookup = {label: i for i, label in enumerate(classes)}
    try:
        indices = np.array([lookup[label] for label in y], dtype=int)
    except (KeyError, TypeError) as exc:
        raise ValueError("Unknown outcome class") from exc
    return indices, p


def calibration_summary(labels, probabilities, classes, *, min_samples=30):
    """Multiclass summed Brier score and top-label ECE with ten equal-width bins."""
    y, p = _probabilities(labels, probabilities, classes)
    if min_samples < 1:
        raise ValueError("Minimum sample count must be positive")
    if len(y) < min_samples:
        return {"status": "insufficient_samples", "count": len(y)}
    one_hot = np.eye(p.shape[1])[y]
    confidence = p.max(axis=1)
    correct = p.argmax(axis=1) == y
    bins = np.minimum((confidence * 10).astype(int), 9)
    ece = sum(float(np.mean(bins == i) * abs(correct[bins == i].mean() - confidence[bins == i].mean()))
              for i in range(10) if np.any(bins == i))
    return {"status": "available", "count": len(y),
            "brier_sum": float(np.mean(np.sum((p - one_hot) ** 2, axis=1))),
            "top_label_ece": float(ece), "bins": 10}


def uncertainty_summary(labels, probabilities, classes):
    """Mean normalized predictive entropy, a descriptive distribution measure."""
    y, p = _probabilities(labels, probabilities, classes)
    if not len(y):
        return {"status": "insufficient_samples", "count": 0}
    logp = np.zeros_like(p)
    np.log(p, out=logp, where=p > 0)
    entropy = -np.sum(p * logp, axis=1) / np.log(p.shape[1])
    return {"status": "available", "count": len(y), "mean_normalized_entropy": float(entropy.mean())}


def subgroup_summary(labels, probabilities, classes, groups, *, min_samples=30):
    """Report accuracy and summed Brier for sufficiently sized groups only."""
    y, p = _probabilities(labels, probabilities, classes)
    if min_samples < 1:
        raise ValueError("Minimum sample count must be positive")
    if groups is None:
        return {"status": "missing_groups", "groups": {}}
    groups = list(groups)
    if len(groups) != len(y):
        raise ValueError("Group count must match outcomes")
    valid = [isinstance(g, str) and bool(g.strip()) for g in groups]
    if not all(valid):
        return {"status": "missing_groups", "groups": {}}
    values = np.array(groups)
    result = {}
    for group in sorted(set(groups)):
        mask = values == group
        count = int(mask.sum())
        if count < min_samples:
            result[group] = {"status": "insufficient_samples", "count": count}
        else:
            one_hot = np.eye(p.shape[1])[y[mask]]
            result[group] = {"status": "available", "count": count,
                             "accuracy": float(np.mean(p[mask].argmax(axis=1) == y[mask])),
                             "brier_sum": float(np.mean(np.sum((p[mask] - one_hot) ** 2, axis=1)))}
    return {"status": "available" if result else "missing_groups", "groups": result}


def synthetic_diagnostics(labels, probabilities, classes, features):
    """Only report predefined synthetic categories, never arbitrary group labels."""
    groups = {}
    for column, allowed in {
        "year_of_study": {1, 2, 3, 4},
        "department_group": {"engineering", "science", "humanities", "management"},
    }.items():
        if column not in features or not all(value in allowed for value in features[column]):
            groups[column] = {"status": "missing_groups", "groups": {}}
            continue
        groups[column] = subgroup_summary(labels, probabilities, classes, [str(v) for v in features[column]])
    return {"calibration": calibration_summary(labels, probabilities, classes),
            "uncertainty": uncertainty_summary(labels, probabilities, classes),
            "subgroups": groups, "split": "row_based_independence_unverified"}


def validate_diagnostics(diagnostics):
    """Reject unexpected fields or free text before persisting aggregate diagnostics."""
    def validate_summary(value, schemas):
        if not isinstance(value, dict) or value.get("status") not in schemas:
            raise ValueError("Invalid diagnostics summary")
        fields = schemas[value["status"]]
        if set(value) != {"status", *fields}:
            raise ValueError("Invalid diagnostics fields")
        for field in fields:
            number = value[field]
            if type(number) not in (int, float) or not np.isfinite(number) or number < 0:
                raise ValueError("Invalid diagnostics metric")

    if not isinstance(diagnostics, dict) or set(diagnostics) != set(TARGET_COLUMNS):
        raise ValueError("Invalid diagnostics targets")
    for target in TARGET_COLUMNS:
        item = diagnostics[target]
        if not isinstance(item, dict) or set(item) != {"calibration", "uncertainty", "subgroups", "split"}:
            raise ValueError("Invalid diagnostics structure")
        if item["split"] != "row_based_independence_unverified":
            raise ValueError("Invalid diagnostics split")
        validate_summary(item["calibration"], {"available": ("count", "brier_sum", "top_label_ece", "bins"),
                                              "insufficient_samples": ("count",)})
        validate_summary(item["uncertainty"], {"available": ("count", "mean_normalized_entropy"),
                                              "insufficient_samples": ("count",)})
        groups = item["subgroups"]
        allowed = {"year_of_study": {"1", "2", "3", "4"},
                   "department_group": {"engineering", "science", "humanities", "management"}}
        if not isinstance(groups, dict) or set(groups) != set(allowed):
            raise ValueError("Invalid subgroup structure")
        for column, summary in groups.items():
            if (not isinstance(summary, dict) or set(summary) != {"status", "groups"}
                    or summary["status"] not in ("available", "missing_groups")
                    or not isinstance(summary["groups"], dict) or not set(summary["groups"]) <= allowed[column]):
                raise ValueError("Invalid subgroup fields")
            for group in summary["groups"].values():
                validate_summary(group, {"available": ("count", "accuracy", "brier_sum"),
                                         "insufficient_samples": ("count",)})
