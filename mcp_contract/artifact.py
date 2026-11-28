"""Canonical diff artifacts written by ``check`` and read by reports and viewers."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from .diff import DiffResult


def write_artifact(result: DiffResult, server_command: Sequence[str], save_dir: Path) -> Path:
    """Store one diff result as a JSON artifact; return its path."""
    now = datetime.now(UTC)
    payload = result.to_dict()
    payload["server_command"] = list(server_command)
    payload["created_at"] = now.isoformat()
    stamp = now.strftime("%Y%m%dT%H%M%S%fZ")
    identity = json.dumps(payload, sort_keys=True).encode("utf-8")
    run_id = f"{stamp}-{hashlib.sha256(identity).hexdigest()[:8]}"
    payload["run_id"] = run_id

    save_dir.mkdir(parents=True, exist_ok=True)
    path = save_dir / f"{run_id}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def load_artifact(path: Path) -> dict:
    """Read a single artifact from disk."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"artifact must be a JSON object: {path}")
    return data


def read_artifacts(root: Path) -> list[dict]:
    """Read every valid artifact in ``root``, ordered by run id."""
    artifacts = []
    if not root.is_dir():
        return artifacts
    for path in root.glob("*.json"):
        try:
            data = load_artifact(path)
        except (OSError, UnicodeError, ValueError, TypeError):
            continue
        if "run_id" in data:
            artifacts.append(data)
    return sorted(artifacts, key=lambda item: item["run_id"])
