---
paths:
  - "app/services/payees.py"
  - "app/services/payee_logos.py"
  - "app/storage/payees.py"
  - "app/storage/payee_logos.py"
  - "app/models/payee.py"
  - "app/routers/payees.py"
  - "app/templates/payees/**"
  - "app/templates/_payee_logo.html"
  - "tests/**/test_payee*.py"
---

# Payees

Loaded when payee code is read. The `payee` ledger field itself (kept apart from `description` and
`notes`) is described in the root `CLAUDE.md`.

## Data files

- `config/payee_aliases.toml` — the payee book: `[[rules]]` (`payee` + a `[rules.fields]` table of
  label → exact value; a row matches when it has *every* field with that value, case- and
  spacing-insensitive via `services.payees.spelling_key`, never a pattern; more fields win, then
  the newer rule = later in the file) and `skipped` (group keys the user *dismissed*: hides those
  rows from every field's suggestions via `services.payees.dismissed_ids`, never names or changes
  anything) and `no_logo` (payee names marked as having no logo, display-only: the list's
  "Missing a logo" filter leaves them out; follows rename/merge via `retarget_no_logo`, cleared by
  uploading a logo) and `split` (group keys, `<field>::<cluster>`, divided into one group per
  spelling) and `people`/`companies`/`governments`/`others` (a payee's *type*, display-only: set
  with the Type box in the Edit dialog — none/company/person/government/other,
  `services.payees.set_kind`; drives the list's "Type" filter; tick payees and use the bar's
  "Set type" for a bulk change (`POST /payees/kind`); follows rename/merge via `retarget_kind`, on
  a merge the payee keeps its own type, else person > company > government > other; the form
  spells "none" out because an empty form value reads as absent). A person with no logo shows the
  vendored `static/img/person.png` instead (`payee_image_url` Jinja global, used by `payee_logo`;
  the people set is re-read only when the book's mtime changes). Logos are for companies: the list
  shows a read-only logo/placeholder for non-people, and add/replace/remove/"has no logo" live
  behind the Edit (rename) dialog, which hides them for a person (the logo routes refuse people).
  Legacy `[[aliases]]` (`spelling, payee`) are still read, as rules on `Description`, and
  rewritten as rules on the next save. Written only by `/payees`. Rule fields are the labels of
  the import mapping's `payee_fields` plus `Description`. Import precedence: category-rule payee >
  payee rule > mapping payee column.
- `data/payee_logos/` — one image per payee (png/jpg/gif/webp/svg, ≤512 KB), named
  `services.payee_logos.logo_stem(name)` (sha1 of the casefolded name) + extension, so there is no
  index. Uploaded on `/payees` (never fetched: the app is offline); content-sniffed, SVGs with scripts
  refused, served only by well-formed file name with a sandbox CSP. Rename/merge move the logo
  (`carry_logos`: the target keeps its own). Shown via the `payee_logo_url` Jinja global /
  `_payee_logo.html` macro on the payee list, Transactions rows and the payee filter's matches.

## Invariants

- **Two payee pages share `payees/_content.html`** (`view` = `list`/`name`): `/payees` is the progress card + the
  payee list (rename, merge, logo, search); `/payees/suggestions` is progress + "Name these". Both swap
  `#payees-content` out of band; `_current_view` picks the sections from the `HX-Current-URL` header, so any new
  action on either page must re-render through `_render_content`.
- **Payee view (`/payees`) rules.** Naming a group (`services.payees.plan_naming`, with the fields the
  user ticked) saves one rule per distinct value combination and names every payee-less row that
  one of the *new* rules wins; an existing payee is never overwritten, an older more-specific rule
  keeps its rows, and transfers and `description` are never touched. Every change (name, rename,
  merge, fill) is previewed in a dialog from the same computation the apply step runs. A rename
  or merge also re-points the rules so imports follow.
  Payee categorization uses the payee fields configured on the import mapping plus one built-in
  field, **Description** (`DESCRIPTION_FIELD`, always the last tab): the transaction's own
  `description`, so rows imported before payee fields were saved can be named. It is left out of
  a row whose description only repeats one of its mapped values (`field_values_of`). The
  counterparty account is never a payee field; the description keeps its other jobs (duplicate
  detection, category rules, the fill tool's matching). Import matches `Description` rules too.
  `without_payee_fields` counts rows with no *mapped* field ("no mapped payee field saved"; they
  can still be named by Description).
  **Suggestions are built per payee field**: "Name these" has a tab per field (labels from the
  mappings first, then stray ones: `payee_field_labels`; cookie `payee_field`, stored URL-encoded
  because labels are free text like "Tytuł"), and `unnamed_groups(rows, book, label)` clusters only
  the rows that have a value for that field (`group_key`: store numbers, legal suffixes and
  `com`/`www` dropped). A group key is `"<label>::<cluster>"` (`make_key`/`split_key`), and
  `skipped`/`split` entries carry it, so skipping or dividing under one field never touches
  another. The same row can be offered under several fields; naming it under any one takes it out of
  all of them (only payee-less rows are ever counted). Inside a field there are two tabs (cookie
  `payee_tab`, default *single*): groups of one spelling, and of several. Dividing a group adds its
  key to `split`; each value is then its own group, `<label>::exact:<spelling_key>`
  (`row_group_key`, `group_members` and every naming/preview path accept those keys); "Group with
  similar" undoes it. Spellings count ignoring case and spacing (`distinct_spellings`).
  Each card shows which other fields its rows also have (`UnnamedGroup.other_fields`, "also
  Web address 14 of 28"), and opens a workspace (`GET /payees/group`, offered only when
  `has_more_detail`: other fields exist, or more spellings than `CARD_SPELLINGS`) with every field's
  coverage and values and the distinct *combinations* of the ticked fields
  (`services.payees.combinations`). The group's own field is ticked by default; ticking another
  field (alone or with it) builds a rule that can reach rows outside the group, each combination
  nameable on its own (`plan_naming(..., only=combo)` = one rule on all of the combo's fields).
  The workspace stays open after naming a combination; a malformed `combo` is ignored.
  `/import/mappings/{bank}/enrich` fills `payee_fields` on *existing* rows from an older CSV
  (matched on account, date, amount, bank text; only missing labels, never overwrites; ambiguous
  rows skipped).
  The list's search, logo and type filters are sticky the same way (`payee_q`/`payee_logo`/`payee_kind` cookies; an
  explicit empty value clears) so re-renders after rename/merge keep them. The list's sort is sticky like the
  Transactions filters (`payee_sort`/`payee_dir` cookies; a URL value wins, default name A–Z) and every swap
  re-renders in the remembered order.
