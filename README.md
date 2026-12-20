# agentiker-stage — Stage-Gate Single-Agent fuer Hermes

> **Archiviert am 2026-12-20 (0.4.21):** Der Code lebt als Paket `plan_stage/` in
> `agentiker-plan-follow` 0.6.0 weiter (Tool `stage` + Hooks laufen dort mit).
> Dieses Plugin wird deaktiviert — Fixes gehoeren in `plan_follow/plan_stage/`.

Ein Agent arbeitet eine feste Stufenfolge ab. Der Zwang kommt vom System (Stufe + Pflicht-Deliverable +
ausfuehrbares Gate), nicht von einem Rollen-Prompt. Multi-Agent bleibt die Ausnahme (Clean-Context-Review).

## Tool `stage` (ein Dispatcher, deferred)

| op | Wirkung |
|---|---|
| `start` | Task-State gegen Grade anlegen: `task_id`, optional `plan_id` (liest Repo/Pfade/verify und leitet die Grade aus `kind`/`review_profile` ab: full/release/deploy -> L, Bugfix/Feature/Test/Profile -> M, sonst S), `grade` S/M/L, `files`, `globs`, `verify`, `goal`, `repo`; `worktree=true` = eigenes git worktree + Branch `stage/<task_id>` |
| `current` | kompakter Stand: Stufe, Gate, stale, Deliverable, naechster Schritt |
| `next` | prueft den Gate-Stand und liefert `next_op` (`gate`/`advance`), `deliverable` und `next`-Befehl |
| `brief` | schreibt `BRIEFING.md` der aktuellen Stufe und gibt den Text zurueck |
| `gate` | fuehrt das Gate der Stufe aus (Ergebnis + Evidence im State) |
| `advance` | nur bei gruenem Gate und nicht-stale; letzte Stufe -> `done`; `force_reason="..."` erzwingt und loggt (`forced: true`) |
| `back` | eine Stufe zurueck (`reason` noetig), max 2x pro Task; Default `review -> implement`, `target="<stufe>"` fuer jede fruehere Stufe |
| `status` | alle States (Stufe, Gate, stale) + `metrics` (Status-Verteilung, kumulativ `gates_pass`/`gates_fail`/`review_changes`, backs, forced, stale); optional `status=active|done|aborted`, `plan_id=...` filtern |
| `abort` | `reason` noetig; Status `aborted` |
| `review` | erzeugt Delegate-Payload fuer Clean-Context-Review: `delegate_block` (tool_call-Block) + `REVIEW_PROMPT.md` |
| `lesson` | Findings high/medium aus `REVIEW.md` -> `LESSON.md` + `skill_patch`-Text |
| `handoff` | schreibt `HANDOFF.md` (Stand, letztes Gate, naechster Schritt) |
| `cleanup` | entfernt das Worktree + den `stage/...`-Branch eines Tasks (nur nach `done`/`abort`) |
| `restart` | startet einen `aborted`/`done` Task neu (alter Stand unter `archive-<ts>/`, nur nicht bei aktiv) |

Bei allen Ops ausser `start` ist `task_id` optional: ohne Angabe greift der aktive Task aus `active.json`. Der Banner des `pre_llm_call`-Hooks nennt den naechsten Befehl passend zum Gate (`gate` bei offenem/rotem Gate, `advance` bei gruenem Gate).

## Stufen und Gates

| Grade | Stufen |
|---|---|
| S | implement -> verify |
| M | understand -> implement -> verify -> review |
| L | understand -> design -> implement -> verify -> review -> release |

| Stufe | Gate |
|---|---|
| understand | `NOTES.md` vorhanden, nicht leer |
| design | `DESIGN.md` vorhanden, nicht leer |
| implement | nur deklarierte `files`/`globs` geaendert, mindestens eine Aenderung (Working Tree + Commits seit `base_head`) |
| verify | `verify`-Command Exit 0; Evidence (cmd, exit, stdout_tail) im State; Datei-Fingerprint |
| review | `REVIEW.md` mit Verdict `pass` (erste verdict-Zeile gewinnt, auch `Verdict (Runde 2): PASS`) |
| release | verify-Gate gruen + `CHANGELOG.md` geaendert |

