"""Tests for the FastAPI viewer over diff artifacts."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import create_app
from mcp_drift_guard.artifact import write_artifact
from mcp_drift_guard.diff import ADDITIVE, Change, DiffResult


def _artifact(root: Path, digest: str) -> dict:
    result = DiffResult(
        digest,
        "b" * 64,
        (Change("tool_added", ADDITIVE, "new_tool", "", "tool added"),),
    )
    path = write_artifact(result, ("python", "server.py"), root)
    return json.loads(path.read_text(encoding="utf-8"))


def test_list_diffs(tmp_path):
    artifacts = [_artifact(tmp_path, "a" * 64), _artifact(tmp_path, "c" * 64)]

    with TestClient(create_app(tmp_path)) as client:
        response = client.get("/api/diffs")

    assert response.status_code == 200
    assert response.json() == {
        "items": sorted(artifacts, key=lambda item: item["run_id"])
    }


def test_get_diff_by_id(tmp_path):
    artifact = _artifact(tmp_path, "a" * 64)

    with TestClient(create_app(tmp_path)) as client:
        response = client.get(f"/api/diffs/{artifact['run_id']}")

    assert response.status_code == 200
    assert response.json() == artifact


def test_missing_id_returns_404(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        response = client.get("/api/diffs/missing")

    assert response.status_code == 404


def test_malformed_artifact_is_skipped(tmp_path):
    artifact = _artifact(tmp_path, "a" * 64)
    (tmp_path / "malformed.json").write_text(
        json.dumps({"created_at": "2026-01-01T00:00:00Z"}), encoding="utf-8"
    )

    with TestClient(create_app(tmp_path)) as client:
        response = client.get("/api/diffs")

    assert response.json() == {"items": [artifact]}


def test_index_html_served_when_present(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<h1>viewer</h1>", encoding="utf-8")
    monkeypatch.setattr("api.main.WEB_DIST", dist)

    with TestClient(create_app(tmp_path)) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "<h1>viewer</h1>" in response.text
