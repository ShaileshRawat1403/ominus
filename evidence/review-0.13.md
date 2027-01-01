# 0.13 review-control acceptance (Linux x86-64)

## Scope

The review extension adds a trusted owner-side Python adapter and offline
Explain Control view. The unchanged native Blood 0.12 binary runs the
same `review-plan` and `gate` as the previous milestones; the native
approval record binds principal, exact request digest, policy digest and
expiry. The adapter re-captures configured Git refs/index, computes check
statuses independently of the submitted report, and binds exact evidence
and installed engine/analyzer identity to the request. Owner-private SQLite
records revisions, approvals, invalidation and observations. The CLI has
no effect host, merge, push, shell command, model, or test execution.
Existing Rust isolated worker remains separate.

Tests run on the Dot Linux VM using the verified 0.12 Linux binaries
(native engine SHA256
`bddf1c4697d1ed73a6cc1ed024a51b1e0c7473105cb196ce3c48ae8e3b5c675a`).
The core source and executable are unchanged; no new native build was
required or claimed for this extension.

## Actual acceptance

- `python3 review/test_governance.py`: 10/10 tests. Real disposable Git
  repositories; explicit correct owner digest approval; wrong digest denied;
  expiry and revoke; owner-state reopen; policy epoch drift including
  restoring prior requirements; observed HEAD move and return; base branch
  and HEAD branch changes; staged index drift; rehashed forged/missing
  checks rejected; optional tests remain unknown, unsupported or failed
  checks prevent approval. A real fixture commit interleaved between native
  gate evaluation and final observation is refused. Actual CLI capture,
  inspect, approve and revoke entry points also tested.
- `python3 review/test_review.py` with REA 7.2.0: 6/6, including 64 directed
  graph cases, exact REA JavaScript import validation and unsupported
  content. The narrow owner approval path accepts only independent built-in
  static captures, not caller-supplied optional REA or authored layout.
- Native gate matrix 72/72 independent cases; existing governed gateway
  4/4; existing isolation 3/3 including actual six direct-access denials.
- Chromium (Chrome for Testing 159) browser acceptance: real approved test
  observation, then actual subsequent commit causing stale review,
  historical approval, compared paths/observations, receipt export,
  390px responsive interaction. Previous Explain browser acceptance also
  passes: real OMINUS 0.11 review, finding anchors, search, export.
- In the synthetic two-file repo, changing the stock-limit file keeps one
  uniquely identical prior static finding in the unchanged notification
  file. A changed finding source is not treated as resolved.

## Boundaries

Only trusted owner-local commands can record an approval and only the
configured, mediated comparison is evaluated. Approval is an explicit
point-in-time observation, not a reusable permission to merge. A
consumer must re-observe current scope and validate its own trust boundary.
There is no atomic Git mutation; no tests are executed; policy may require
tests but those remain unknown. Same-UID control of database, binaries,
clock and source is trusted. No cryptographic signature or remote
attestation; no guarantee against unobserved drift or changes after the
observation. A remote workflow integration must add its own authenticated
receipt transport and maintain its own completion authority.
