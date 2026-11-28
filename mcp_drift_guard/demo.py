"""The zero-setup demo: diff the bundled example contracts in process."""

from __future__ import annotations

import json
from pathlib import Path

from .diff import DiffResult, diff_contracts
from .models import Contract

EXAMPLE_DIR = Path(__file__).resolve().parent.parent / "examples"


def load_examples() -> tuple[Contract, Contract]:
    """Load the bundled baseline and candidate contracts."""
    contracts = []
    for name in ("baseline.json", "candidate.json"):
        path = EXAMPLE_DIR / name
        contracts.append(Contract.from_dict(json.loads(path.read_text(encoding="utf-8"))))
    return contracts[0], contracts[1]


def demo() -> DiffResult:
    """Diff the bundled contracts without launching a server."""
    baseline, candidate = load_examples()
    return diff_contracts(baseline, candidate)
