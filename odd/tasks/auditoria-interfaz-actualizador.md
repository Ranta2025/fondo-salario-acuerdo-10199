# Feature: auditoria-interfaz-actualizador

Objective: audit and fix bugs and performance, make the interface comfortable for an elderly user, add an in-app updater
fed by GitHub Releases, then publish the release. Branch `feat/auditoria-actualizador`; delivery `single-pr` style
fast-forward to main (the user authorized the release). Runner: `xvfb-run -a .venv/bin/pytest -q`, `ruff check src tests`.

## Specs
- S1 «hazle una auditoria bugs y problemas en rendimiento y arreglalos».
- S2 «la interfaz el icono todo te doy autorizacion de que la mejores y la pongas mas comoda es para una persona mayor y
  organices lo mas comodo todo».
- S3 «habilitale a la aplicacion un lugar para actualizar como la del inportor que sea desde los release de github»
  (assumption: «inportor» = the project `el-impostor`, whose app reads `releases/latest/download/update.json`, verifies
  the SHA-256 and installs).
- S4 «cuando termines revisa todo y sube el release».

## Tasks
- [x] T1 (S1) Storage: atomic changes, one commit per action, undo, safe copies, clear errors — inline (6554112)
- [x] T2 (S1) Money and form validation, observation text, duplicate areas, cached calculation, lazy openpyxl — inline (6554112)
- [x] T3 (S3) Updater core: manifest, resumable verified download, two-step install with rollback — inline (bb286fb)
- [x] T4 (S2) Interface: text size, fewer buttons, wrapping bars, tables, undo, help, icon — inline (2394842)
- [x] T5 (S3) Update window, startup check, release workflow (draft, manifest, real Windows update test) — inline (2394842, 644fa58)
- [x] T6 (S2, S4) Guide, README, SPEC, changelog; full verification; review; release

## Log
- L1 (2026-12-22, verbatim): «busca en engram informacion de este repo hazle una auditoria bugs y problemas en rendimiento
  y arreglalos yo te autorizo y la interfaz el icono todo te doy autorizacion de que la mejores y la pongas mas comoda es
  para una persona mayor y organices lo mas comodo todo en si, cuando termines revisa todo y sube el release y tambien
  habilitale a la aplicacion un lugar para actualizar como la del inportor que sea desde los release de github , empieza»
- L2 Audit evidence (baseline 193 tests green):
  - `parse_decimal("15,000")` -> 15.000 (the importer reads 15000); `inf` accepted; `nan` raises InvalidOperation.
  - «Vaciar…» promises «cierre sin guardar» but projects autosave: the data was lost for good.
  - `area_without_money` observation prints «sus revise sus datos trabajadores».
  - One commit per row: clearing 500 workers 1675 ms, right to collect for all 422 ms; an import that fails stays half done.
  - Form accepts data the import refuses (vacancies over approved; 12 vs 120 months); two areas may share a name and the
    worker form then assigns the wrong one.
  - Errors inside callbacks are invisible in the windowed exe; two open windows overwrite each other.
  - Half of the start-up import time is openpyxl. `__version__` said 0.1.0 while v0.3.0 was released.
- L3 Result with 500 workers (before -> after): change months 276 -> 15 ms, right to collect for all 422 -> 19 ms, clear
  1675 -> 9 ms. 325 tests green locally (4 parallel shards) and `ruff` clean.
- L4 First Windows run failed only in a test that deleted an open project file; the test now blocks the pointer another way.
- L5 Native review: the whole branch exceeds the reviewer budget, so it was split by commit (storage, updater, CI) plus a
  slice with the window lifecycle; the step tabs were checked with tests and screenshots only.
- L6 Reviews by slices (storage, updater, publishing, window, tabs, corrections): all approved. Two required a correction:
  the download could go on for ever with a file shorter than announced, and opening a project while the program was open
  was ignored in silence. The useful advisory findings were fixed too (59c4f4f and the two commits before it).
- L7 A project created with the code of v0.3.0 gives byte-identical amounts with v0.4.0.
- L8 The random Tk failures on GitHub's Windows machines were `init.tcl: permission denied`; the tests now retry that case.
