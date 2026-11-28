"""Tests for the composite action contract."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_action_contract():
    text = (ROOT / "action.yml").read_text(encoding="utf-8")
    lines = text.splitlines()

    for name in ("baseline:", "token:", "warn-only:"):
        assert name in text

    assert "summary-path:" in text
    assert "sarif-path:" in text
    assert text.count('uvx --from "$ACTION_PATH" mcp-drift-guard check \\') == 1
    assert "ACTION_PATH: ${{ github.action_path }}" in text
    assert "uses: astral-sh/setup-uv@v5" in text
    assert "--baseline \"$BASELINE\"" in text
    assert "--save-dir .mcp-drift-guard/diffs" in text
    assert "--format markdown" in text
    assert "--sarif-output .mcp-drift-guard/results.sarif" in text
    assert "default: .mcp-drift-guard/baseline.json" in text
    assert "name: mcp-drift-guard" in text
    assert "'<!-- mcp-drift-guard -->'" in text
    assert "steps.markdown" not in text
    assert "steps.sarif.outputs.exit_code" not in text
    gate_line = next(line for line in lines if "steps.check.outputs.exit_code" in line)
    assert "if: always()" in gate_line
    assert "$GITHUB_STEP_SUMMARY" in text

    comment_line = next(i for i, line in enumerate(lines) if "uses: actions/github-script" in line)
    assert any("if: always()" in line for line in lines[max(0, comment_line - 6) : comment_line + 1])
    assert "pull-requests: write" in text

    assert "codeql-action/upload-sarif" in text
    assert "sarif_file: .mcp-drift-guard/results.sarif" in text
    assert "steps.contract.outputs" not in text
    assert "optional" in text.lower()
    assert "does not upload" in text.lower()
