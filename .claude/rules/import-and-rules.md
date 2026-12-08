---
paths:
  - "app/services/importer.py"
  - "app/services/categorizer.py"
  - "app/services/rules.py"
  - "app/storage/import_history.py"
  - "app/storage/import_mappings.py"
  - "app/storage/rules.py"
  - "app/models/import_history.py"
  - "app/models/import_mapping.py"
  - "app/models/rule.py"
  - "app/routers/import_.py"
  - "app/routers/rules.py"
  - "app/routers/transfer_detection.py"
  - "app/templates/import/**"
  - "app/templates/rules/**"
  - "tests/**/*import*.py"
  - "tests/**/*rules*.py"
  - "tests/**/*categorizer*.py"
  - "tests/**/*transfer_detection*.py"
---

# Import, category rules and transfer detection

Loaded when import or rule code is read.

## Data files

- `config/import_mappings/<bank>.toml` — `bank, delimiter, encoding, date_format,
  decimal_separator`, `columns` = ledger field → **0-based column index** (not name; real exports
  have duplicate headers). Required: `date, description, amount`. Optional: `account_number`,
  `description_fallback`, `description_extra_1`/`_2` (appended to the primary/fallback text joined
  with ` | `, skipping blanks and repeats; shown as `ParsedRow.display_description`, saved as the
  row's *note*, never folded into `description`, so duplicate detection and rules still see the
  bank's own text), `payee_fields` (up to 5 `[[payee_fields]]` tables of `label, column`; the
  mapping's payee section: the order is a priority, the first with a value is what a row is
  grouped on; values are stored on each row by label in the ledger's JSON `payee_fields` column),
  `payee`/`payee_fallback` (the bank's name for the other party, prefilled in the preview),
  `counterparty_account`, `counterparty_account_fallback`.
- `data/import_history.toml` — append-only `[[imports]]` log; independent snapshots, not live refs.
- `config/rules.toml` — `[[rules]]`: `pattern, field, category, subcategory, priority`, plus
  optional `min_amount`/`max_amount` (inclusive, vs `abs(amount)`, stored as quoted strings;
  `app.storage.rules` round-trips them manually) and `type` (income/expense/None; never transfer).
  "Exact amount" in the form collapses to `min == max` in `_validate_rule`. Optional `payee`
  names who matching rows were paid to; it is applied at **import time only** (bulk
  reclassification never touches payees), and beats the mapping's payee column.

## Invariants

- **Imported CSV rows are income/expense only** (sign maps directly; no flipping). Transfers are
  detected afterward, on demand, in the previewed `/import` "Detect transfers" dialog, using the
  bank-recorded counterparty account number vs registered `Account.number` — never amount/date
  guessing. "New transfers to create" (synthesized missing leg) defaults to **unchecked**.
- **Regex rules fail loudly** — compile-checked at save time and apply time.
- **Bulk reclassification always previews** a full per-row old→new diff; preview must equal apply.
  Transfers and non-matching rows are never touched.
