"""Fail-closed provenance and governance checks for model artifacts.

Model files are executable pickle data. Never load them until the sidecar
provenance manifest and every artifact digest have been verified.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

TARGETS = ("stress_risk", "anxiety_risk", "depression_risk")

MANIFEST_NAME = "provenance.json"
SCHEMA_VERSION = 1


class ModelProvenanceError(RuntimeError):
    """Raised when model provenance is missing, invalid, or not approved."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dataset_sha256(data: Any) -> str:
    """Hash normalized training data without putting records in the manifest."""
    return hashlib.sha256(data.to_csv(index=False, lineterminator="\n").encode("utf-8")).hexdigest()


def write_provenance(
    artifact_dir: Path,
    data: Any,
    *,
    source_type: str,
    label_source: str,
) -> dict[str, Any]:
    """Write non-identifying training lineage after all target artifacts exist."""
    artifacts = {
        f"{target}.joblib": sha256_file(artifact_dir / f"{target}.joblib")
        for target in TARGETS
    }
    synthetic = source_type == "synthetic_generated" and label_source == "rule_derived"
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "model_bundle": "model_v1",
        "training_data": {
            "source_type": source_type,
            "label_source": label_source,
            "row_count": int(len(data)),
            "sha256": dataset_sha256(data),
            "records_embedded": False,
        },
        "use_restriction": "research_demo_only" if synthetic else "unverified_provenance",
        "individualized_predictions_allowed": False,
        "governance_approval": None,
        "artifacts_sha256": artifacts,
    }
    (artifact_dir / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def _manifest_status(model_dir: Path) -> dict[str, Any]:
    path = model_dir / MANIFEST_NAME
    if not path.is_file():
        return {
            "status": "provenance_unverified",
            "individualized_predictions_allowed": False,
            "model_bundle": None,
            "manifest_sha256": None,
        }
    try:
        manifest_bytes = path.read_bytes()
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
        if manifest.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Unsupported provenance schema")
        model_bundle = manifest.get("model_bundle")
        if not isinstance(model_bundle, str) or not model_bundle:
            raise ValueError("Model bundle identity is missing")
        training = manifest.get("training_data")
        if not isinstance(training, dict) or not training.get("source_type") or not training.get("label_source"):
            raise ValueError("Training lineage is incomplete")
        artifact_hashes = manifest.get("artifacts_sha256")
        if not isinstance(artifact_hashes, dict):
            raise ValueError("Artifact hashes are missing")
        for target in TARGETS:
            name = f"{target}.joblib"
            artifact = model_dir / name
            expected = artifact_hashes.get(name)
            if not artifact.is_file() or not isinstance(expected, str) or sha256_file(artifact) != expected:
                raise ValueError("Artifact integrity check failed")

        approval = manifest.get("governance_approval")
        source_approved = (
            training.get("source_type") == "consented_real_data"
            and training.get("label_source") == "qualified_human_review"
            and isinstance(training.get("row_count"), int)
            and training["row_count"] > 0
            and isinstance(training.get("sha256"), str)
            and len(training["sha256"]) == 64
            and all(character in "0123456789abcdef" for character in training["sha256"].lower())
            and training.get("records_embedded") is False
            and manifest.get("use_restriction") == "approved_individual_support"
            and manifest.get("individualized_predictions_allowed") is True
        )
        approval_complete = (
            isinstance(approval, dict)
            and approval.get("approved_for_individualized_use") is True
            and bool(approval.get("review_id"))
            and bool(approval.get("reviewed_by"))
            and isinstance(approval.get("reviewed_at"), str)
        )
        if source_approved and approval_complete:
            reviewed_at = datetime.fromisoformat(approval["reviewed_at"].replace("Z", "+00:00"))
            if reviewed_at.tzinfo is None:
                raise ValueError("Governance approval timestamp must include a timezone")
            return {
                "status": "approved_individual_support",
                "individualized_predictions_allowed": True,
                "model_bundle": model_bundle,
                "manifest_sha256": manifest_sha256,
            }

        if training.get("source_type") == "synthetic_generated" or manifest.get("use_restriction") == "research_demo_only":
            return {
                "status": "research_demo_only",
                "individualized_predictions_allowed": False,
                "model_bundle": model_bundle,
                "manifest_sha256": manifest_sha256,
            }
        return {
            "status": "provenance_unverified",
            "individualized_predictions_allowed": False,
            "model_bundle": model_bundle,
            "manifest_sha256": manifest_sha256,
        }
    except (OSError, ValueError, TypeError, json.JSONDecodeError, KeyError):
        return {
            "status": "provenance_unverified",
            "individualized_predictions_allowed": False,
            "model_bundle": None,
            "manifest_sha256": None,
        }


def model_safety_status(model_dir: Path) -> dict[str, Any]:
    """Return safe UI/API status; any unverifiable state is unavailable."""
    return _manifest_status(Path(model_dir))


def require_individualized_prediction_approval(model_dir: Path) -> None:
    status = model_safety_status(model_dir)
    if not status["individualized_predictions_allowed"]:
        raise ModelProvenanceError(status["status"])
