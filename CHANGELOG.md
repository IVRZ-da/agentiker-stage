# Changelog

## [0.4.21] — 2026-12-20

### Zusammenarbeit mit plan_follow (Phase 1, Bruecke)

- `pre_llm_call` (Banner): eigenes Banner entfaellt, wenn der State eine `plan_id` traegt —
  dort zeigt der plan_follow-Banner die Stage-Zeile. Manuelle States (plan_id None) behalten
  es; `pre_verify` bleibt fuer alle aktiv.
- Grade S Auto-Advance: ein gruenes Gate fuehrt automatisch zur naechsten Stufe (nach dem
  `verify`-Gate also direkt `done`). M/L bleiben manuell. `op=gate` liefert zusaetzlich
  `auto_advanced`, `task_status` und `stage` (nach dem Auto-Advance); das BRIEFING wird
  aktualisiert.
- Tests: tests/test_p6_auto_advance.py (5), test_hooks.py +3; bestehende S-Flow-Tests auf
  Auto-Advance bzw. die manuelle M-Stufe umgestellt. Suite: 145 passed.

## [0.4.20] — 2026-12-19

### Abschluss der Restpunkte-Serie 0.4.17–0.4.20
- Volle Suite grun (137 Tests), Coverage 95 % gesamt (94,7 %); unabhaengiges Gesamt-Review ueber 0.4.16..HEAD.
- `docs/MESSUNG.md` mit kumulativen Metrics aktualisiert (`gates_pass=6`, `gates_fail=1`,
  `review_changes=1`, Dauer 0,97 s), Messlauf-Befunde 1 und 2 als erledigt markiert.
- Live-Deploy 0.4.20 (`plugin-deploy stage`), Live-Version geprueft.

### Gesamt-Review-Befunde eingearbeitet
- Default-Skips greifen auch verschachtelt (`**/__pycache__/**`, `**/.pytest_cache/**` u. a.) und
  werden im Fingerprint/stale-Pfad fuer changed_paths, globs und files angewandt; `.ruff_cache`/
  `.mypy_cache` stehen auch in `tree_skip`; `collect_diff` filtert Cache-Dateien aus dem Review-Diff.
- Counter-Migration: erster `bump_counter` seedet Legacy-Bestand aus `gates`/`review`; leere oder
  fehlende `counters` fallen weiter auf die Legacy-Ableitung zurueck; ungueltige Counter-Werte
  lehnt `validate_state` ab (Status crasht nicht mehr an kaputten States); unbekannte Counter-Keys
  werden ignoriert statt den State unbedienbar zu machen.
- `force_reason` zaehlt nicht mehr als `gates_pass` (forced bleibt eigener Zaehler); Review-Gate-Zaehlung
  ist idempotent ueber `review_counted` (REVIEW.md-Digest + Verdict): Hook→`op=gate` und wiederholte
  Gate-Laeufe auf unveraenderter REVIEW.md zaehlen einmal, neuer Review-Inhalt zaehlt neu; `op=gate`
  auf der Review-Stufe setzt `state.review` und `review_changes`.
- Hooks (`on_post_tool_call`, `on_pre_verify`) wenden denselben Skip-Filter an: Edits an Cache-Pfaden
  machen nicht stale und loesen keinen enforce-Block aus.

## [0.4.19] — 2026-12-19

### Review-Testluecken geschlossen
- `test_subagent_stop_parallel_nonce`: zwei aktive Review-Tasks mit unterschiedlichen Nonces; die
  Antwort trifft nur den passenden Task, falscher Nonce wird ignoriert.
- `test_review_pass_keeps_stale`: ein `pass` ueber `subagent_stop` raeumt ein vorhandenes `stale` nicht weg.
- `test_gate_verify_detects_change_during_run`: Dateiaenderung waehrend des verify-Subprozesses wird rot.
- `test_cleanup_branch_error`: `branch -D`-Fehler meldet `ok=false` und laesst `worktree_branch` stehen.

## [0.4.18] — 2026-12-19

### Default-Skip-Paths fuer Python-Caches
`gates.load_config` liefert immer `DEFAULT_SKIP_PATHS` (`__pycache__/**`, `*.pyc`, `.pytest_cache/**`,
`.ruff_cache/**`, `.mypy_cache/**`); `skip_paths` aus `.stage.json` erweitert die Liste statt sie zu
ersetzen. Damit blockiert `verify` mit Python das `implement`-Gate nicht mehr ueber erzeugte Cache-
Verzeichnisse. Regressionstests: `test_default_skips_ignore_pycache`,
`test_config_skip_paths_extends_defaults`.

