---
name: agentiker-stage
description: "Stage-Gate-Plugin stage: Stufen, Gates, Briefing, Review."
---

# agentiker-stage — Bedienung (Tool `stage`)

Ein Dispatcher, deferred. Alle Ops ausser `start` nehmen ohne `task_id` den aktiven Task aus
`active.json` (gebunden per `conversation_id`/`session_id`).

## Ablauf

1. `stage(op=start task_id=... grade=S|M|L repo=... files=[...] verify="..." goal="...")`
   Optional `plan_id=<plan>` (liest Repo/Pfade/verify aus dem Plan-Task) und `worktree=true`.
2. Je Stufe Deliverable schreiben, dann `stage(op=gate)`; bei `status=pass` und nicht `stale`
   `stage(op=advance)`.
   - `understand` -> `NOTES.md`, `design` -> `DESIGN.md` im Task-Ordner
   - `implement` -> nur deklarierte `files`/`globs` geaendert (Working Tree + Commits ab `base_head`)
   - `verify` -> `verify`-Command Exit 0 (Evidence + `VERIFY.log`, Timeout per `STAGE_GATE_VERIFY_TIMEOUT`)
   - `review` -> `stage(op=review)` liefert `delegate_block` + Nonce; Subagent-Antwort (JSON mit `nonce`)
     wird per `subagent_stop` automatisch zu `REVIEW.md` + Gate-Status
   - `release` -> CHANGELOG.md geaendert und verify-Evidence frisch (gleicher Fingerprint)
3. Rot: Ursache fixen und Gate neu; `back(reason=...)` (max 2x) leert die Gates ab Zielstufe.
4. Ende: `cleanup` (entfernt Worktree + Branch nach `done`/`abort`), `restart` (archiviert alten Stand),
   `status` (Filter `status=...`, `plan_id=...`), `handoff`, `lesson`.

## Hooks (warn-Modus, `.stage.json` -> `strictness`)

- `pre_llm_call`: ein-Zeilen-Banner mit naechstem Befehl
- `pre_verify`: Nudge (bei `enforce` block)
- `post_tool_call`: markiert passenden Task `stale` (Pfad-Scoping, alle aktiven Tasks)
- `subagent_stop`: uebernimmt Review-Antwort mit passender Nonce

## Fallen

- `implement` prueft den ganzen Working Tree; fremde Aenderungen vorher committen oder `worktree=true`.
- `advance` verweigert bei rotem Gate oder `stale`; `force_reason="..."` erzwingt mit History-Eintrag.
- `back` setzt Gates ab Zielstufe zurueck; `verify` muss danach neu laufen.
- CHANGELOG vor `verify` aendern, sonst ist die verify-Evidence im `release`-Gate veraltet.
- IDs (`task_id`, `plan_id`) duerfen keine Pfadtrenner enthalten.

Details: `README.md` im Plugin-Repo.
