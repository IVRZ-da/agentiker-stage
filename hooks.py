"""Hooks (warn-Modus): Banner, pre_verify-Nudge, stale nach Edits. Nie werfen, schnell."""

from __future__ import annotations

import fnmatch
from typing import Any

from .brief import banner_text
from .state import load_active, save_state

EDIT_TOOLS = frozenset({"patch", "write_file", "code_edit", "delete_file"})


def _matches_changes(state: dict, changed_paths: Any) -> bool:
    files = state.get("files") or []
    globs = state.get("globs") or []
    if not changed_paths:
        return True
    if not files and not globs:
        return True
    for path in changed_paths:
        text = str(path)
        if text in files or any(fnmatch.fnmatch(text, glob) for glob in globs):
            return True
    return False


def on_pre_llm_call(**kwargs: Any) -> str | None:
    """Ein-Zeilen-Banner fuer den aktiven Task (<= 80 Token)."""
    try:
        state = load_active()
        if not state:
            return None
        return banner_text(state)
    except Exception:
        return None


def on_pre_verify(**kwargs: Any) -> dict | None:
    """Nudge, wenn nach Edits das Gate der gerade offenen Stufe fehlt/rot ist."""
    try:
        state = load_active()
        if not state:
            return None
        stage = state.get("stage")
        if stage not in ("implement", "verify"):
            return None
        if not _matches_changes(state, kwargs.get("changed_paths")):
            return None
        gate = (state.get("gates") or {}).get(stage) or {}
        if gate.get("status") == "pass" and not state.get("stale"):
            return None
        status = gate.get("status", "offen")
        return {
            "action": "continue",
            "message": (
                f"Stage-Gate: Stufe {stage!r} ist offen (status={status}). "
                "stage(op=gate) laufen lassen, bei gruenem Gate stage(op=advance)."
            ),
        }
    except Exception:
        return None


def on_post_tool_call(**kwargs: Any) -> None:
    """Nach Datei-Edits wird eine vorhandene verify-Evidence stale."""
    try:
        tool = str(kwargs.get("tool_name") or "")
        if tool not in EDIT_TOOLS:
            return None
        state = load_active()
        if not state or state.get("stale"):
            return None
        verify = (state.get("gates") or {}).get("verify") or {}
        if verify.get("status") != "pass":
            return None
        state["stale"] = True
        state["stale_reason"] = f"Datei-Edit via {tool} nach dem verify-Gate"
        save_state(state)
    except Exception:
        return None
    return None
