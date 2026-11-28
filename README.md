# mcp-drift-guard

I built mcp-drift-guard to snapshot a stdio MCP server's tool contract, compare it with a saved baseline, and keep the result as an artifact for CI and review. A contract records tool names, descriptions, and input schemas. Breaking changes fail the check; additive changes are reported without failing it.

## Scope

The tool snapshots advertised tool definitions from stdio MCP servers. It does not test prompts, resources, output payloads, or runtime behavior. The CI gate and the diff viewer are the point.

## Quick start

From a checkout:

```sh
uv sync --extra dev
uv run mcp-drift-guard demo
```

The demo diffs two bundled contract files, so it needs no server, token, or network access.

After the repo is pushed, I can run the same demo without a checkout:

```sh
uvx --from git+https://github.com/edonado2/mcp-drift-guard mcp-drift-guard demo
```

I have not published this package to PyPI as part of this work. Plain `uvx mcp-drift-guard demo` will work only after a PyPI release, and there is no publish step in this repository yet.

## CLI examples

I run these from a checkout with `uv run`. Replace `python server.py` with the command that starts my own stdio MCP server.

Snapshot a baseline:

```sh
uv run mcp-drift-guard snapshot --out .mcp-drift-guard/baseline.json -- python server.py
```

Diff two saved contracts:

```sh
uv run mcp-drift-guard diff examples/baseline.json examples/candidate.json --format markdown
```

Check a live server against the baseline and store one diff artifact:

```sh
uv run mcp-drift-guard check \
  --baseline .mcp-drift-guard/baseline.json \
  --save-dir .mcp-drift-guard/diffs \
  --format markdown \
  --output .mcp-drift-guard/summary.md \
  -- python server.py
```

`check` exits 1 when it finds a breaking change. I add `--warn-only` when I want the report without failing the job, and `--sarif-output .mcp-drift-guard/results.sarif` when I want SARIF from the same snapshot. I regenerate a baseline explicitly with `snapshot`; I never accept a new baseline automatically.

Build a self-contained HTML report from stored artifacts:

```sh
uv run mcp-drift-guard report --diffs .mcp-drift-guard/diffs --out .mcp-drift-guard/report.html
```

## GitHub Action

Once the repo is pushed, I use the composite Action like this:

```yaml
permissions:
  contents: read
  pull-requests: write

jobs:
  mcp-drift-guard:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: edonado2/mcp-drift-guard@main
        with:
          command: python server.py
          baseline: .mcp-drift-guard/baseline.json
```

`command` is the only required input. `baseline`, `token`, and `warn-only` are optional. The comment step needs `pull-requests: write`; fork PRs usually do not have that permission, so the comment step fails there even when the check succeeds. I emit SARIF as a job artifact instead of uploading it, so a repo that wants code-scanning findings adds its own upload step with `security-events: write`. The Action installs the CLI from its own checkout with `uvx --from "$ACTION_PATH" mcp-drift-guard check`, so consumer runs do not need a PyPI release.

## Viewer from a checkout

The API in `api/main.py` is a factory, not a module-level `app`. `uvicorn api.main:app` has no app to load until I pass the artifact root into `create_app`. To serve the artifacts from `.mcp-drift-guard/diffs`:

```sh
npm --prefix web install
npm --prefix web run build
uv run python - <<'PY'
from pathlib import Path

import uvicorn

from api.main import create_app

uvicorn.run(create_app(Path(".mcp-drift-guard/diffs")))
PY
```

`web/dist/` comes from the web build. `api/main.py` mounts it at `/` only when `web/dist/index.html` exists; without that build, the API still serves `/api/diffs` and `/api/diffs/{run_id}`. The API only reads artifacts. It never writes a baseline or a diff.

## What I built and what was hard

I kept change classification in `mcp_drift_guard/diff.py` because the CLI, the Action, and the reports all need the same answer. The hard part was JSON Schema. A narrower enum, a new required parameter, a removed tool, or a removed property is breaking. A widened enum, a removed requirement, a new property, or a changed description is additive. Patterns, formats, and `anyOf` are ambiguous rather than guessed at, and only breaking changes set the exit code to 1.

The viewer stays read-only. `api/main.py` takes the artifact root through `create_app` instead of reading a global setting, and it skips malformed JSON files so one bad artifact cannot hide the others. In `web/src/App.tsx` I validate the response before rendering it, and the React app reads `/api/diffs` only. There is no write path in the viewer.

`action.yml` was the other hard part. I run the check once, write Markdown and SARIF from that same result, upload SARIF as an artifact instead of requiring code-scanning permission, and update one marked PR comment. The comment step needs `pull-requests: write`, and fork PRs usually lack it, so I treat that as a known limit of the Action.

## Verification and repository map

I check the whole repository with:

```sh
bash scripts/verify.sh
```

That runs pytest, ruff, the web build and the bundled demo. When graphify is installed, the script generates the map if it is missing and checks that `graphify-out/graph.json` exists; otherwise it skips that check so a fresh clone still verifies. I regenerate the map with `graphify . --no-viz --code-only` followed by `graphify cluster-only . --no-viz`; `--code-only` keeps the AST extraction local. `graphify-out/` is a local architecture map for navigation and stays ignored by git.

## License

MIT License. See `LICENSE`.
