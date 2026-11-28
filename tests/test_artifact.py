"""Tests for stored diff artifacts."""

import json
from dataclasses import asdict

from mcp_drift_guard.artifact import load_artifact, read_artifacts, write_artifact
from mcp_drift_guard.diff import Change, DiffResult


def _result() -> DiffResult:
    return DiffResult(
        baseline_digest="a" * 64,
        candidate_digest="b" * 64,
        changes=(Change("tool_removed", "breaking", "old_tool", "", "tool removed"),),
    )


def test_write_artifact_round_trips_with_matching_run_id(tmp_path):
    result = _result()

    path = write_artifact(result, ["python", "server.py"], tmp_path)

    assert path.parent == tmp_path
    assert path.suffix == ".json"
    data = json.loads(path.read_text())
    assert data["run_id"] == path.stem
    assert data["server_command"] == ["python", "server.py"]
    assert data["baseline_digest"] == result.baseline_digest
    assert data["candidate_digest"] == result.candidate_digest
    assert data["changes"] == [asdict(result.changes[0])]
    assert data["exit_code"] == 1
    assert data["created_at"]


def test_read_artifacts_sorted_and_skips_malformed(tmp_path):
    for run_id in ("20260102-b", "20260101-a"):
        (tmp_path / f"{run_id}.json").write_text(json.dumps({"run_id": run_id, "exit_code": 0}))
    (tmp_path / "broken.json").write_text(json.dumps({"exit_code": 1}))
    (tmp_path / "not-json.json").write_text("{")

    items = read_artifacts(tmp_path)

    assert [item["run_id"] for item in items] == ["20260101-a", "20260102-b"]
    assert items[0]["exit_code"] == 0


def test_load_artifact_returns_saved_dict(tmp_path):
    result = _result()
    path = write_artifact(result, ("python",), tmp_path)

    assert load_artifact(path) == json.loads(path.read_text())
