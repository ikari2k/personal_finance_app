# CLAUDE.md

Guidance for Claude Code when working in this repository. User-facing docs live in `README.md`;
the phased plan and finalized schemas live in `docs/implementation-plan.md`. Area-specific rules
live in `.claude/rules/` (see "Area rules" below).

## What this is

A local, single-user personal finance tracker. No login, no database, no bank APIs, no network
beyond `localhost`. All data is plain files: CSV ledger + TOML config. The app is the sole writer
of those files; hand-editing while it runs is unsupported.

Stack: Python 3.11+ / FastAPI, Jinja2 + HTMX (minimal JS), CSV/TOML storage, `uv`, Pico.css
(classless) + vendored JetBrains Mono + vendored Lucide icons. All planned phases (0–6) are done;
work now is incremental features/fixes.

**Work in small, separately-verifiable units.** Verify, then update this file (or the matching
rule file) and the plan doc if the change alters an invariant or convention — don't append
changelog prose.

## Commands

```
uv sync                                    # install deps
uv run uvicorn app.main:app --reload       # dev server
uv run pytest                              # full test suite
uv run pytest tests/unit/test_x.py::test_y # single test
uv run ruff check . && uv run ruff format .
uv run python scripts/launch.py            # server + open browser
```

`uv` is only on PATH inside this repo (via `.python-version` → pyenv 3.13.7). Run from repo root.

**NEVER run `scripts/seed_sample_data.py` against the live app** — it resets `data/` and
`config/` to fake data and already destroyed real data once (no backup exists). Only run it with
paths redirected to a scratch location.

## Layout and layering

```
app/models/     pydantic domain models
app/storage/    file I/O + locking — the ONLY layer touching data/ or config/
app/services/   pure business logic, no file I/O (ValueError on invalid input)
app/routers/    thin HTTP/HTMX glue: read via storage, call services, write via storage
app/templates/  Jinja2 pages + HTMX partials, one subdir per feature
app/static/     vendored pico, style.css, htmx, app.js, fonts
tests/unit/     tmp_path-isolated; tests/integration/  TestClient, conftest redirects storage
```

- **Storage pattern**: `read_x(path=None)` returns empty if the file is missing and resolves the
  default via `from app import config` **at call time** (so tests can monkeypatch `config.*`);
  `write_x(items, path=None)` takes `file_lock`, writes `<path>.tmp`, then `Path.replace()`.
  Money is `Decimal` in models but serialized as a **quoted string** in TOML/CSV (never a float).
- **Services stay pure** so rules are unit-testable without disk. Routers must not grow business
  logic.
- **Router tests**: the `client` fixture in `tests/integration/conftest.py` redirects every
  `config.*_PATH`/`*_DIR` to `tmp_path`. **Add a line there for every new path a storage module
  introduces** — a missing one once let tests write into the real `data/import_history.toml`.

## Area rules

Detailed per-area rules (data-file schemas, invariants, gotchas) are in `.claude/rules/`; each
file loads automatically when matching code is read. When a change alters one of those rules,
update that file.

- `payees.md` — payee book, logos, types, "Name these" suggestions, `/payees` pages
- `categories.md` — category tree, budgets, buckets, icons, `ensure_category`
- `import-and-rules.md` — import mappings, category rules, transfer detection, bulk reclassify
- `reports-and-charts.md` — aggregation gotchas, 50/30/20 report, net worth, SVG charts
- `transactions-and-scope.md` — Transactions page, scope bar, sticky filters
- `ui-conventions.md` — templates/CSS: dialogs, buttons, figures, row actions, JS

## Data files

Schemas for the files below live in the matching rule file (the file's own area).

- `config/accounts.toml` — `[[accounts]]`: `id, name, number, description, starting_balance,
  account_type, status`. `id` never changes; transactions reference it. `account_type`/`status`
  are fixed enums, display-only (never affect balances or rules); both default for old files.
- `data/ledger.csv` — columns: `id, date, account_id, category, subcategory, description, amount,
  type, transfer_id, notes, counterparty_account, payee, source, payee_fields`. `amount` is signed; `type` ∈
  income|expense|transfer. New columns are appended at the end so older files still read.
- `config/categories.toml` → `categories.md`
- `config/payee_aliases.toml`, `data/payee_logos/` → `payees.md`
- `config/rules.toml`, `config/import_mappings/<bank>.toml`, `data/import_history.toml` →
  `import-and-rules.md`
- `config/budget_rule.toml` → `reports-and-charts.md`

## Invariants — do not break

- **Transfers are two linked rows** (opposite-sign, equal magnitude, shared `transfer_id`). Never
  model one as a single row; never edit/delete one leg without the other.
- **`source`** = the import mapping's name that first added a row (`cred`); blank for manual
  entries and app-made rows; set once at import (`confirm` uses the posted `bank`) and carried
  through edits via `model_copy`. Existing rows were set to `cred` in one pass on 2026-11-22.
- **`payee` is a third text field, kept apart.** `description` = the bank's text (read-only, keys
  duplicate detection and rule matching), `notes` = personal, `payee` = the clean name of who was
  paid / paid you (free text, blank for transfers — `merge_into_transfer` clears it,
  `update_transaction_payee` refuses transfer legs). Filled by a rule, the mapping's payee
  column, the import preview's box or by hand; the transactions list has an inline payee dropdown
  (`.payee-combo`: existing payees plus the row's bank text; free text is valid) and search matches it. Never use it in duplicate detection.
- **`description` is read-only once a transaction exists** (enforced server-side in
  `update_transaction_route`); it keys duplicate detection and rule matching. Personal annotations
  go in `notes`, which the list displays in preference to `description`.
- **Lock every write** to ledger/config files via `app.storage.lock.file_lock` (PID lockfile,
  stale locks auto-cleared). `LockError` is handled app-wide in `app/main.py` (toast +
  `HX-Reswap: none`).
- **Config writes leave backups**: `accounts/categories/rules/payee_aliases` writers call
  `storage.backup.backup_before_write` inside the lock — `<file>.bak` (previous version) plus
  `config/backups/<file>.<date>` (state before the day's first write, kept 30 days). The ledger
  and import history are not backed up. Restore by copying a backup over the file while the app
  is stopped.
- **Referential integrity lives in app code**: `services.consistency.check_consistency` runs
  (warn-only) at startup; keep it in mind when changing transfer/account-reference logic.
- **One shared aggregation layer** (`services/aggregation.py`) backs the transactions list,
  dashboard, and all reports — extend it, don't add per-view group-by logic.
- **No CDN scripts, stylesheets, or fonts, ever** — the app runs offline. Vendor files and commit.
- **Scale**: ~7–9k ledger rows; loading the whole CSV per request is deliberate. No
  indexing/pagination/caching.

## Code style

PEP 8 via ruff. PEP 257 docstrings (purpose, params, returns) on public modules/classes/functions
except trivial one-liners. Type hints on all signatures. Match the surrounding code's comment
density and idiom.
