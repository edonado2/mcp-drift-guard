"""Tests for the command-line interface."""

import json

from click.testing import CliRunner

from mcp_drift_guard import Contract, ToolRecord, build_digest
from mcp_drift_guard.artifact import read_artifacts, write_artifact
from mcp_drift_guard.cli import cli
from mcp_drift_guard.diff import Change, DiffResult
from mcp_drift_guard.models import SCHEMA_VERSION


def _contract(*, tools, command=("python", "server.py")):
    tools = tuple(tools)
    return Contract(
        schema_version=SCHEMA_VERSION,
        server_command=list(command),
        protocol_version="2025-06-18",
        tools=tools,
        digest=build_digest(tools),
    )


def _tool(name="echo", *, required=(), description="Echo a message", pattern=None):
    schema = {"type": "object", "properties": {key: {"type": "string"} for key in (*required, "message")}}
    if required:
        schema["required"] = list(required)
    if pattern:
        schema["properties"]["message"]["pattern"] = pattern
    return ToolRecord(name=name, description=description, input_schema=schema)


def _write(path, contract):
    path.write_text(json.dumps(contract.to_dict()))
    return path


def test_check_writes_artifact_and_prints_markdown(tmp_path, monkeypatch):
    baseline = _write(tmp_path / "baseline.json", _contract(tools=[_tool()]))
    candidate = _contract(tools=[_tool(required=("query",))])
    calls = []

    def fake_snapshot(command):
        calls.append(tuple(command))
        return candidate

    monkeypatch.setattr("mcp_drift_guard.cli.snapshot_server", fake_snapshot)
    result = CliRunner().invoke(
        cli,
        [
            "check",
            "--baseline",
            str(baseline),
            "--save-dir",
            str(tmp_path / "diffs"),
            "--",
            "python",
            "server.py",
        ],
    )

    assert result.exit_code == 1, result.output
    assert "breaking" in result.output
    assert calls == [("python", "server.py")]
    artifacts = read_artifacts(tmp_path / "diffs")
    assert len(artifacts) == 1
    assert artifacts[0]["exit_code"] == 1
    assert artifacts[0]["candidate_digest"] == candidate.digest


def test_check_warn_only_exits_zero(tmp_path, monkeypatch):
    baseline = _write(tmp_path / "baseline.json", _contract(tools=[_tool()]))
    monkeypatch.setattr(
        "mcp_drift_guard.cli.snapshot_server",
        lambda command: _contract(tools=[_tool(required=("query",))]),
    )

    result = CliRunner().invoke(
        cli,
        [
            "check",
            "--baseline",
            str(baseline),
            "--save-dir",
            str(tmp_path / "diffs"),
            "--warn-only",
            "--",
            "python",
            "server.py",
        ],
    )

    assert result.exit_code == 0, result.output
    assert len(read_artifacts(tmp_path / "diffs")) == 1


def test_invalid_baseline_exits_two(tmp_path, monkeypatch):
    monkeypatch.setattr("mcp_drift_guard.cli.snapshot_server", lambda command: None)
    bad_value = tmp_path / "missing-fields.json"
    bad_value.write_text('{"schema_version": 1}')
    bad_type = tmp_path / "bad-type.json"
    bad_type.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "server_command": "python",
                "protocol_version": "2025-06-18",
                "tools": [],
                "digest": "x",
            }
        )
    )

    for path in (bad_value, bad_type, tmp_path / "does-not-exist.json"):
        result = CliRunner().invoke(
            cli,
            ["check", "--baseline", str(path), "--save-dir", str(tmp_path / "diffs"), "--", "python"],
        )
        assert result.exit_code == 2, result.output
        assert "baseline" in result.output


def test_diff_exit_codes(tmp_path):
    baseline = _contract(tools=[_tool()])
    base_path = _write(tmp_path / "baseline.json", baseline)
    same_path = _write(tmp_path / "same.json", baseline)
    breaking_path = _write(tmp_path / "breaking.json", _contract(tools=[_tool(required=("query",))]))
    additive_path = _write(
        tmp_path / "additive.json", _contract(tools=[_tool(), _tool(name="search")])
    )
    ambiguous_path = _write(
        tmp_path / "ambiguous.json", _contract(tools=[_tool(pattern="^a")])
    )
    ambiguous_base = _write(tmp_path / "ambiguous-base.json", _contract(tools=[_tool(pattern="^b")]))

    runner = CliRunner()
    for candidate, expected in (
        (same_path, 0),
        (breaking_path, 1),
        (additive_path, 0),
        (ambiguous_path, 0),
    ):
        result = runner.invoke(cli, ["diff", str(base_path), str(candidate)])
        assert result.exit_code == expected, result.output

    result = runner.invoke(cli, ["diff", str(ambiguous_base), str(ambiguous_path), "--format", "json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["changes"][0]["severity"] == "ambiguous"


def test_demo_exits_zero():
    result = CliRunner().invoke(cli, ["demo"])

    assert result.exit_code == 0, result.output
    assert "breaking" in result.output
    assert "echo" in result.output


def test_snapshot_writes_contract(tmp_path, monkeypatch):
    contract = _contract(tools=[_tool()])
    calls = []

    def fake_snapshot(command):
        calls.append(tuple(command))
        return contract

    monkeypatch.setattr("mcp_drift_guard.cli.snapshot_server", fake_snapshot)
    out = tmp_path / "nested" / "baseline.json"

    result = CliRunner().invoke(cli, ["snapshot", "--out", str(out), "--", "python", "server.py"])

    assert result.exit_code == 0, result.output
    assert calls == [("python", "server.py")]
    assert Contract.from_dict(json.loads(out.read_text())) == contract


def test_report_command_writes_html(tmp_path):
    result = DiffResult(
        baseline_digest="a" * 64,
        candidate_digest="b" * 64,
        changes=(Change("tool_removed", "breaking", "old_tool", "", "tool removed"),),
    )
    write_artifact(result, ("python", "server.py"), tmp_path / "diffs")
    out = tmp_path / "report.html"

    outcome = CliRunner().invoke(cli, ["report", "--diffs", str(tmp_path / "diffs"), "--out", str(out)])

    assert outcome.exit_code == 0, outcome.output
    document = out.read_text()
    assert "<style" in document
    assert "tool removed" in document


def test_check_writes_sarif_from_one_snapshot(tmp_path, monkeypatch):
    baseline = _write(tmp_path / "baseline.json", _contract(tools=[_tool()]))
    calls = []

    def fake_snapshot(command):
        calls.append(tuple(command))
        return _contract(tools=[_tool(required=("query",))])

    monkeypatch.setattr("mcp_drift_guard.cli.snapshot_server", fake_snapshot)
    summary = tmp_path / "summary.md"
    sarif = tmp_path / "results.sarif"

    outcome = CliRunner().invoke(
        cli,
        [
            "check",
            "--baseline",
            str(baseline),
            "--save-dir",
            str(tmp_path / "diffs"),
            "--format",
            "markdown",
            "--output",
            str(summary),
            "--sarif-output",
            str(sarif),
            "--",
            "python",
            "server.py",
        ],
    )

    assert outcome.exit_code == 1, outcome.output
    assert calls == [("python", "server.py")]
    assert summary.exists()
    document = json.loads(sarif.read_text())
    assert document["version"] == "2.1.0"
    results = document["runs"][0]["results"]
    assert len([entry for entry in results if entry["level"] == "error"]) == 1
