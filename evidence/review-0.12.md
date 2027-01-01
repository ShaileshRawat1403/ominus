# OMINUS Explain Review 0.12 — VM acceptance
Blood pinned 0.0.28/Clang 19, native compiler check/build and 25/25 tests.
New review algorithm: deterministic grouping of SCCs and topological order,
required check readiness (blocked/incomplete/ready for human review).
Independent matrix over all 64 directed three-node graphs (+ reversed
input order), cycle/edge oracle agreement. Six Python review tests passed:
actual Git committed and staged snapshots, stale index/HEAD, declared layer
validation, immutable receipt/digest, unsupported content uncredited, and
actual REA static JS graph validation.

Public OMINUS comparison cece05b..f5fe3d1: 14 paths, four authored logical
layers, 683 additions, zero deletions; explicit incomplete syntax coverage
(Rust/shell parser not provided); tests are not run by the review. Separate
synthetic seven-path inventory fixture: real Git whitespace finding, advisory
new subprocess shell=True pattern with exact line anchor, Python import and
test grouping; pinned REA 7.2.0 parsed two exact materialized changed JS
blobs, zero parse failures, 1 validated import edge (view.js -> client.js).
REA structure-only; no runtime vulnerability claims. No private repo code
or external account data in the report.

Offline review browser tested at desktop and narrow mobile: navigating
layers, exact hunks on demand, finding-to-line jump, search, receipt export,
explicit required/advisory evidence and no live merge authority.