## [0.4.17] — 2026-12-19

### Kumulative Metrics in `status`
`state["counters"]` zaehlt `gates_pass`, `gates_fail` und `review_changes` als Ereignisse ueber den
ganzen Task (Gate-Laeufe, force-Advance, Review-Verdicts ueber `subagent_stop`). Ein spaeterer
gruener Gate-Lauf oder Review-`pass` ueberschreibt rote Zaehler nicht mehr. Legacy-States ohne
`counters` werden weiterhin aus Gates/Review abgeleitet. Regressionstest:
`test_status_metrics_counts_history`.

## [0.4.16] — 2026-12-19

### Abschluss der Haertungs-Serie 0.4.1–0.4.16
Volle Suite gruen (119 Tests), Coverage 94 % gesamt, Gesamt-Review ueber den Diff seit 0.4.0.

### Review-Befunde eingearbeitet
- `subagent_stop`: Review-Gate unter `update_state`, Fingerprint bei `pass` gesetzt, `stale` bleibt erhalten.
- `gate`: Verify laeuft ausserhalb des State-Locks; Fingerprint-Vergleich erkennt Dateiaenderungen waehrend
  und nach dem Gate (Gate wird rot statt still gruen).
- RMW-Lock konsequent: `current`, `review`, `cleanup`, `post_tool_call`, `subagent_stop`; eindeutige
  Tmp-Namen und Lock fuer `active.json`/`sessions.json`.
- `restart`: Rollback bei Fehlstart, eindeutige Archivnamen, Cleanup alter Worktrees bei `worktree=true`.
- `back`: entfernt `REVIEW.md` sowie `pending_review`/`review`, damit alte Verdicts nicht wieder gruen werden.
- `status` liest alle States (kein 50er-Limit vor Filter/Metrics); `cleanup` prueft `branch -D`-Returncode;
  `load_state` validiert IDs vor dem Dateizugriff, `validate_ids` lehnt Whitespace ab.

## [0.4.15] — 2026-12-19

### Messlauf Mehrschritt-Task
`docs/MESSUNG.md`: reproduzierbarer Grade-M-Lauf (Seed-Bug, rotes Review mit Nonce, `back`, zweiter
Durchlauf bis `done`) inklusive Messwerte und abgeleiteter Befunde.

## [0.4.14] — 2026-12-19

### plan_follow-Bruecke (Plan-Task -> Grade) + Metrics in `status`
Bei `start(plan_id=...)` ohne explizite Grade leitet `_grade_from_plan_task` die Grade aus `kind` und
`review_profile` ab (full/release/deploy -> L, Bugfix/Feature/Test/Profile -> M, sonst S); Antwort enthaelt
`grade_source`. `stage(op=status)` liefert `metrics` ueber die gefilterte Auswahl (Status-Verteilung, Gates
pass/fail, backs, forced, stale, review_changes). Regressionstests: `test_start_from_plan_maps_grade`,
`test_status_counts_metrics`.

## [0.4.13] — 2026-12-19

### op `next` + deliverable/next in advance/back
`stage(op=next)` liefert in einem Call Gate-Stand, `deliverable`, `next_op` (`gate`/`advance`) und den
konkreten `next`-Befehl (mit `task_id`). `advance` und `back` geben zusaetzlich `deliverable`, `next` und
`next_op` zurueck; `current` nutzt denselben `_next_hint`. Regressionstests:
`test_next_op_gate_pass_suggests_advance`, `test_advance_returns_deliverable_next`.

## [0.4.12] — 2026-12-19

### Companion-Skill, .stage.json, Schema-Text, Testluecken
`skills/SKILL.md` (Kurzanleitung), `.stage.json` im Repo (strictness, verify, skip_paths) und
aktualisierte Schema-Beschreibung. Tests fuer `register()` (Tool + alle vier Hooks) und die Config:
`test_register_registers_all_hooks`, `test_stage_json_valid`.

## [0.4.11] — 2026-12-19

