"""Ausfuehrbare Gates: verify, Pfad-Ownership, stale-Fingerprint, Deliverables."""

from __future__ import annotations

import fnmatch
import hashlib
import os
import re
import subprocess
from pathlib import Path

from .paths import task_dir
from .state import StageError, now_iso

GATE_TIMEOUT_S = float(os.environ.get("STAGE_GATE_VERIFY_TIMEOUT", "300"))

REVIEW_PASS_RE = re.compile(r"verdict\s*[:=]?\s*\**\s*(pass|ok|approved)\b", re.IGNORECASE)
REVIEW_CHANGES_RE = re.compile(r"verdict\s*[:=]?\s*\**\s*(changes|fail|failed|reject)\b", re.IGNORECASE)


def _git(repo: str, args: list[str], timeout: float = 20.0) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", "-C", repo, *args],
            capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
        )
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return proc.returncode, proc.stdout or ""


def changed_paths(repo: str | None) -> list[str]:
    """Geaenderte/untracked Pfade laut git status --porcelain (repo-relativ)."""
    if not repo or not Path(repo).is_dir():
        return []
    rc, out = _git(repo, ["status", "--porcelain"])
    if rc != 0:
        return []
    paths: list[str] = []
    for line in out.splitlines():
        if len(line) < 4:
            continue
        rest = line[3:].strip()
        if " -> " in rest:
            rest = rest.split(" -> ", 1)[1]
        rest = rest.strip('"')
        if rest:
            paths.append(rest)
    return sorted(set(paths))


def _file_digest(path: Path) -> str:
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()[:12]
    except OSError:
        return "missing"


