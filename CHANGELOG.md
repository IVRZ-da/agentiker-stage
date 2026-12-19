# Changelog

## [Unreleased]

Doku: README-Abschnitt `Beispiel: Grade L` (6-stufiger L-Ablauf, kein Code).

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