### start meldet unbekannten Plan-Task, Fingerprint skippt Build-Dirs, History normalisiert
`op=start` mit `plan_id` bricht ab, wenn die `task_id` nicht im Plan steht (vorher still leere Defaults).
`tree_fingerprint` ueberspringt `.git`, `node_modules`, `.venv`, `venv`, `__pycache__`, `.pytest_cache`
beim Glob-Scan. Alle History-Eintraege haben ein Schema (`at, by, from, to, reason`), Legacy-Eintraege
werden beim Laden/Speichern normalisiert (`add_history`). Regressionstests:
`test_start_unknown_plan_task_error`, `test_tree_fingerprint_skips_git`, `test_history_entries_normalized`.

## [0.4.10] — 2026-12-19

### RMW-Lock fuer State-Updates + status-Filter
`update_state(plan_id, task_id, mutate)` in `state.py` haelt den Task-Lock ueber load -> mutate -> atomarem
Write (kein verlorenes Update mehr bei parallelen Aufrufen). `gate`, `advance`, `back` und `abort` laufen
darueber. `stage(op=status)` filtert optional per `status=active|done|aborted` und `plan_id`.
Regressionstests: `test_update_state_locked`, `test_status_filter`.

## [0.4.9] — 2026-12-19

### verify-Ausfuehrung: Prozessgruppe, Logdatei, Dauer, Timeout pro Aufruf
`_verify_gate` startet den Command als eigene Prozessgruppe (`start_new_session`), schreibt stdout+stderr
nach `VERIFY.log` im Task-Ordner, misst `duration_s` und liefert `log`/`duration_s` in der Evidence. Der
Timeout kommt pro Aufruf aus `STAGE_GATE_VERIFY_TIMEOUT` (Fallback `GATE_TIMEOUT_S`); bei Ablauf wird die
ganze Prozessgruppe mit SIGKILL beendet. Regressionstests: `test_verify_kills_process_group`,
`test_verify_writes_log_and_duration`.

## [0.4.8] — 2026-12-19

### op `restart` fuer abgebrochene/erledigte Tasks
`stage(op=restart)` archiviert den alten Task-Ordner nach `archive-<ts>/` und startet den Task mit altem
grade/files/globs/verify/repo/goal neu (nur wenn Status nicht `active`). Regressionstest:
`test_restart_op_after_abort`.

## [0.4.7] — 2026-12-19

### Worktree-Hygiene: sanitisierte IDs, Branch mit plan_id, op `cleanup`
`task_id`/`plan_id` werden validiert (keine Pfadtrenner, kein `.`/`..`); `plan_id` ebenso beim Plan-Load.
Worktree-Name und Branch sind `<plan_id>__<task_id>` (bzw. `<task_id>` ohne Plan) — zwei Plans mit gleicher
Task-ID kollidieren nicht mehr. Neuer op `cleanup` entfernt Worktree und `stage/...`-Branch (nur nach
`done`/`abort`, aktiv -> Fehler). Regressionstests: `test_worktree_branch_uses_plan_id`,
`test_task_id_traversal_rejected`, `test_cleanup_op_removes_worktree`.

## [0.4.6] — 2026-12-19

### Release-Gate prueft verify-Freshness
`run_gate` haengt bei gruenem Gate den Datei-Fingerprint an den Gate-Eintrag. Das Release-Gate vergleicht
diesen mit dem aktuellen `tree_fingerprint`: weicht er ab (Datei nach verify geaendert) oder fehlt er, ist
das Gate rot ("verify-Evidence veraltet"). Regressionstest: `test_release_gate_rejects_stale_verify`.

## [0.4.5] — 2026-12-19

### subagent_stop: Nonce-Korrelation, robustes JSON, Review-Gate im Hook
`op=review` erzeugt eine Nonce (`pending_review.nonce`), gibt sie im Prompt und `REVIEW_SCHEMA` vor.
`subagent_stop` akzeptiert nur eine Antwort mit passender Nonce (kein Treffer -> ignoriert) und waehlt den
Task aus Session-Bindung + allen aktiven Tasks. `_extract_review` sucht per `raw_decode` das letzte gueltige
JSON-Objekt (Codefences/Text tolerant). Nach dem Schreiben von `REVIEW.md` laeuft `check_gate("review")` und
der Gate-Status steht sofort im State (`pending_review` wird geleert). Regressionstests:
`test_subagent_stop_requires_nonce`, `test_extract_review_fenced`, `test_subagent_stop_runs_review_gate`.

## [0.4.4] — 2026-12-19

