import sys
from pathlib import Path

import pytest

from mcp_drift_guard import build_digest
from mcp_drift_guard.snapshot import SnapshotError, snapshot_server

FAKE_SERVER = str(Path(__file__).with_name("fake_server.py"))


def test_snapshot_reads_tools(monkeypatch):
    monkeypatch.setenv("FAKE_VERSION", "v1")
    command = [sys.executable, FAKE_SERVER]

    contract = snapshot_server(command, timeout=10.0)

    assert contract.server_command == command
    assert contract.protocol_version
    assert [tool.name for tool in contract.tools] == ["echo"]
    assert contract.tools[0].description == "Echo a message"
    assert contract.tools[0].input_schema["properties"]["message"]["type"] == "string"
    assert contract.digest == build_digest(contract.tools)


def test_digest_stable_for_same_server(monkeypatch):
    monkeypatch.setenv("FAKE_VERSION", "v1")
    command = [sys.executable, FAKE_SERVER]

    first = snapshot_server(command, timeout=10.0)
    second = snapshot_server(command, timeout=10.0)

    assert first.digest == second.digest

    monkeypatch.setenv("FAKE_VERSION", "v2")
    changed = snapshot_server(command, timeout=10.0)

    assert changed.digest != first.digest
    assert [tool.name for tool in changed.tools] == ["echo", "search"]
    assert "query" in next(tool for tool in changed.tools if tool.name == "echo").input_schema["required"]


def test_failing_server_and_timeout():
    with pytest.raises(SnapshotError):
        snapshot_server([sys.executable, "-c", "import sys; sys.exit(1)"], timeout=5.0)

    with pytest.raises(SnapshotError):
        snapshot_server([sys.executable, "-c", "import time; time.sleep(2)"], timeout=0.2)
