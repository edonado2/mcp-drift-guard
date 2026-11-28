"""FastAPI viewer over the canonical diff artifacts."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from mcp_drift_guard.artifact import read_artifacts

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


def create_app(root: Path) -> FastAPI:
    """Serve artifacts from ``root``, plus the built viewer when it exists."""
    app = FastAPI()

    @app.get("/api/diffs")
    def list_diffs() -> dict:
        return {"items": read_artifacts(root)}

    @app.get("/api/diffs/{run_id}")
    def get_diff(run_id: str) -> dict:
        for artifact in read_artifacts(root):
            if artifact["run_id"] == run_id:
                return artifact
        raise HTTPException(status_code=404, detail="diff not found")

    if (WEB_DIST / "index.html").is_file():
        app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")

    return app
