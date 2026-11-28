"""Click commands for snapshotting, checking and reporting MCP contracts."""

from __future__ import annotations

import json
from pathlib import Path

import click

from .artifact import read_artifacts, write_artifact
from .demo import demo as demo_diff
from .diff import DiffResult, diff_contracts
from .models import Contract
from .snapshot import SnapshotError, snapshot_server

FORMATS = ("text", "markdown", "json", "sarif")
DEFAULT_BASELINE = ".mcp-drift-guard/baseline.json"
DEFAULT_DIFFS = ".mcp-drift-guard/diffs"


class InvalidInput(click.ClickException):
    """Bad user input; distinct from a failed gate or a failed server."""

    exit_code = 2


@click.group()
def cli() -> None:
    """Snapshot and diff MCP tool contracts."""


def _load_contract(path: Path, label: str) -> Contract:
    try:
        return Contract.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise InvalidInput(f"invalid {label} at {path}: {exc}") from exc


def _emit(result: DiffResult, format_: str, output: Path | None) -> None:
    """Write a diff summary to stdout or a file in the requested format."""
    if format_ == "json":
        rendered = json.dumps(result.to_dict(), indent=2, sort_keys=True)
    elif format_ == "text":
        lines = [f"baseline  {result.baseline_digest}", f"candidate {result.candidate_digest}"]
        for change in result.changes:
            location = f" {change.path}" if change.path else ""
            lines.append(f"{change.severity}: {change.kind} {change.tool}{location}: {change.detail}")
        if not result.changes:
            lines.append("no changes")
        rendered = "\n".join(lines)
    else:
        from mcp_drift_guard.report import render_markdown, render_sarif

        if format_ == "markdown":
            rendered = render_markdown(result)
        else:
            rendered = json.dumps(render_sarif(result), indent=2, sort_keys=True)
    if output is None:
        click.echo(rendered)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(rendered + "\n", encoding="utf-8")


def _snapshot(command: tuple[str, ...]) -> Contract:
    try:
        return snapshot_server(command)
    except SnapshotError as exc:
        raise click.ClickException(str(exc)) from exc


@cli.command()
@click.option(
    "--baseline",
    type=click.Path(path_type=Path),
    default=DEFAULT_BASELINE,
    show_default=True,
    help="Contract JSON to compare the live server against.",
)
@click.option(
    "--save-dir",
    type=click.Path(path_type=Path),
    default=DEFAULT_DIFFS,
    show_default=True,
    help="Directory for stored diff artifacts.",
)
@click.option(
    "--format",
    "format_",
    type=click.Choice(FORMATS),
    default="markdown",
    show_default=True,
)
@click.option("--output", type=click.Path(path_type=Path), default=None, help="Write summary to a file.")
@click.option(
    "--sarif-output",
    type=click.Path(path_type=Path),
    default=None,
    help="Write SARIF results from this same snapshot to a file.",
)
@click.option("--warn-only", is_flag=True, help="Exit zero even for breaking changes.")
@click.argument("command", nargs=-1, required=True)
def check(
    baseline: Path,
    save_dir: Path,
    format_: str,
    output: Path | None,
    sarif_output: Path | None,
    warn_only: bool,
    command: tuple[str, ...],
) -> None:
    """Snapshot a server, diff it against BASELINE and store one artifact."""
    baseline_contract = _load_contract(baseline, "baseline")
    result = diff_contracts(baseline_contract, _snapshot(command))
    write_artifact(result, command, save_dir)
    if sarif_output is not None:
        from mcp_drift_guard.report import render_sarif

        sarif_output.parent.mkdir(parents=True, exist_ok=True)
        sarif_output.write_text(
            json.dumps(render_sarif(result), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    _emit(result, format_, output)
    if result.exit_code and not warn_only:
        raise SystemExit(1)


@cli.command()
@click.argument("baseline", type=click.Path(path_type=Path))
@click.argument("candidate", type=click.Path(path_type=Path))
@click.option(
    "--format",
    "format_",
    type=click.Choice(FORMATS),
    default="markdown",
    show_default=True,
)
def diff(baseline: Path, candidate: Path, format_: str) -> None:
    """Classify the changes between two contract JSON files."""
    result = diff_contracts(_load_contract(baseline, "baseline"), _load_contract(candidate, "candidate"))
    _emit(result, format_, None)
    if result.exit_code:
        raise SystemExit(1)


@cli.command()
@click.option("--out", type=click.Path(path_type=Path), required=True, help="Contract JSON to write.")
@click.argument("command", nargs=-1, required=True)
def snapshot(out: Path, command: tuple[str, ...]) -> None:
    """Record a stdio MCP server's tool contract."""
    contract = _snapshot(command)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(contract.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


@cli.command()
def demo() -> None:
    """Diff the bundled example contracts; no server or key is needed."""
    from mcp_drift_guard.report import render_markdown

    click.echo(render_markdown(demo_diff()))


@cli.command()
@click.option(
    "--diffs",
    type=click.Path(path_type=Path),
    default=DEFAULT_DIFFS,
    show_default=True,
    help="Directory of stored diff artifacts.",
)
@click.option("--out", type=click.Path(path_type=Path), required=True, help="HTML file to write.")
def report(diffs: Path, out: Path) -> None:
    """Build a self-contained HTML report from stored artifacts."""
    from mcp_drift_guard.report import render_html

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(read_artifacts(diffs)), encoding="utf-8")
