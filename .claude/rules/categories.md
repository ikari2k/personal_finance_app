---
paths:
  - "app/services/categories.py"
  - "app/storage/categories.py"
  - "app/models/category.py"
  - "app/routers/categories.py"
  - "app/templates/categories/**"
  - "app/templates/_category_icons.html"
  - "tests/**/*categories*.py"
---

# Categories

Loaded when category code is read.

## Data file

- `config/categories.toml` — separate `[income]` and `[expense]` trees: category →
  `{icon, budget, subcategories}`, subcategory → `{icon, budget}`. `icon` is a key in the vendored
  set (`""` unset); `budget` is a quoted non-negative decimal (`""` unset), expense only. Category
  and subcategory budgets are independent (only a non-blocking warning when they exceed).
  Transfers use a fixed `category="Transfer"`, outside the tree. No automatic dedup/cleanup.
  Every category/subcategory also has `bucket` (50/30/20 report): expense `""`/`need`/`want`
  (subcategory `""` = inherit; resolve via `services.categories.effective_bucket`); income
  category `""`/`excluded` (left out of the income base), income subcategories have none. In
  `update_category`/`update_subcategory`, omitting `bucket` **keeps** it (opposite of `budget`).

## Invariants

- **Renaming a category/subcategory propagates into `rules.toml` but never the ledger**; delete
  touches neither.
- **Category pickers on `/transactions` never create categories** (server re-checks via
  `category_pair_exists`); the free-typed combobox text is never submitted. The import preview's
  per-row category select (`apply_category_picks`) follows the same rule; rule-assigned
  categories not in the tree still get created by `ensure_category` on confirm.

## Gotchas

- **Never rebuild a category/subcategory entry field-by-field.** `ensure_category` runs on every
  transaction entry, import and bulk reclassification and rewrites `categories.toml`; it once
  rebuilt entries from `icon`/`budget` only and silently wiped every category-level `bucket`
  (the user's 50/30/20 classification). Copy the whole entry (`{**entry, ...}`) and add a
  regression test whenever an entry gains a field.
- `services.categories.update_subcategory`/`update_category`: omitting `budget` means "clear the
  budget" (it once silently wiped one during an icon-only edit). Always carry the current budget.
- Adding a vendored icon touches three places: `VALID_ICONS`/`ICON_HINTS` in
  `app/models/category.py`, plus a macro and `_icon_registry` entry in
  `app/templates/_category_icons.html`. Icon keys in stored data must stay stable; only artwork
  changes. Icons are Lucide markup, vendored verbatim (24×24, stroke 2).
