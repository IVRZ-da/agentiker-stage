"""Hooks (warn): Banner, pre_verify-Nudge, stale nach Edit, Latenz, Robustheit."""

from __future__ import annotations

import time

from stage import hooks
from stage.paths import active_pointer
from stage.state import create_state, load_state, save_state


def _make_active(grade: str = "S", **kw) -> dict:
    state = create_state("t1", grade=grade, **kw)
    save_state(state)
    return state


def test_pre_llm_call_without_task_returns_none():
    assert hooks.on_pre_llm_call(session_id="x") is None


def test_pre_llm_call_returns_short_banner():
    _make_active()
    text = hooks.on_pre_llm_call(session_id="x")
    assert text and "[STAGE 1/2 implement]" in text and "task: t1" in text
    assert len(text) <= 400


def test_pre_verify_none_without_task():
    assert hooks.on_pre_verify(changed_paths=["a.py"]) is None


def test_banner_next_command():
    state = _make_active()
    text = hooks.on_pre_llm_call(session_id="x")
    assert "stage op=gate task_id=t1" in text
    state["gates"]["implement"] = {"status": "pass"}
    save_state(state)
    text = hooks.on_pre_llm_call(session_id="x")
    assert "stage op=advance task_id=t1" in text
    state["stale"] = True
    save_state(state)
    text = hooks.on_pre_llm_call(session_id="x")
    assert "stage op=gate task_id=t1" in text


def test_pre_verify_nudges_open_gate_for_declared_paths():
    _make_active(files=["a.py"])
    result = hooks.on_pre_verify(changed_paths=["a.py"])
    assert isinstance(result, dict)
    assert result["action"] == "continue" and "offen" in result["message"]


def test_pre_verify_ignores_unrelated_paths():
    _make_active(globs=["src/**"])
    assert hooks.on_pre_verify(changed_paths=["docs/readme.md"]) is None


def test_pre_verify_silent_when_gate_green_and_not_stale():
    state = _make_active(files=["a.py"])
    state["gates"]["implement"] = {"status": "pass"}
    save_state(state)
    assert hooks.on_pre_verify(changed_paths=["a.py"]) is None


def test_post_tool_call_marks_stale_after_verify_pass():
    state = _make_active()
    state["gates"]["verify"] = {"status": "pass"}
    save_state(state)
    hooks.on_post_tool_call(tool_name="patch")
    assert load_state(None, "t1")["stale"] is True


def test_post_tool_call_ignores_unrelated_tool_and_missing_verify():
    _make_active()
    hooks.on_post_tool_call(tool_name="patch")      # kein verify-pass -> nichts
    assert load_state(None, "t1")["stale"] is False
    hooks.on_post_tool_call(tool_name="terminal")   # kein Edit-Tool
    assert load_state(None, "t1")["stale"] is False


def test_hooks_survive_corrupt_state():
    pointer = active_pointer()
    pointer.parent.mkdir(parents=True, exist_ok=True)
    pointer.write_text("{kaputt", encoding="utf-8")
    assert hooks.on_pre_llm_call() is None
    assert hooks.on_pre_verify(changed_paths=["a.py"]) is None
    hooks.on_post_tool_call(tool_name="patch")      # darf nicht werfen


def test_pre_llm_call_latency_under_5ms():
    _make_active()
    hooks.on_pre_llm_call()                          # warm
    runs = 100
    start = time.perf_counter()
    for _ in range(runs):
        assert hooks.on_pre_llm_call() is not None
    avg_ms = (time.perf_counter() - start) * 1000 / runs
    assert avg_ms < 5.0, f"pre_llm_call avg {avg_ms:.2f} ms"
