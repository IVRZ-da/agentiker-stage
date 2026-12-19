"""Dispatcher `stage` — ein Tool, Ops als Enum (deferred geladen)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .brief import DELIVERABLES, render_brief
from .gates import git_head, refresh_stale, run_gate
from .paths import plans_dir, state_path, task_dir
from .state import (
    StageError,
    create_state,
    list_states,
    load_state,
    now_iso,
    save_state,
)
from .state import (
    abort as abort_state,
)
from .state import (
    advance as advance_state,
)

OPS = ("start", "current", "brief", "gate", "advance", "back", "status", "abort", "handoff")

STAGE_SCHEMA = {
    "name": "stage",
    "description": (
        "Stage-Gate fuer Code-Aufgaben: Stufen-State-Machine mit ausfuehrbaren Gates "
        "(verify, Pfad-Ownership, stale) und Briefing. Ops: start/current/brief/gate/"
        "advance/status/abort/handoff."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "op": {"type": "string", "enum": list(OPS)},
            "task_id": {"type": "string"},
            "plan_id": {"type": "string"},
            "grade": {"type": "string", "enum": ["S", "M", "L"]},
            "goal": {"type": "string"},
            "files": {"type": "array", "items": {"type": "string"}},
            "globs": {"type": "array", "items": {"type": "string"}},
            "verify": {"type": "string"},
            "repo": {"type": "string"},
            "reason": {"type": "string"},
            "target": {"type": "string"},
        },
        "required": ["op"],
    },
}


def _dumps(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _load_plan(plan_id: str) -> dict:
    path = plans_dir() / f"{plan_id}.json"
    if not path.exists():
        raise StageError(f"Plan nicht gefunden: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StageError(f"Plan nicht lesbar ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise StageError(f"Plan ungueltig: {path}")
    return data


def _plan_task(plan: dict, task_id: str) -> dict | None:
    tasks = plan.get("tasks")
    if isinstance(tasks, dict):
        task = tasks.get(task_id)
        return task if isinstance(task, dict) else None
    if isinstance(tasks, list):
        for task in tasks:
            if isinstance(task, dict) and task.get("id") == task_id:
                return task
    return None


def _write_brief(state: dict) -> Path:
    path = task_dir(state) / "BRIEFING.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_brief(state), encoding="utf-8")
    return path


def _op_start(args: dict) -> dict:
    task_id = str(args.get("task_id") or "").strip()
    if not task_id:
        raise StageError("task_id fehlt")
    plan_id = args.get("plan_id") or None
    grade = args.get("grade") or "M"
    files = list(args.get("files") or [])
    globs = list(args.get("globs") or [])
    verify = args.get("verify") or ""
    repo = args.get("repo") or ""
    goal = args.get("goal") or ""
    if plan_id:
        plan = _load_plan(str(plan_id))
        repo = repo or plan.get("repo") or ""
        task = _plan_task(plan, task_id)
        if task:
            if not files and not globs:
                files = list(task.get("files") or [])
            verify = verify or (task.get("verify") or "")
            goal = goal or (task.get("name") or "")
    if state_path(plan_id, task_id).exists():
        raise StageError(f"State existiert bereits fuer {task_id!r} — stage op=status/abort")
    state = create_state(
        task_id, plan_id=plan_id, grade=grade, goal=goal,
        files=files, globs=globs, verify=verify, repo=repo,
    )
    state["base_head"] = git_head(repo)
    save_state(state)
    _write_brief(state)
    return {
        "ok": True, "op": "start", "task_id": task_id, "plan_id": plan_id,
        "grade": grade, "stage": state["stage"], "stages": state["stages"],
        "deliverable": DELIVERABLES.get(state["stage"], "-"),
        "brief": str(task_dir(state) / "BRIEFING.md"),
    }


def _op_current(args: dict) -> dict:
    state = load_state(args.get("plan_id") or None, str(args.get("task_id") or ""))
    if refresh_stale(state):
        save_state(state)
    gate = (state.get("gates") or {}).get(state["stage"]) or {}
    return {
        "ok": True, "op": "current", "task_id": state["task_id"],
        "plan_id": state.get("plan_id"), "grade": state["grade"],
        "stage": state["stage"], "stages": state["stages"], "status": state["status"],
        "gate": gate.get("status", "offen"),
        "stale": bool(state.get("stale")),
        "deliverable": DELIVERABLES.get(state["stage"], "-"),
        "next": "stage op=gate" if state["status"] == "active" else state["status"],
    }


def _op_brief(args: dict) -> dict:
    state = load_state(args.get("plan_id") or None, str(args.get("task_id") or ""))
    path = _write_brief(state)
    return {"ok": True, "op": "brief", "path": str(path), "brief": render_brief(state)}


def _op_gate(args: dict) -> dict:
    state = load_state(args.get("plan_id") or None, str(args.get("task_id") or ""))
    if state["status"] != "active":
        raise StageError(f"Task ist {state['status']} — kein Gate mehr")
    refresh_stale(state)
    entry = run_gate(state)
    save_state(state)
    return {
        "ok": True, "op": "gate", "task_id": state["task_id"], "stage": state["stage"],
        "status": entry["status"], "reason": entry["reason"], "evidence": entry["evidence"],
        "next": "stage op=advance" if entry["status"] == "pass" else "Ursache fixen, Gate erneut",
    }


def _op_advance(args: dict) -> dict:
    state = load_state(args.get("plan_id") or None, str(args.get("task_id") or ""))
    refresh_stale(state)
    if state.get("stale"):
        save_state(state)
    advance_state(state)
    save_state(state)
    if state["status"] == "active":
        _write_brief(state)
    return {
        "ok": True, "op": "advance", "task_id": state["task_id"],
        "stage": state["stage"], "status": state["status"], "stages": state["stages"],
    }


def _op_back(args: dict) -> dict:
    """Stufe um eins zurueck (Review-Finding, rotes Gate) — max 2x pro Task."""
    state = load_state(args.get("plan_id") or None, str(args.get("task_id") or ""))
    reason = str(args.get("reason") or "").strip()
    if not reason:
        raise StageError("reason fehlt fuer back")
    if state["status"] != "active":
        raise StageError(f"Task ist {state['status']}, kein back moeglich")
    stages = state["stages"]
    current = state["stage"]
    idx = stages.index(current)
    if idx == 0:
        raise StageError(f"Stufe {current!r} ist die erste — kein back")
    target = str(args.get("target") or "").strip()
    if target:
        if target not in stages:
            raise StageError(f"target {target!r} ist keine Stufe dieses Tasks ({', '.join(stages)})")
        target_idx = stages.index(target)
        if target_idx >= idx:
            raise StageError(f"target {target!r} liegt nicht vor der aktuellen Stufe {current!r}")
    else:
        # Default: Review-Findings fuehren zurueck in die Implementierung (verify wird neu durchlaufen)
        target_idx = stages.index("implement") if current == "review" and "implement" in stages else idx - 1
    backs = int(state.get("backs") or 0)
    if backs >= 2:
        raise StageError("back-Limit erreicht (max 2 pro Task) — Lead entscheidet")
    prev = stages[target_idx]
    state["stage"] = prev
    state["backs"] = backs + 1
    state["gate_fingerprint"] = None
    state["stale"] = False
    state["stale_reason"] = None
    state["history"].append(
        {"from": current, "to": prev, "by": "back", "at": now_iso(), "reason": reason}
    )
    save_state(state)
    _write_brief(state)
    return {
        "ok": True, "op": "back", "task_id": state["task_id"],
        "stage": prev, "backs": backs + 1, "reason": reason,
    }


def _op_status(args: dict) -> dict:
    tasks = []
    for state in list_states():
        gate = (state.get("gates") or {}).get(state["stage"]) or {}
        tasks.append({
            "task_id": state["task_id"], "plan_id": state.get("plan_id"),
            "grade": state.get("grade"), "stage": state["stage"],
            "status": state["status"], "stale": bool(state.get("stale")),
            "gate": gate.get("status", "offen"), "updated_at": state.get("updated_at"),
        })
    return {"ok": True, "op": "status", "count": len(tasks), "tasks": tasks}


def _op_abort(args: dict) -> dict:
    state = load_state(args.get("plan_id") or None, str(args.get("task_id") or ""))
    abort_state(state, str(args.get("reason") or ""))
    save_state(state)
    return {"ok": True, "op": "abort", "task_id": state["task_id"], "status": state["status"]}


def _op_handoff(args: dict) -> dict:
    state = load_state(args.get("plan_id") or None, str(args.get("task_id") or ""))
    gate = (state.get("gates") or {}).get(state["stage"]) or {}
    history = state.get("history") or []
    lines = [
        f"# HANDOFF — {state['task_id']} ({now_iso()})",
        "",
        f"Stufe: {state['stage']} (Grade {state['grade']}, Status {state['status']})",
        f"Gate dieser Stufe: {gate.get('status', 'offen')}"
        + (f" — {gate.get('reason')}" if gate.get("reason") else ""),
        f"Stale: {state.get('stale')}" + (f" — {state.get('stale_reason')}" if state.get("stale_reason") else ""),
        f"Repo: {state.get('repo') or '-'}",
        f"Pfade: {', '.join(state.get('files') or []) or '-'}",
        f"verify: {state.get('verify') or '-'}",
    ]
    if history:
        last = history[-1]
        lines.append(f"Letzter Schritt: {last.get('from', '-')} -> {last.get('to', '-')} ({last.get('by')})")
    lines += ["", "Naechster Schritt: stage op=current, dann Gate/Advance wie angezeigt.", ""]
    path = task_dir(state) / "HANDOFF.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"ok": True, "op": "handoff", "path": str(path)}


_HANDLERS: dict[str, Any] = {
    "start": _op_start,
    "current": _op_current,
    "brief": _op_brief,
    "gate": _op_gate,
    "advance": _op_advance,
    "back": _op_back,
    "status": _op_status,
    "abort": _op_abort,
    "handoff": _op_handoff,
}


def stage_tool(args: dict, **kwargs: Any) -> str:
    """Tool-Handler: args = {"op": ..., ...}. Fehler kommen als JSON, nie als Traceback."""
    raw_op = args.get("op") if isinstance(args, dict) else None
    op = raw_op.strip() if isinstance(raw_op, str) else ""
    handler = _HANDLERS.get(op)
    if handler is None:
        return _dumps({
            "ok": False, "error": f"Unbekannter op {raw_op!r} (erlaubt: {', '.join(OPS)})",
        })
    try:
        return _dumps(handler(args))
    except StageError as exc:
        return _dumps({"ok": False, "op": op, "error": str(exc)})
    except Exception as exc:
        return _dumps({"ok": False, "op": op, "error": f"{type(exc).__name__}: {exc}"})
