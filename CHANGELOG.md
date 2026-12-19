# Changelog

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