### Session-Scoping + mehrere aktive Tasks
Tool-Aufrufe binden `conversation_id`/`session_id` an den Task (`sessions.json` neben `active.json`,
`bind_session`). Hooks (`pre_llm_call`, `pre_verify`, `post_tool_call`, `subagent_stop`) waehlen darueber den
Task; `post_tool_call` iteriert zusaetzlich ueber alle aktiven States (`active_states`) und markiert per
Pfad-Scoping nur den passenden Task stale. Regressionstests: `test_hooks_session_scoped`,
`test_multi_active_selection`.

## [0.4.3] — 2026-12-19

### Default-Task aus active.json + Banner nennt den richtigen naechsten Befehl
Alle Ops ausser `start` nehmen ohne `task_id` den aktiven Task aus `active.json` (Plan-ID passend zum
Pointer). Banner/naechster Schritt: `stage op=advance task_id=...` bei gruenem Gate, sonst
`stage op=gate task_id=...`. Regressionstests: `test_ops_default_to_active_task`, `test_banner_next_command`.

## [0.4.2] — 2026-12-19

### Review-Diff enthaelt untracked Dateien
`collect_diff` (op `review`) haengt die untracked (nicht ignorierten) Dateien per `git diff --no-index`
an den Diff. Vorher fehlten neue Dateien im Review, obwohl `changed_paths` sie listete. Regressionstest:
`tests/test_gates.py::test_collect_diff_includes_untracked`.

## [0.4.1] — 2026-12-19

### `back` leert Gates ab Zielstufe
`stage(op=back)` verwirft die Gate-Eintraege ab der Zielstufe (implement, verify, review ...). Vorher
blieben alte `pass`-Eintraege stehen, `advance` sprang ohne neuen Gate-Lauf durch implement und verify.
Regressionstest: `tests/test_p2.py::test_back_resets_gates`.

## [0.4.0] — 2026-12-19

### Repo-Config `.stage.json` + strictness
Optional im Repo-Root: `strictness` (`off|warn|enforce`), `grade` (Default), `verify` (Fallback), `skip_paths`
(Globs, die das implement-Gate ausfiltert). Default `warn`. `enforce`: `pre_verify` antwortet
`{"decision": "block", "reason": ...}` statt `continue`. `off`: keine Hooks (kein Banner, kein Nudge, kein stale,
kein subagent_stop). `stage(op=advance, force_reason="...")` ueberspringt offenes/rotes Gate oder stale und loggt
`forced: true` + History-Eintrag `by: force`.

### subagent_stop-Hook: Review-Ergebnis automatisch einsammeln
Ist der aktive Task auf Stufe `review`, liest der Hook die Subagent-Antwort (`child_summary`) auf ein JSON-Objekt
mit `verdict` (pass|changes) und `findings`, schreibt `REVIEW.md` (canonical `## Verdict: ...`, Findings als
`- file:line [severity] text`) und `state.review = {verdict, findings, source, at}`. Nicht-JSON und andere Stufen
werden ignoriert. `provides_hooks` um `subagent_stop` ergaenzt.

### op `lesson`
`stage(op=lesson)` uebernimmt Findings high|medium aus `REVIEW.md` nach `LESSON.md` und liefert den
`skill_patch`-Text (`## Lessons (<task_id>)`) zur Uebernahme ins Skill; low-Findings fallen raus.

### Tests/E2E
`tests/test_p4.py`: Config-Fallbacks, skip_paths, strictness warn/enforce/off, force_reason, subagent_stop
(changes/pass/non-JSON/andere Stufe), lesson-Filter, E2E plan_id+worktree+review. Gesamt 89 Tests.

## [0.3.0] — 2026-12-19

### op `review`: Delegate-Payload fuer Clean-Context-Review
`stage(op=review)` baut aus State + Diff (`gates.collect_diff`, base_head..Working Tree, max 4000 Zeichen,
`truncated`-Flag) einen fertigen `delegate_task`-Aufruf: Rueckgabe `delegate_block` (tool_call(...) mit
goal/context/output_schema verdict+findings), `files`, `diff_bytes`, `truncated`, Pfad zu `REVIEW_PROMPT.md`.
Der Lead feuert den Block selbst ab (das Plugin startet keine Subagenten).

### Worktree-Ownership pro Task
`stage(op=start, worktree=true, repo=...)` legt `git worktree` unter `data_dir()/worktrees/<task_id>` (Branch
`stage/<task_id>`) an, `state.repo` zeigt aufs Worktree (`main_repo` = Original, `base_head` = HEAD). Gates, Diff
und Fingerprint laufen im Worktree — fremde Aenderungen im Haupt-Repo blocken den Task nicht mehr. Aufraeumen:
`git -C <main_repo> worktree remove <worktree>` + `git branch -d stage/<task_id>`. Fehler ohne Repo/Commit.

