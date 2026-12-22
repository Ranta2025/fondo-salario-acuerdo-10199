# Specification: salary-fund payment app (Acuerdo 10199/2025)

Local desktop app (Python 3.10+, tkinter, SQLite, openpyxl; internet only to update itself) that distributes the
unexecuted salary fund among workers of a budgeted unit and exports the evidence to Excel.

Legal context: Acuerdo 10199 of the Council of Ministers (Gaceta Oficial Extraordinaria No. 45,
11-Aug-2025) lets budgeted units redistribute unexecuted salary-fund amounts as salary. The
agreement does NOT fix the distribution criteria: each unit approves an internal regulation
(Consejo de Direccion + union + workers assembly). Therefore weights and scales are
configurable settings, never hard-coded constants in calculations.

## Conventions
- Code, identifiers, comments, docs: English. **UI strings: Spanish** (end users are Spanish-speaking), neutral register.
- Money: `decimal.Decimal`, quantized to cents. Never `float` for money.
- Conventional Commits. No AI attribution lines in commits.
- NEVER commit .xlsx/.docx/.csv/.sqlite or any real worker data (names, ID numbers). Tests use synthetic data only.
- Layered: `domain` has no imports from ui/persistence/export. Dependencies point inward.
- TDD: write the failing test first, then the code.

## Layout
```
pyproject.toml            # deps: openpyxl; dev extra: pytest, ruff
src/fondo_salario/
  domain/{models.py,scales.py,calculation.py}
  persistence/sqlite_repo.py
  export/excel_report.py
  importers/table.py       # fixed import/export structure, template, add-only plans
  ui/                      # tkinter; logic in presenters/view-models testable without a display
  update/{manifest,download,install}.py   # releases from GitHub, no tkinter
  __main__.py              # python -m fondo_salario
tests/
```

## Domain model
- `Settings`: `total_amount` (real money to distribute), `months_paid` (int >=1), `expected_days_per_month` (24),
  `weights` {responsibility:0.25, contribution:0.40, time:0.20, seniority:0.15} (must sum to 1.00; «Rafelito 3»),
  `responsibility_bands`, `seniority_bands`.
- `Area(id, name, order)`.
- `Position(id, area_id, name, approved, vacant, temp_vacant, salary, months_unexecuted)`.
- `Worker(id, full_name, national_id, area_id, position_name, salary_group 1..25, seniority_years 0..60,
  days_worked, contribution 1..5, eligible: bool=True)`.
  `days_worked` is the total days worked in the paid period (max = expected_days_per_month * months_paid).

## Calculation (sheet 1: amount per area)
1. `vacancies = vacant + temp_vacant`
2. `unexecuted = vacancies * salary * months_unexecuted` per position; area unexecuted = sum; grand total = sum of areas.
3. `area_pct = area_unexecuted / grand_total * 100` (all percentages must sum to exactly 100; verification).
4. `area_amount = area_pct/100 * settings.total_amount`. Rounded to cents with the **largest-remainder method** so that
   the sum of area amounts equals `total_amount` exactly.
5. If grand_total == 0: every amount is 0 and a warning is produced (no division by zero).

## Calculation (sheet 2: amount per worker)
Each indicator is evaluated 1..5:
- time: `ratio = days_worked / (expected_days_per_month * months_paid)`; `eval = 0` if days_worked == 0 else `clamp(ceil(5*ratio), 1, 5)` (>0-20 % -> 1, >20-40 % -> 2, >40-60 % -> 3, >60-80 % -> 4, >80-100 % -> 5).
- responsibility: salary group (I..XXV, stored as int 1..25) mapped through `responsibility_bands`.
  Default bands (5 equal): 1-5 -> 1, 6-10 -> 2, 11-15 -> 3, 16-20 -> 4, 21-25 -> 5.
- seniority: years mapped through `seniority_bands`. Default («Rafelito 3»): up to 5 years -> 1, 6-10 -> 2, 11-15 -> 3, 16-20 -> 4, more than 20 -> 5.
- contribution: entered by the boss, integer 1..5.

`coefficient = sum(weight_i * eval_i)` (Decimal). Non-eligible workers (`eligible=False`) get coefficient 0 and amount 0.
`worker_amount = coefficient / sum(coefficients of eligible workers in the area) * area_amount`, rounded with
largest-remainder per area so that the worker amounts in an area sum exactly to `area_amount`.
Warnings (never exceptions): area with amount > 0 and no eligible workers (money left undistributed);
weights not summing to 1; worker with missing/invalid data; total distributed != total_amount.
A worker's area comes from `area_id`. Required verification: sum of all worker amounts == total_amount.

