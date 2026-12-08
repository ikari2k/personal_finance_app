---
paths:
  - "app/routers/transactions.py"
  - "app/routers/scope.py"
  - "app/routers/dashboard.py"
  - "app/routers/reports.py"
  - "app/services/transactions.py"
  - "app/templates/transactions/**"
  - "app/templates/dashboard/**"
  - "app/templates/reports/**"
  - "app/templates/_scope_bar.html"
  - "tests/**/*transactions*.py"
  - "tests/**/test_scope_*.py"
---

# Transactions page, scope bar and sticky filters

Loaded when these pages are read. Generic template/CSS conventions are in `ui-conventions.md`.

- **Nav and the scope bar**: the header is sticky (`--nav-h`; `.page-header-row` sticks beneath
  it) with the current page marked `aria-current="page"`. Dashboard, Transactions and Reports
  fill `{% block scope %}` in `base.html` (breadcrumbs go in `{% block crumbs %}`, above it) with
  `global_scope(accounts, account_id[, period])` (`_scope_bar.html`, import *with context*): an
  optional month stepper plus the account select.
  The account is one sticky cookie (`account_id`, written by Transactions and, via middleware,
  by Reports/Dashboard URLs carrying `account_id`; report routes resolve it with
  `routers.scope.resolve_account`) — absent param = remembered value, `account_id=` = all
  accounts. The bar's form carries every other query param as hidden fields. Don't hand-roll
  prev/next links or account selects in a page body; use `period_stepper`/`global_scope`.
  The Dashboard follows the account (its 50/30/20 widget and transfer nudge always use all
  accounts). The month is the `scope_month` cookie, recorded when a month report or
  `/reports/budget-rule?month=` is visited; Transactions turns it into a date range *once* per
  change (`scope_month_applied` marker), then its own date filters win. While the range is exactly
  one month the From/To inputs are disabled (the bar owns the range; "All dates" leaves month
  mode), and entering month mode resets grouping to month & type. `?scope_month=` on
  `/transactions` applies a month explicitly. The Transactions bar mirrors the list's real
  range (an exact calendar month = stepper, anything else = empty picker) and is refreshed
  out-of-band after HTMX filter changes.
- **Payee filter** on the Transactions toolbar is *not* a select (too many payees): All payees / No payee (`__none__`) switch buttons plus a search box whose matches (max 15, most used) load from `GET /transactions/payee-search`; the box's `hx-vals` carry the other filters so a pick keeps them.
- **Transactions toolbar**: every control's `hx-vals`/URL must round-trip every other control's
  current value (account, category, subcategory, txn_type, search, date_from, date_to, by_month,
  by_type). Filters are sticky via cookies — explicit empty string overrides the cookie, an absent
  param falls back to it. Filters apply *before* aggregation so subtotals reflect filtered rows.
  Picking a new category resets subcategory. "Clear filters" leaves grouping alone.
- **Month/type grouping is structural, not cosmetic** (a full server round-trip, via
  `aggregation.grouped_transaction_view`), not a CSS toggle. `GET /transactions` serves the page
  or just the fragment depending on `HX-Request`.
- **Known simplifications**: create/transfer success always re-renders the transactions table
  with default grouping/filters; dashboard quick-add dialogs' oob table swap silently no-ops
  there (dialog + toast still work); subcategory-level YoY isn't computed.
