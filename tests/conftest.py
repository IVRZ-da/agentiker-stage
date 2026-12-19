"""conftest.py — Test-Isolation (eigene Data-/Plans-Dirs) + git-Fixture."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE_GATE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("STAGE_GATE_PLANS_DIR", str(tmp_path / "plans"))
    yield


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.com")
    (root / "a.py").write_text("print('a')\n")
    (root / "b.py").write_text("print('b')\n")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "init")
    return root
