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
    assert text.count("uvx mcp-contract check") == 1
    assert "--save-dir .mcp-contract/diffs" in text
    assert "--format markdown" in text
    assert "--sarif-output .mcp-contract/results.sarif" in text
    assert "steps.markdown" not in text
    assert "steps.sarif.outputs.exit_code" not in text
    gate_line = next(line for line in lines if "steps.check.outputs.exit_code" in line)
    assert "if: always()" in gate_line
    assert "$GITHUB_STEP_SUMMARY" in text

    comment_line = next(i for i, line in enumerate(lines) if "uses: actions/github-script" in line)
    assert any("if: always()" in line for line in lines[max(0, comment_line - 6) : comment_line + 1])
    assert "pull-requests: write" in text

    assert "codeql-action/upload-sarif" in text
    assert "optional" in text.lower()
    assert "does not upload" in text.lower()
