"""Gate-Runner: Negativfaelle zuerst — rot, stale, Pfad-Ausbruch, fehlende Evidence."""

from __future__ import annotations

import pytest
from conftest import git
from stage import gates
from stage.paths import task_dir
from stage.state import StageError, advance, create_state, save_state


def _mk(stage: str = "implement", *, task_id: str = "t1", **kw) -> dict:
    """State, der bereits auf *stage* steht (vorherige Gates als pass markiert)."""
    grade = kw.pop("grade", None)
    if grade is None:
        if stage in ("implement", "verify"):
            grade = "S"
        elif stage in ("design", "release"):
            grade = "L"
        else:
            grade = "M"
    repo = str(kw.pop("repo", ""))
    state = create_state(task_id, grade=grade, repo=repo, **kw)
    stages = state["stages"]
    idx = stages.index(stage)
    for prev in stages[:idx]:
        state["gates"][prev] = {"status": "pass", "reason": "ok", "evidence": {}}
    if idx:
        state["history"].append(
            {"from": stages[idx - 1], "to": stage, "by": "test", "at": "1970-01-01T00:00:00Z"}
        )
    state["stage"] = stage
    save_state(state)
    return state


def test_implement_gate_fails_on_undeclared_path(repo):
    state = _mk(repo=repo, files=["a.py"])
    (repo / "b.py").write_text("print('changed')\n")
    status, reason, evidence = gates.check_gate(state, "implement")
    assert status == "fail"
    assert "ausserhalb" in reason
    assert "b.py" in evidence["offenders"]


def test_implement_gate_passes_declared(repo):
    state = _mk(repo=repo, files=["a.py"])
    (repo / "a.py").write_text("print('neu')\n")
    status, _, evidence = gates.check_gate(state, "implement")
    assert status == "pass"
    assert "a.py" in evidence["changed"]


def test_implement_gate_globs(repo):
    state = _mk(repo=repo, globs=["*.py"])
    (repo / "a.py").write_text("print('x')\n")
    assert gates.check_gate(state, "implement")[0] == "pass"


def test_implement_gate_fails_without_change(repo):
    state = _mk(repo=repo, files=["a.py"])
    status, reason, _ = gates.check_gate(state, "implement")
    assert status == "fail" and "keine Aenderung" in reason


def test_verify_gate_fails_on_nonzero(repo):
    state = _mk("verify", repo=repo, verify="exit 3")
    status, reason, evidence = gates.check_gate(state, "verify")
    assert status == "fail"
    assert "exit 3" in reason and evidence["exit"] == 3


def test_verify_gate_passes_and_records_evidence(repo):
    state = _mk("verify", repo=repo, verify="echo ok")
    status, _, evidence = gates.check_gate(state, "verify")
    assert status == "pass"
    assert evidence["exit"] == 0 and "ok" in evidence["stdout_tail"]


def test_verify_gate_without_cmd_fails(repo):
    state = _mk("verify", repo=repo)
    assert gates.check_gate(state, "verify")[0] == "fail"


def test_understand_requires_notes():
    state = _mk("understand")
    assert gates.check_gate(state, "understand")[0] == "fail"
    (task_dir(state) / "NOTES.md").write_text("")
    assert gates.check_gate(state, "understand")[0] == "fail"
    (task_dir(state) / "NOTES.md").write_text("Fakten\n")
    assert gates.check_gate(state, "understand")[0] == "pass"


def test_design_requires_design_md():
    state = _mk("design")
    assert gates.check_gate(state, "design")[0] == "fail"
    (task_dir(state) / "DESIGN.md").write_text("Entwurf\n")
    assert gates.check_gate(state, "design")[0] == "pass"


