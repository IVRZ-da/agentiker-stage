"""P3: op review (Delegate-Payload) + worktree-Ownership pro Task."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from stage.paths import task_dir
from stage.state import load_state
from stage.tool import stage_tool


def call(**args):
    return json.loads(stage_tool(args))


# --- t1: op review -----------------------------------------------------------


def test_review_op_returns_prompt_and_delegate_block(repo):
    call(op="start", task_id="t1", grade="S", repo=str(repo), files=["a.py"], verify="true",
         goal="Bug fixen")
    (repo / "a.py").write_text("print('neu')\n")
    result = call(op="review", task_id="t1")
    assert result["ok"] and result["op"] == "review"
    assert "a.py" in result["files"]
    assert result["delegate_block"].startswith("tool_call(")
    inner = json.loads(result["delegate_block"][len("tool_call("):-1])
    task = inner["calls"][0]["arguments"]["tasks"][0]
    assert "print('neu')" in task["context"]
    assert "Bug fixen" in task["context"]
    assert "output_schema" in task and "verdict" in task["output_schema"]["properties"]
    prompt = task_dir(load_state(None, "t1")) / "REVIEW_PROMPT.md"
    assert prompt.exists() and "print('neu')" in prompt.read_text(encoding="utf-8")


def test_review_op_truncates_big_diff(repo):
    call(op="start", task_id="t1", grade="S", repo=str(repo), files=["a.py"], verify="true")
    (repo / "a.py").write_text("x = 1\n" * 2000)
    result = call(op="review", task_id="t1")
    assert result["truncated"] is True
    assert "gekuerzt" in result["delegate_block"]


# --- t2: worktree-Ownership --------------------------------------------------


def test_start_worktree_isolates_parallel_changes(repo):
    result = call(op="start", task_id="t1", grade="S", repo=str(repo), files=["a.py"],
                  verify="true", worktree=True)
    assert result["ok"] and result["worktree"]
    worktree = Path(result["worktree"])
    assert worktree.is_dir() and worktree.resolve() != repo.resolve()
    state = load_state(None, "t1")
    assert state["repo"] == str(worktree)
    assert state["main_repo"] == str(repo) and state["base_head"]
    # fremde Aenderung im Haupt-Repo stoert den Worktree-Task nicht
    (repo / "b.py").write_text("print('fremd')\n")
    (worktree / "a.py").write_text("print('wt')\n")
    gate = call(op="gate", task_id="t1")
    assert gate["status"] == "pass" and "a.py" in gate["evidence"]["changed"]
    branches = subprocess.run(
        ["git", "-C", str(repo), "branch", "--list", "stage/t1"],
        capture_output=True, text=True,
    ).stdout
    assert "stage/t1" in branches


def test_start_worktree_requires_repo_with_commit(tmp_path):
    no_repo = call(op="start", task_id="t1", grade="S", worktree=True)
    assert no_repo["ok"] is False and "worktree" in no_repo["error"]
    empty = tmp_path / "leer"
    empty.mkdir()
    subprocess.run(["git", "-C", str(empty), "init", "-q", "-b", "main"], check=True)
    no_commit = call(op="start", task_id="t2", grade="S", repo=str(empty), worktree=True)
    assert no_commit["ok"] is False and "Commit" in no_commit["error"]