Nach einem Gate bricht jede Dateiaenderung den Fingerprint: der State wird `stale`, `advance` ist bis
zum naechsten gruenen Gate blockiert. Hooks (warn-Modus): `pre_llm_call` Banner, `pre_verify` Nudge,
`post_tool_call` setzt `stale` nach Edits.
Die Hooks der P1 blocken nichts (kein Veto): der `pre_verify`-Nudge ist durch `agent.max_verify_nudges`
begrenzt, `post_tool_call` setzt nach Edits nur `stale`. `subagent_stop` sammelt die Review-Antwort eines Subagenten (JSON in `child_summary`) ein und schreibt `REVIEW.md` + `state.review` (nur in Stufe `review`). Seit 0.2.0 ist `post_tool_call` pfad-gescopet:
`stale` nur bei Edits an deklarierten Pfaden im Task-Repo (ohne Pfadangaben in den Args konservativ).
Seit 0.2.0 merkt sich `start` den `base_head` (HEAD beim Start); Gates zaehlen Working-Tree-Aenderungen
UND Commits seit `base_head` — ein Commit vor dem Gate macht `implement`/`release` nicht mehr rot.

## Beispiel: Grade L

```
stage op=start  task_id=l1 grade=L repo=/pfad/zum/repo files=["README.md","CHANGELOG.md"] verify="pytest -q" goal="..."
# understand: NOTES.md in den Task-Ordner schreiben, dann stage op=gate + stage op=advance
# design:     DESIGN.md in den Task-Ordner, dann gate + advance
# implement:  Diff nur in deklarierten Pfaden, dann gate + advance
# verify:     gate fuehrt den verify-Command aus, dann advance
# review:     frischer Kontext schreibt REVIEW.md in den Task-Ordner ("verdict: pass"), dann gate + advance
# release:    CHANGELOG.md aendern, dann gate + advance  ->  done
```

## Konfiguration `.stage.json` (optional, Repo-Root)

| Key | Bedeutung |
|---|---|
| `strictness` | `off` (keine Hooks) · `warn` (Default: Banner/Nudge/stale) · `enforce` (`pre_verify` antwortet `decision: block`) |
| `grade` | Default-Grade fuer `start` ohne `grade` |
| `verify` | Fallback-Verify-Command, wenn der Task keinen hat |
| `skip_paths` | Globs (z. B. `*.lock`, `.stage.json`), die das implement-Gate aus `changed` filtert; eingebaute Defaults fuer Python-Caches (`__pycache__/**`, `*.pyc`, `.pytest_cache/**`, `.ruff_cache/**`, `.mypy_cache/**`) bleiben immer aktiv |


## Worktree-Ownership

`stage(op=start, worktree=true, repo=/pfad)` legt `~/.hermes/plugin-data/agentiker-stage/worktrees/<task_id>` (mit `plan_id`: `<plan_id>__<task_id>`) auf
Branch `stage/<task_id>` (mit `plan_id`: `stage/<plan_id>__<task_id>`) an; `state.repo` zeigt auf das Worktree, `state.main_repo` auf das Original. Gates, Diff
und Fingerprints laufen im Worktree — fremde Aenderungen im Haupt-Repo stoeren den Task nicht. Aufraeumen nach `done`/`abort`:
`stage(op=cleanup task_id=...)` entfernt Worktree + Branch (`git worktree remove`, `git branch -D`); oder manuell
`git -C <main_repo> worktree remove <worktree>` (+ `git branch -d <branch>`).

## Daten

- State + Deliverables: `~/.hermes/plugin-data/agentiker-stage/<plan_id|manual>/<task_id>/`
  (`state.json`, `BRIEFING.md`, `NOTES.md`, `DESIGN.md`, `REVIEW.md`, `HANDOFF.md`)
- Env-Overrides fuer Tests: `STAGE_GATE_DATA_DIR`, `STAGE_GATE_PLANS_DIR`, `STAGE_GATE_VERIFY_TIMEOUT`
- `plan_id`: liest `~/.hermes/plans/<plan_id>.json` nur lesend (Repo, Task-Pfade, verify)

## Install / Tests

```
env -u PYTHONPATH ~/.hermes/hermes-agent/venv/bin/python3 -m pytest tests -q --no-cov
```

Kurzanleitung fuer Agenten: `skills/SKILL.md`. Dogfooding-Config im Repo: `.stage.json` (skip_paths, verify).