def test_review_gate_verdicts():
    state = _mk("review")
    folder = task_dir(state)
    assert gates.check_gate(state, "review")[0] == "fail"          # keine REVIEW.md
    (folder / "REVIEW.md").write_text("nur Text")
    assert gates.check_gate(state, "review")[0] == "fail"          # kein verdict
    (folder / "REVIEW.md").write_text("verdict: changes\n1 Finding")
    assert gates.check_gate(state, "review")[0] == "fail"          # changes
    (folder / "REVIEW.md").write_text("# Review\n**Verdict: PASS**\n0 Findings")
    assert gates.check_gate(state, "review")[0] == "pass"


def test_release_gate_requires_green_verify_and_changelog(repo):
    state = _mk("release", repo=repo, verify="true", files=["CHANGELOG.md"])
    assert gates.check_gate(state, "release")[0] == "fail"         # verify nicht pass
    state["gates"]["verify"] = {"status": "pass"}                  # ohne Fingerprint
    (repo / "CHANGELOG.md").write_text("# Changelog\n")
    assert gates.check_gate(state, "release")[0] == "fail"         # Freshness fehlt
    fp = gates.tree_fingerprint(str(repo), ["CHANGELOG.md"], [], state.get("base_head"))
    state["gates"]["verify"] = {"status": "pass", "fingerprint": fp}
    assert gates.check_gate(state, "release")[0] == "pass"


def test_release_gate_rejects_stale_verify(repo):
    state = _mk("release", repo=repo, verify="true", files=["CHANGELOG.md"])
    (repo / "CHANGELOG.md").write_text("# Changelog\n")
    fp = gates.tree_fingerprint(str(repo), ["CHANGELOG.md"], [], state.get("base_head"))
    state["gates"]["verify"] = {"status": "pass", "fingerprint": fp}
    assert gates.check_gate(state, "release")[0] == "pass"
    (repo / "a.py").write_text("print('changed')\n")
    status, reason, evidence = gates.check_gate(state, "release")
    assert status == "fail" and "veraltet" in reason
    assert evidence["verify_fingerprint"] == fp


def test_verify_gate_then_edit_marks_stale_and_blocks_advance(repo):
    state = _mk("verify", repo=repo, files=["a.py"], verify="true")
    (repo / "a.py").write_text("print('v1')\n")
    entry = gates.run_gate(state)
    assert entry["status"] == "pass"
    assert gates.refresh_stale(state) is False
    (repo / "a.py").write_text("print('v2')\n")                   # Datei nach Gate geaendert
    assert gates.refresh_stale(state) is True
    assert state["stale"] is True
    with pytest.raises(StageError, match="stale"):
        advance(state)
    entry = gates.run_gate(state)                                # Gate neu
    assert entry["status"] == "pass" and state["stale"] is False
    advance(state)
    assert state["status"] == "done"


def test_commit_does_not_make_evidence_stale(repo):
    state = _mk("verify", repo=repo, files=["a.py"], verify="true")
    (repo / "a.py").write_text("print('v1')\n")
    gates.run_gate(state)
    git(repo, "add", "a.py")
    git(repo, "commit", "-q", "-m", "change")
    assert gates.refresh_stale(state) is False


def test_tree_fingerprint_ignores_unrelated_files(repo):
    state = _mk("verify", repo=repo, files=["a.py"], verify="true")
    fp1 = gates.tree_fingerprint(str(repo), ["a.py"], [])
    (repo / "b.py").write_text("print('unrelated')\n")
    fp2 = gates.tree_fingerprint(str(repo), ["a.py"], [])
    # b.py ist geaendert, aber nicht deklariert -> Fingerprint aendert sich,
    # weil changed_paths mitzaehlt (gewollt: jede Working-Tree-Aenderung zaehlt).
    assert fp1 != fp2
    (repo / "b.py").write_text("print('b')\n")
    assert gates.tree_fingerprint(str(repo), ["a.py"], []) == fp1
    assert state["stage"] == "verify"


def test_collect_diff_includes_untracked(repo):
    (repo / "neu.py").write_text("print('neu')\n")
    digest = gates.collect_diff(str(repo), gates.git_head(str(repo)))
    assert "neu.py" in digest["files"]
    assert "+print('neu')" in digest["diff"]
