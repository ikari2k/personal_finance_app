---
paths:
  - "app/templates/**"
  - "app/static/**"
  - "app/templating.py"
---

# UI conventions

Loaded when templates or static assets are read. The "no CDN" rule is in the root `CLAUDE.md`;
the Transactions toolbar / scope bar behaviour is in `transactions-and-scope.md`.

- **Type, controls, buttons**: Instrument Sans (vendored, `--font-sans`) for labels/prose,
  JetBrains Mono (`--font-mono`) only for headline figures and amount classes; tabular numerals
  everywhere. Every toolbar/header/dialog-footer control is `height: var(--control-h)`. Solid
  buttons are only `.btn-income/-expense/-transfer` and a form's one submit; `.secondary`,
  `.outline`, `.btn-outline` all render as an outline (classless Pico has no such classes).
  Tokens live at the top of `style.css`; add new sizes/colors there, not inline.
- **Figures and color**: display every amount with the `|money` filter (`1,234.50`; never in a
  form `value=`). Green/red mean income/expense *identity* (buttons, chips, charts, income
  amounts); expense amounts in lists are plain ink. Currency (`config.CURRENCY`) shows once, on
  the dashboard's net worth. Month-over-month deltas on the dashboard compare to last month
  *up to the same day*.
- **Pico classless**: all page content sits inside `<header><nav>` / `<main>` per `base.html`; no
  bare `<body>` children. Prefer Pico elements/variables over new CSS. Font via
  `--pico-font-family` in `style.css`.
- **Every form is a native `<dialog>`** (reference: `accounts/list.html` + `routers/accounts.py`):
  - One `<dialog id="X-dialog">` with an empty `<div id="X-dialog-content">` whose
    `hx-on::after-swap` calls `showModal()` guarded by `if (!d.open)`. Triggers `hx-get` into it.
  - The form posts back to the content div. **Validation error**: re-render the fragment with
    `error` and the submitted `values`, no `HX-Trigger` (dialog stays open). **Success**: return
    the table fragment with `hx-swap-oob="true"` plus `HX-Trigger: close-dialog` (and a toast).
    `close-dialog` is the one generic event for all dialogs.
  - Element ids inside shared form partials must be parametrized when several dialogs can be open
    at once (e.g. `transaction-form-{{ values.type }}`).
  - Semantic button colors via `.btn-income`/`.btn-expense`/`.btn-transfer`; override both Pico
    base *and* hover vars.
- **Actions vs view options**: the sticky `.page-header-row` holds `<h1>` + colored CTAs;
  `.view-options` (not sticky, muted band) holds filters/grouping. Don't merge them.
- **Row actions** (edit/delete/convert) are hover-reveal icons positioned absolutely outside the
  table (`.row-actions`, `left: -4.25rem`), markup in the row's first `<td>`, never a trailing
  column or reserved gutter. Keep row padding ≥ the 2rem-icon clearance; pin `vertical-align:
  middle` on rows containing tall fixed-size elements.
- **`<summary>` ending in a value needs `display: grid`** (`1fr auto auto`), not flex — Pico's
  chevron pseudo-element becomes a flex item and breaks right alignment.
- **Pure display preferences** (expand/collapse-all, closed-accounts toggle, all-time/this-year
  toggle) are client-side `onclick`, no cookie, no round trip.
- **Custom JS** (`app/static/app.js`, e.g. the `.cat-combo` and `.payee-combo` comboboxes) uses
  listeners delegated on `document`, since htmx swaps orphan per-element listeners.
- `{% include %}` inherits the includer's whole context — two partials on one page must not expect
  same-named variables (e.g. `chart` vs `subcategory_chart`).
