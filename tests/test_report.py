"""Tests for the canonical Markdown, SARIF and HTML report renderers."""

import json
from html import escape

from mcp_drift_guard.artifact import write_artifact
from mcp_drift_guard.diff import ADDITIVE, BREAKING, Change, DiffResult
from mcp_drift_guard.report import render_html, render_markdown, render_sarif


def _result() -> DiffResult:
    return DiffResult(
        baseline_digest="a" * 64,
        candidate_digest="b" * 64,
        changes=(
            Change("tool_removed", BREAKING, "old_tool", "", "tool removed"),
            Change(
                "required_added",
                BREAKING,
                "echo",
                "required.query",
                "required parameter 'query' added",
            ),
            Change("tool_added", ADDITIVE, "new_tool", "", "tool added"),
        ),
    )


def test_markdown_table_lists_changes():
    result = _result()

    markdown = render_markdown(result)

    assert result.baseline_digest in markdown
    assert result.candidate_digest in markdown
    assert "| Severity | Kind | Tool | Path | Detail |" in markdown
    for change in result.changes:
        assert change.kind in markdown
        assert change.detail in markdown

    piped = render_markdown(
        DiffResult("a", "b", (Change("type_changed", BREAKING, "echo", "type", "a | b"),))
    )
    assert "a \\| b" in piped


def test_sarif_and_markdown_on_breaking_exit():
    result = _result()
    assert result.exit_code == 1

    sarif = render_sarif(result)
    markdown = render_markdown(result)

    assert sarif["version"] == "2.1.0"
    run = sarif["runs"][0]
    rules = {rule["id"] for rule in run["tool"]["driver"]["rules"]}
    assert rules == {change.kind for change in result.changes}
    results = run["results"]
    breaking = [change for change in result.changes if change.severity == BREAKING]
    assert len([entry for entry in results if entry["level"] == "error"]) == len(breaking)
    for change in breaking:
        matches = [
            entry
            for entry in results
            if entry["ruleId"] == change.kind and entry["message"]["text"] == change.detail
        ]
        assert len(matches) == 1
        assert change.detail in markdown

    other = DiffResult("a", "b", tuple(reversed(result.changes)))
    assert {rule["id"] for rule in render_sarif(other)["runs"][0]["tool"]["driver"]["rules"]} == rules


def test_html_is_self_contained(tmp_path):
    result = _result()
    path = write_artifact(result, ("python", "server.py"), tmp_path)
    artifacts = [json.loads(path.read_text())]

    document = render_html(artifacts)

    assert document.startswith("<!DOCTYPE html>")
    assert document.count("<style") == 1
    assert document.count("</style>") == 1
    assert "<script src=" not in document
    assert "<link" not in document
    for change in result.changes:
        assert escape(change.detail) in document
        assert change.kind in document