## Persistence
One project = one SQLite file (extension `.fsal`). Menu: Load / Save as (single persistent project, autosave). Tables: settings (single row),
areas, positions, workers. Schema version in `PRAGMA user_version` with simple forward migrations.
Repository interface lives in `domain` (a Protocol); SQLite implementation in `persistence`.

## Excel export (openpyxl, values not formulas, A4 landscape, fit to 1 page wide, repeat header rows)
Sheets: `Hoja 1 - Montos por area` (per area: positions with columns 1..10 of the spec in the project README: approved, vacant,
temp vacant, vacant sum, salary, months, unexecuted amount, % of total, amount to pay; area totals; grand total row;
a "check: sum of % = 100" line), `Hoja 2 - Coeficientes` (per worker: name, ID, area, position, the 4 evaluations,
coefficient, area coefficient sum, amount; per-area subtotal; check line), `Pre-nomina` (ALL workers, full name +
national ID + area + amount, 0.00 for those who get nothing, total + check), `Parametros` (settings used, bands, weights, date).
Number format `#,##0.00`. Bold headers, borders, column widths set, no merged-cell tricks beyond titles.

## Importers (read user's own files at runtime; nothing external is stored in the repo)
`importers/table.py` defines ONE fixed structure (see «Fixed-structure import» below); there are no heuristic readers.

## UI (tkinter/ttk, Spanish)
Tabs: Parametros | Areas y cargos | Trabajadores | Resultados. Add/edit/delete dialogs; search + area filter in workers;
Resultados recalculates live and shows warnings in red/amber; buttons "Exportar a Excel", "Importar trabajadores".
Per-area results (% of total, amount to pay) live in «Áreas y cargos» and per-worker results (coefficient, amount to
collect) in «Trabajadores»; «Resultados» only shows one totals table for each of the two plus the balance verdict.
Confirm before deleting. Deleting an area with workers is blocked or reassigns (ask). Keyboard-friendly, works at 1366x768.
Packaging notes (PyInstaller one-file for Windows) go in README.

## Rules added by «Rafelito 3» (iteration 3)
- `eligible` («derecho a cobro») defaults to **False** for new and imported workers; only workers who cover the
  vacant position's tasks are marked. Workers without the right get 0.00 and their data is not validated.
- Contribution grade 1 means *no bonus*: the worker is excluded from the distribution (0.00) and does not dilute the others.
- If nobody has the right to collect the results explain it (`no_eligible`).

## Fixed-structure import (iteration 6)
One predefined structure, identical to the tables of the program; the file must comply or the import is refused.
- Sheets «Trabajadores» (Nombre y apellidos, Carné de identidad, Área, Cargo, Grupo, Antigüedad, Días, Contribución,
  Derecho a cobro) and «Áreas y cargos» (Área, Cargo, Aprobadas, Vacantes, Temporales, Vacantes a distribuir, Salario,
  Meses). Titles must be in row 1 (order free); a workbook with a single sheet may name it freely; CSV uses the same titles.
- Missing columns -> `ImportFormatError` (message lists them). Invalid rows -> «Fila N: …» errors, the rest is imported.
- Add-only: worker identity = ID else normalized name; position = area + normalized name; unknown area for a worker ->
  row skipped with reason. Existing records are never changed. `Controller.plan_*_import(path)` + `apply_*_import(plan)`.
- The Excel report ends with the same two sheets (`add_data_sheets`), and `write_template` writes them empty with an
  «Instrucciones» sheet; export -> import round trip is covered by tests.

## «Rafelito» specifications (iteration 7)
- Areas and positions table: area rows show the subtotal of their positions and a fixed TOTAL row sums every
  numeric column except the months (`structure_totals`).
- Workers tab: grouped by area; each area row shows the sum of the individual coefficients (`coefficient_sums`) and each
  worker its own coefficient.
- Results: «Diagnóstico (Word)…» (`export/diagnostic.py`, `Controller.export_diagnostic`) writes a `.docx` without extra
  dependencies: date, standard introduction, approved/vacant/temporary staffing, % that the vacancies (permanent +
  temporary) represent of the approved staff, vacancy list, real amount and number of beneficiaries (workers who
  collect more than 0), beneficiaries by area with subtotals, conclusion and three signature lines.

## «Mejoramiento necesario» specifications (iteration 8)
- Parámetros shows «Meses a pagar» and «Días esperados por mes»; both are editable and persist in `Settings`
  (`months_paid`, `expected_days_per_month`).
- Workers: a new worker's «Días» is prefilled with `months_paid × expected_days_per_month` from Parámetros and stays
  editable; editing a worker keeps the stored `days_worked`. An imported worker with a blank «Días» takes the same
  default; a value in the file is respected. Without a default (direct `read_workers` call) the column is required.
  The rule lives in `Settings.default_days`; `read_workers` rejects a `default_days` outside 0..10000.
  Changing `months_paid` or `expected_days_per_month` (when the product changes) updates every worker whose
  `days_worked` still equals the old default; a manually changed value is kept (`Controller.save_settings`).
