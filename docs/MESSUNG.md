# Messlauf — stage-Plugin (Mehrschritt-Task)

Stand: 2026-12-19, Plugin-Version 0.4.15. Reproduzierbarer Ablauf in einem frischen
Scratch-Repo (`/home/jo/.hermes/cache/scratch/stage_messlauf_run`), kein Produktivprojekt betroffen.

## Aufbau

- Mini-Python-Projekt: `calc.average()` wirft bei leerer Liste `ZeroDivisionError`, `test_calc.py`
  erwartet `0.0` (Seed-Bug).
- Grade M: `understand -> implement -> verify -> review`.
- Review-Antworten werden ohne LLM als `subagent_stop`-JSON mit der Nonce aus `stage(op=review)`
  eingespeist; gemessen wird der Gate-/State-Flow des Plugins, nicht ein Modell-Call.

## Ablauf

1. `start(grade=M, files=[calc.py], verify="python3 -m pytest -q test_calc.py")`, `NOTES.md`, Gate, Advance.
2. Bugfix in `calc.py`, `implement`-Gate, Advance, `verify`-Gate, Advance.
3. `review` liefert Nonce; `subagent_stop` mit `verdict=changes` + 1 Finding -> Review-Gate rot.
4. `back(reason=...)` -> Gates ab `implement` geleert; Fix + Doku, erneut `implement`/`verify`-Gates.
5. Zweites `review` + `subagent_stop` mit `verdict=pass`, `advance` -> `done`.

## Messwerte

- Dauer: 0,97 s; 16 Plugin-Ops inklusive abschliessendem `status` (keine Modell-Latenz).
- Endzustand: `status=done`, `backs=1`, Gates `understand/implement/verify/review=pass`.
- `status`-Metrics am Ende (kumulativ seit 0.4.17): `gates_pass=6`, `gates_fail=1`, `review_changes=1`.
- Tests: 130 passed; Coverage 95 % gesamt (94,7 %; gates 87 %, hooks 89 %, state 91 %, tool 92 %, brief 100 %).

## Ergebnis

Der Mehrschritt-Flow lief deterministisch durch: die Nonce-gebundene Review-Antwort setzte das
Review-Gate auf `fail`, `back` leerte implement/verify/review, der zweite Durchlauf endete mit `done`.
Der Gate-Bypass aus 0.4.1 trat dabei nicht mehr auf.

Befunde fuer die naechste Runde:

1. `verify` mit Python erzeugt `__pycache__/`; ohne `.gitignore`/`skip_paths` blockierte das
   `implement`-Gate mit Offender `__pycache__/` (im Messlauf erst nach `.gitignore` im Initial-Commit
   gruen). Erledigt in 0.4.18: Default-Skips fuer `__pycache__/**`, `*.pyc`, `.pytest_cache/**`,
   `.ruff_cache/**`, `.mypy_cache/**`; `skip_paths` aus `.stage.json` erweitert die Defaults.
2. `metrics` zaehlte nur den Endzustand: das zwischenzeitlich rote Review (`changes`) erschien als
   `review_changes=0`, weil der spaetere `pass` `state.review`/`gates.review` ueberschreibt.
   Erledigt in 0.4.17: `state["counters"]` zaehlt `gates_pass`, `gates_fail` und `review_changes`
   kumulativ (Messlauf jetzt `gates_pass=6`, `gates_fail=1`, `review_changes=1`).
3. Der Messlauf enthielt keinen echten LLM-Reviewer; die Subagent-Antwort wurde simuliert.
