# Work Details 0.14 — Linux VM acceptance

Native Blood 0.12 binary unchanged (SHA-256
`bddf1c4697d1ed73a6cc1ed024a51b1e0c7473105cb196ce3c48ae8e3b5c675a`).
The optional Python adapter, native replay calls, and self-contained
HTML/CSS/JS workspace are the new extension. No additional product or
model dependencies. No proprietary source was copied.

## Actual trace

`python3 workdetails/demo.py NEW_DIRECTORY` creates a disposable local Git
repository and actual stdio MCP caller to the existing governance gateway.
Five checkpoints: initial anchor, candidate revision, observed approval
and denial, lost acknowledgement, and reconciliation/new revision.
Two real Git commits follow the opening revision. Actual gateway export:
three operations, twelve events; two committed and one denied, with one
of the committed operations previously uncertain and reconciled.
There is no claimed causal link between operation and commit.

## Acceptance

- **9/9** Work Details tests, real fixture Git, SQLite and native Blood:
  exact trace and compact evidence; private CLI export; historical
  operation exclusion and explicit prior-start flag; wrong branch and
  observed non-fast-forward; retained external checkpoint detects
  truncation; rollback/divergent prefix refused; rehashed forged decision
  and rehashed forged review-plan result independently refused by native
  replay; cross-operation journal substitution refused after rehashing.
- Browser: Chrome for Testing 159, actual generated session report.
  Checkpoint timeline and effect/authority filters, raw event inspector,
  operation history, Git revision and branch history, on-demand exact hunk,
  downloaded Explain view, compact receipt export, 390px responsive
  navigation. No model or network backend.
- REA 7.2.0 structure-only exact source analysis of
  `workdetails/static/app.js`: 1 parsed JS file, 3,250 visited AST nodes,
  zero parse failures. Source SHA-256
  `c3a16e8dcd021c4643a68ad4e1b01f6414648cb6e86990f3dfc2113f512d44d5`.
  No module edges in this self-contained script; this is static parse
  coverage, not security or runtime proof.
- Regression: 10/10 review-control tests; 6/6 review tests with REA,
  including 64 native graph cases; 72/72 native admission matrix;
  4/4 governance gateway tests; 3/3 existing isolation tests (six direct
  protected-resource denials in the tested sealed worker profile).

## Scope

This is an optional owner-local evidence projection, not a new universal
agent logging service. Exact checkpoint links only compare observed
inputs, not unobserved activity or causal authorship. Same-UID control,
the native engine and trusted source collection remain assumptions.
Only covered mediated events are recorded. A compact observation receipt
does not grant permission to execute, release or merge. External
consumers must authenticate their own evidence source and retain authority.
The native executable, Rust broker and sealed worker are unchanged.