def tree_fingerprint(repo: str | None, files: list[str], globs: list[str]) -> str:
    """Inhalts-Fingerprint der deklarierten + geaenderten Dateien.

    Bewusst ohne HEAD-SHA: ein Commit darf die Evidence nicht stale machen.
    """
    repo_dir = Path(repo) if repo else None
    candidates: set[str] = set()
    if repo_dir is not None and repo_dir.is_dir():
        candidates.update(changed_paths(str(repo_dir)))
        for glob in globs:
            for path in repo_dir.rglob("*"):
                if path.is_file() and fnmatch.fnmatch(str(path.relative_to(repo_dir)), glob):
                    candidates.add(str(path.relative_to(repo_dir)))
        for rel in files:
            if (repo_dir / rel).exists():
                candidates.add(rel)
    digest = hashlib.sha1()
    for rel in sorted(candidates):
        target = (repo_dir / rel) if repo_dir is not None else Path(rel)
        digest.update(rel.encode("utf-8"))
        digest.update(b":")
        digest.update(_file_digest(target).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()[:12]


def allowed(rel: str, files: list[str], globs: list[str]) -> bool:
    if rel in files:
        return True
    return any(fnmatch.fnmatch(rel, pattern) for pattern in globs)


def refresh_stale(state: dict) -> bool:
    """Setzt stale, wenn sich die deklarierten/geaenderten Dateien seit dem Gate geaendert haben.

    Mutiert state (stale/stale_reason) — der Aufrufer speichert.
    """
    if state.get("stale"):
        return True
    fingerprint = state.get("gate_fingerprint")
    if not fingerprint:
        return False
    current = tree_fingerprint(
        state.get("repo") or "", state.get("files") or [], state.get("globs") or []
    )
    if current != fingerprint:
        state["stale"] = True
        state["stale_reason"] = f"Dateien seit Gate geaendert (fingerprint {fingerprint} -> {current})"
        return True
    return False


def _file_gate(state: dict, name: str) -> tuple[str, str, dict]:
    path = task_dir(state) / name
    if not path.exists():
        return "fail", f"{name} fehlt ({path})", {}
    size = path.stat().st_size
    if size == 0:
        return "fail", f"{name} ist leer", {}
    return "pass", f"{name} vorhanden", {"bytes": size}


def _implement_gate(state: dict) -> tuple[str, str, dict]:
    repo = state.get("repo") or ""
    if not repo or not Path(repo).is_dir():
        return "fail", "repo fehlt oder ungueltig (stage op=start repo=...)", {}
    files = state.get("files") or []
    globs = state.get("globs") or []
    changed = changed_paths(repo)
    if not files and not globs:
        if changed:
            return "pass", "keine Pfad-Beschraenkung deklariert", {"changed": changed[:20]}
        return "fail", "keine Aenderung im Repo", {}
    offenders = [p for p in changed if not allowed(p, files, globs)]
    if offenders:
        return (
            "fail",
            "Pfade ausserhalb der Deklaration geaendert: " + ", ".join(offenders[:10]),
            {"offenders": offenders[:20]},
        )
    if not changed:
        return "fail", "keine Aenderung im Repo", {}
    return "pass", f"{len(changed)} geaenderte Datei(en), alle deklariert", {"changed": changed[:20]}


def _verify_gate(state: dict) -> tuple[str, str, dict]:
    cmd = (state.get("verify") or "").strip()
    if not cmd:
        return "fail", "kein verify-Command gesetzt (stage op=start verify=...)", {}
    repo = state.get("repo") or ""
    if repo and not Path(repo).is_dir():
        return "fail", f"repo nicht gefunden: {repo}", {}
    try:
        proc = subprocess.run(
            ["bash", "-o", "pipefail", "-c", cmd],
            cwd=repo or None, capture_output=True, text=True, timeout=GATE_TIMEOUT_S,
            encoding="utf-8", errors="replace",
        )
    except subprocess.TimeoutExpired:
        return "fail", f"verify timeout ({GATE_TIMEOUT_S:.0f}s)", {"cmd": cmd, "exit": None}
    except OSError as exc:
        return "fail", f"verify nicht startbar: {exc}", {"cmd": cmd, "exit": None}
    evidence = {
        "cmd": cmd, "exit": proc.returncode,
        "stdout_tail": (proc.stdout or "")[-400:],
        "stderr_tail": (proc.stderr or "")[-400:],
        "at": now_iso(),
    }
    if proc.returncode == 0:
        return "pass", "verify exit 0", evidence
    return "fail", f"verify exit {proc.returncode}", evidence


def _review_gate(state: dict) -> tuple[str, str, dict]:
    path = task_dir(state) / "REVIEW.md"
    if not path.exists():
        return "fail", "REVIEW.md fehlt (Clean-Context-Review, Verdict pass)", {}
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return "fail", "REVIEW.md ist leer", {}
    match = REVIEW_PASS_RE.search(text)
    if match:
        return "pass", f"REVIEW verdict {match.group(1).lower()}", {"bytes": len(text)}
    match = REVIEW_CHANGES_RE.search(text)
    if match:
        return "fail", f"REVIEW verdict {match.group(1).lower()}", {"bytes": len(text)}
    return "fail", "REVIEW.md ohne verdict", {"bytes": len(text)}


def _release_gate(state: dict) -> tuple[str, str, dict]:
    repo = state.get("repo") or ""
    verify = ((state.get("gates") or {}).get("verify") or {}).get("status")
    if verify != "pass":
        return "fail", "verify-Gate nicht gruen", {}
    changed = changed_paths(repo)
    if not any(p.endswith("CHANGELOG.md") for p in changed):
        return "fail", "CHANGELOG.md nicht geaendert", {"changed": changed[:20]}
    return "pass", "Release-Belege vorhanden (verify gruen, CHANGELOG geaendert)", {"changed": changed[:20]}


def check_gate(state: dict, stage: str) -> tuple[str, str, dict]:
    if stage == "understand":
        return _file_gate(state, "NOTES.md")
    if stage == "design":
        return _file_gate(state, "DESIGN.md")
    if stage == "implement":
        return _implement_gate(state)
    if stage == "verify":
        return _verify_gate(state)
    if stage == "review":
        return _review_gate(state)
    if stage == "release":
        return _release_gate(state)
    raise StageError(f"Unbekannte Stufe {stage!r}")


def run_gate(state: dict) -> dict:
    """Fuehrt das Gate der aktuellen Stufe aus, schreibt gates[stage] + gate_fingerprint."""
    stage = state["stage"]
    status, reason, evidence = check_gate(state, stage)
    entry = {"status": status, "reason": reason, "evidence": evidence, "at": now_iso()}
    state.setdefault("gates", {})[stage] = entry
    if status == "pass":
        state["gate_fingerprint"] = tree_fingerprint(
            state.get("repo") or "", state.get("files") or [], state.get("globs") or []
        )
        state["stale"] = False
        state["stale_reason"] = None
    return entry
