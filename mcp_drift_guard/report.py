"""Canonical Markdown, SARIF and HTML renderers for contract diffs."""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from .diff import BREAKING, DiffResult


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_markdown(result: DiffResult) -> str:
    """Render a diff as a Markdown table."""
    lines = [
        "# MCP contract diff",
        "",
        f"- Baseline: `{result.baseline_digest}`",
        f"- Candidate: `{result.candidate_digest}`",
        "",
        "| Severity | Kind | Tool | Path | Detail |",
        "| --- | --- | --- | --- | --- |",
    ]
    if not result.changes:
        lines.append("| - | - | - | - | no changes |")
    for change in result.changes:
        row = (change.severity, change.kind, change.tool, change.path, change.detail)
        lines.append("| " + " | ".join(_cell(value) for value in row) + " |")
    return "\n".join(lines)


def render_sarif(result: DiffResult) -> dict:
    """Render a diff as a SARIF 2.1.0 document."""
    kinds = sorted({change.kind for change in result.changes})
    return {
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "mcp-drift-guard",
                        "rules": [
                            {"id": kind, "name": kind, "shortDescription": {"text": kind}}
                            for kind in kinds
                        ],
                    }
                },
                "results": [
                    {
                        "ruleId": change.kind,
                        "level": "error" if change.severity == BREAKING else "warning",
                        "message": {"text": change.detail},
                    }
                    for change in result.changes
                ],
            }
        ],
    }


def render_html(artifacts: Sequence[dict]) -> str:
    """Render stored diff artifacts as one self-contained HTML document."""
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>MCP contract reports</title>",
        "<style>",
        "body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 70rem; }",
        "table { border-collapse: collapse; width: 100%; }",
        "th, td { border: 1px solid #ccc; padding: .4rem .6rem; text-align: left; }",
        "code { white-space: pre-wrap; }",
        "</style>",
        "</head>",
        "<body>",
        "<h1>MCP contract reports</h1>",
    ]
    if not artifacts:
        lines.append("<p>No diff artifacts found.</p>")
    for artifact in artifacts:
        baseline = escape(str(artifact.get("baseline_digest", "")))
        candidate = escape(str(artifact.get("candidate_digest", "")))
        lines.extend(
            [
                "<section>",
                f"<h2>{escape(str(artifact.get('run_id', '')))}</h2>",
                f"<p>Baseline <code>{baseline}</code> &middot; Candidate <code>{candidate}</code></p>",
            ]
        )
        changes = artifact.get("changes", [])
        if not changes:
            lines.append("<p>No changes.</p>")
        else:
            lines.extend(
                [
                    "<table>",
                    (
                        "<thead><tr><th>Severity</th><th>Kind</th><th>Tool</th><th>Path</th>"
                        "<th>Detail</th></tr></thead>"
                    ),
                    "<tbody>",
                ]
            )
            for change in changes:
                cells = (
                    change.get("severity", ""),
                    change.get("kind", ""),
                    change.get("tool", ""),
                    change.get("path", ""),
                    change.get("detail", ""),
                )
                lines.append(
                    "<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in cells) + "</tr>"
                )
            lines.extend(["</tbody>", "</table>"])
        lines.append("</section>")
    lines.extend(["</body>", "</html>"])
    return "\n".join(lines)