- Results (step 4): everything the screen shows is in the Excel report's «Totales» sheet, print-ready (A4): the two
  totals tables, the summary line (A distribuir / Repartido / Cobran / verdict) and the observations block. The summary
  and observations text come from `domain.totals.results_summary` and `messages.describe_observations`, shared by the
  screen and the report.

## Single persistent project (iteration 9)
- Startup with no argument opens the app's one project without any dialog: the last project loaded with «Cargar
  proyecto…» if its file still exists, else `<app data dir>/fondo-de-salario.fsal`, created automatically on first
  run. App data dir: `%APPDATA%\FondoSalario` on Windows, `$XDG_DATA_HOME/fondo-salario` (or
  `~/.local/share/fondo-salario`) elsewhere; `FONDO_SALARIO_DATA_DIR` overrides it (used by tests).
- Projects open with `ProjectStore(path, autosave=True)`: every change is committed immediately, closing never asks to
  save and there is no «Nuevo proyecto» action. «Guardar una copia…» remains for backups and the next period;
  «Guardar»/Ctrl+S still applies typed Parámetros values.
- «Cargar proyecto…» (toolbar and Archivo) opens an existing `.fsal` and remembers it in `proyecto.txt` under the app
  data dir; later launches open that same file. A path argument on the command line opens that file for the session
  without changing the remembered one. Reading the pointer is fault tolerant (an unreadable or corrupt pointer falls
  back to the app's own project) and writing it is best effort (a failed write never stops the loaded project from
  opening).

## App identity, package and user guide (iteration 10)
- Icon assets live in `src/fondo_salario/assets/` (`icon.png` 256 px and multi-size `icon.ico`), generated by
  `packaging/make_icon.py` with the app palette (Pillow is a development tool, not a runtime dependency).
  `App` sets the window/taskbar icon (`iconphoto` with the PNG and, on Windows, `iconbitmap` with the ICO) from
  `asset_path`, which resolves the package folder or PyInstaller's `_MEIPASS`.
- Palette and ttk styles are centralized in `ui/theme.py`: warm cream background, deep teal primary, amber accent,
  with sizes that follow the text size (iteration 11).
- The complete end-user manual is `docs/GUIA_DE_USO.md`; `packaging/build_guide.py` renders it to
  `docs/Guia_de_uso.pdf` with the palette. The Windows package includes `Guia de uso.pdf` next to `LEEME.txt` and the
  PyInstaller build bundles the assets (`--add-data`, and `--icon` in the Windows workflow).
- Local untracked working folders: `documentos/` (reference documents) and `proyectos/` (`.fsal` samples/backups).

## Comfort, safety and updates (iteration 11)
- `ui/app.py` is only the window; each step lives in `ui/tabs/`, shared pieces in `ui/widgets.py`, field parsing in
  `ui/values.py`. Bars wrap to a second line instead of cutting buttons (`FlowBar`); lists keep selection, open areas
  and position after a change.
- Text size: `ui/preferences.py` (`preferencias.json`), limited to the sizes that leave room for the tables on the
  screen (`theme.text_sizes_that_fit`).
- Every user action is one transaction and one undo step (`Controller._action`, 30 steps, in memory).
- `persistence/safety.py`: one copy per day and project in `<app data dir>/copias`, the last 20. If the app's own project
  cannot be read it is renamed (`-dañado-…`), never deleted, and the newest copy is used.
- Amounts: `domain/money.py` reads «15,000» as fifteen thousand; the form and the import share the limits in `models.py`.
- One window at a time (`ui/system.SingleInstance`). Unexpected failures are explained and written to `errores.log`.
- Updates: `https://github.com/<repo>/releases/latest/download/update.json` with `version`, `url`, `sha256`, `size` and
  `notes`. **Installed programs depend on this file name, its keys, the package layout** (`FondoSalario/` with
  `FondoSalario.exe` and `_internal/`) **and `--apply-update FOLDER PROGRAM PID`** in the new executable. Packages are
  accepted only over HTTPS from this repository's releases and with the published SHA-256.
- The downloaded version installs itself: it waits for the old process, copies next to the old files, swaps by renaming
  and puts the old version back on any failure. Other files in the folder are left alone. `packaging/test_update.ps1`
  exercises this in CI with the real executable.
- `packaging/release.py` checks tag == `__version__` and writes `update.json` from `CHANGELOG.md`; the release is a draft
  until both files are uploaded.
