"""Fail-closed provenance and governance checks for model artifacts.

Model files are executable pickle data. Never load them until the sidecar
provenance manifest and every artifact digest have been verified.
"""

from __future__ import annotations

import hashlib
import base64
import binascii
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

TARGETS = ("stress_risk", "anxiety_risk", "depression_risk")

MANIFEST_NAME = "provenance.json"
SCHEMA_VERSION = 1
SIGNATURE_ALGORITHM = "Ed25519"
APPROVED_INTENDED_USE = "individualized_student_wellbeing_support"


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


def governance_signature_payload(manifest: dict[str, Any]) -> bytes:
    """Canonical bytes signed by an independent governance approver."""
    payload = {
        "schema_version": manifest.get("schema_version"),
        "model_bundle": manifest.get("model_bundle"),
        "training_data": manifest.get("training_data"),
        "artifacts_sha256": manifest.get("artifacts_sha256"),
        "use_restriction": manifest.get("use_restriction"),
        "individualized_predictions_allowed": manifest.get("individualized_predictions_allowed"),
        "governance_approval": manifest.get("governance_approval"),
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _verify_governance_signature(
    manifest: dict[str, Any], model_dir: Path, public_key_path: Path | str | None
) -> bool:
    """Verify the attestation with a configured key outside the model bundle."""
    if not public_key_path:
        return False
    try:
        bundle_path = model_dir.resolve()
        key_path = Path(public_key_path).expanduser().resolve(strict=True)
        if key_path == bundle_path or bundle_path in key_path.parents:
            return False
        public_key = serialization.load_pem_public_key(key_path.read_bytes())
        if not isinstance(public_key, Ed25519PublicKey):
            return False
        signature_info = manifest.get("governance_signature")
        if not isinstance(signature_info, dict) or signature_info.get("algorithm") != SIGNATURE_ALGORITHM:
            return False
        signature = base64.b64decode(signature_info.get("signature_b64", ""), validate=True)
        public_key.verify(signature, governance_signature_payload(manifest))
        return True
    except (OSError, ValueError, TypeError, binascii.Error, InvalidSignature, UnsupportedAlgorithm):
        return False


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


def _manifest_status(model_dir: Path, public_key_path: Path | str | None) -> dict[str, Any]:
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
        if not isinstance(manifest, dict):
            raise ValueError("Provenance manifest must be a JSON object")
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
            and type(training.get("row_count")) is int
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
            and isinstance(approval.get("review_id"), str)
            and bool(approval.get("review_id").strip())
            and isinstance(approval.get("approval_record_id"), str)
            and bool(approval.get("approval_record_id").strip())
            and isinstance(approval.get("reviewed_by"), str)
            and bool(approval.get("reviewed_by").strip())
            and isinstance(approval.get("reviewed_at"), str)
            and approval.get("intended_use") == APPROVED_INTENDED_USE
        )
        if source_approved and approval_complete and _verify_governance_signature(manifest, model_dir, public_key_path):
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


def model_safety_status(
    model_dir: Path, public_key_path: Path | str | None = None
) -> dict[str, Any]:
    """Return safe UI/API status; any unverifiable state is unavailable."""
    return _manifest_status(Path(model_dir), public_key_path)


def require_individualized_prediction_approval(
    model_dir: Path, public_key_path: Path | str | None = None
) -> None:
    status = model_safety_status(model_dir, public_key_path)
    if not status["individualized_predictions_allowed"]:
        raise ModelProvenanceError(status["status"])
