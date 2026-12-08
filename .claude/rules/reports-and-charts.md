---
paths:
  - "app/services/aggregation.py"
  - "app/services/budget_rule.py"
  - "app/services/balances.py"
  - "app/models/budget_rule.py"
  - "app/storage/budget_rule.py"
  - "app/routers/reports.py"
  - "app/routers/budget_rule.py"
  - "app/routers/dashboard.py"
  - "app/templates/reports/**"
  - "app/templates/budget_rule/**"
  - "app/templates/dashboard/**"
  - "tests/**/*aggregation*.py"
  - "tests/**/*budget_rule*.py"
  - "tests/**/*reports*.py"
  - "tests/**/*dashboard*.py"
  - "tests/**/*balances*.py"
---

# Reports, aggregation, charts and the 50/30/20 rule

Loaded when report/aggregation code is read. The "one shared aggregation layer" rule is in the
root `CLAUDE.md`.

## Data file

- `config/budget_rule.toml` — `needs, wants, savings` whole-percent targets (default 50/30/20,
  must sum to 100 via `services.budget_rule.validate_targets`).

## Invariants

- **50/30/20 report** (`/reports/budget-rule`, dashboard widget): income = income rows minus
  `excluded` categories; Needs/Wants = expense spend by `effective_bucket`, untagged shown as
  Unclassified; Savings = signed net of transfer legs on `account_type=savings` accounts (closed
  included, investment excluded, withdrawals reduce it). No income in a period → amounts only,
  no percentages; a period still in progress with no income yet is `pending` (set in
  `period_summary`) and shows "Waiting for income" with no figures at all. The per-bucket trend
  (`budget_rule/_trend.html`, from `_trend_chart`) backs both the reports page and the dashboard
  widget (`compact=True`). A *closed* period (ends before today) "met the rule" per
  `services.budget_rule.rule_met`: savings ≥ target and needs/wants each ≤ target even if all
  unclassified spend landed in that bucket. Met periods get the double-rule seal (`.br-rule`,
  `.br-badge`, `.is-met`, trend check); the month in progress never does.

## Gotchas

- `MonthlyTotal.expense_total` is **signed (negative)**. Use `net_total` directly; `abs()` only
  for display.
- Transfer subtotal is total volume moved, `sum(abs(amount)) / 2`, not a signed sum (which is
  always 0). `transfer_volume` is informational and never folded into income/expense/net.
- Report numeric routes use `{year:int}`/`{month:int}` converters so static paths like
  `/reports/category` aren't swallowed by Starlette routing.
- Net worth is cumulative: always compute over the full ledger, then filter to a year afterward.
- The net worth chart (`reports/_net_worth_line.html`) is a daily line (`aggregation.net_worth_by_day`,
  always computed over the full ledger, then sliced) with range tabs that swap via HTMX from
  `/reports/net-worth?range=`; the year report shows the same line without tabs and the dashboard
  hero embeds it `compact` (no headline; tab links carry `compact=1`). Hover is `app.js`
  reading `data-points`. Monthly income/expense bars are a separate chart below it.
- Charts are inline SVG built in Python (no JS chart library); chart data and SVG rendering are
  separate functions. Chart colors follow the entity, never its rank.