### Seed-Bug-Test (live, frischer Reviewer, deepseek-v4.1-flash)
- Seed-Bug (Leer-Guard in `average()` entfernt, Docstring verspricht 0.0): verdict `changes`, 1 high-Finding
  `calc.py:6`, 7,5 s / 2 API-Calls — Bug gefangen.
- Sauberer Diff (nur Docstring-Beispiel): verdict `pass`, 0 Findings, 21,9 s / 4 API-Calls — keine Erfindungen.
Nachweis: `~/.hermes/plugin-data/agentiker-stage-manuell/p3-seedbug/{result.json,result_clean.json}`.

## [0.2.0] — 2026-12-19

### Base-Commit-Tracking (Befund aus der P1-Abnahme)
`stage(op=start)` merkt sich `base_head` (HEAD beim Start). Gates zaehlen Working-Tree-Aenderungen UND
Commits seit `base_head` (`git diff base_head..HEAD`): ein Commit vor dem Gate macht `implement`/`release`
nicht mehr rot („keine Aenderung im Repo"), Evidence bleibt auch nach Commit stabil. States ohne
`base_head` verhalten sich wie 0.1.x.

### `back` mit Zielstufe + toleranter Verdict-Parser
`stage(op=back, reason=...)` springt standardmaessig von `review` direkt nach `implement`
(`target="<stufe>"` erlaubt jede fruehere Stufe); Limit bleibt 2 pro Task. Review-Gate: erste Zeile mit
`verdict`-Token gewinnt, auch „Verdict (Runde 2): PASS" — Regex `verdict[^\n]{0,40}?(pass|ok|approved|changes|...)`.

### post_tool_call-Hook pfad-gescopet
`stale` wird nur gesetzt, wenn der Edit einen Pfad im Task-Repo und (falls deklariert) einen deklarierten
Pfad trifft; Edits in anderen Repos/Task-Ordnern (z. B. fremde Sessions) bleiben folgenlos.
Ohne Pfadangaben in den Args konservativ (P1-Verhalten).

### Doku
README-Abschnitt `Beispiel: Grade L` (6-stufiger L-Ablauf); Op-Tabelle um `back`+, `target`, Pfad-Scoping
und `base_head` ergaenzt. Tests: `tests/test_p2.py` (18 neue Tests).

## [0.1.1] — 2026-12-19

### `stage` op `back` (Befund aus dem P1-Abnahmelauf)

Beim M-Task meldete das Review-Gate `verdict: changes` (Finding high: der neue Test war tautologisch) —
die Stufe blieb danach auf `review` stehen, weil es keinen Rueckweg gab. Neu:
`stage(op="back", reason="...")` setzt die Stufe um eins zurueck (`review -> implement`), max. 2x pro Task
(`backs` im State, `history`-Eintrag mit Grund). Tests in `tests/test_stage_tool.py`.

## [0.1.0] — 2026-12-19

### P1 — Plugin-Kern

- Dispatcher `stage` mit den Ops `start`, `current`, `brief`, `gate`, `advance`, `status`, `abort`, `handoff`.
- State-Layer: Stufen-State-Machine (Grade S/M/L), atomares Schreiben (tmp + os.replace), flock-Lock,
  Validierung mit klaren Fehlermeldungen bei Korruption.
- Gate-Runner: `understand` (NOTES.md), `design` (DESIGN.md), `implement` (nur deklarierte Pfade),
  `verify` (verify-Command, Exit-Code + Evidence), `review` (REVIEW.md mit Verdict), `release`
  (verify gruen + CHANGELOG geaendert). Datei-Fingerprint erkennt stale-Evidence; `advance` blockt bei
  rotem Gate oder stale.
- Hooks (warn-Modus): `pre_llm_call` Banner (<= 80 Token), `pre_verify` Nudge (nur wenn geaenderte Pfade
  deklariert sind und das Gate offen ist), `post_tool_call` markiert nach Edits den State als stale.
- Tests: State-Maschine, Gates inkl. Negativfaelle (rot, stale, Pfad-Ausbruch, fehlende Evidence),
  Dispatcher-Flow, Hooks, Latenz.
