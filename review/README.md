# OMINUS Explain Review — 0.12 alpha

Review a change by understanding its logical dependencies and its evidence,
not by scrolling an alphabetical list of patches. This optional local
extension uses Git read-only, Blood for deterministic layer ordering and
required-check readiness, Python for source capture and adapters, and an
offline HTML/CSS/JS review workspace. No model, server, account or CI service
is mandatory. It is not a coding agent.

## Try the actual review

From the root, with Git, Python 3.10+ and a native 0.12 binary in bin/ominus:

```sh
# Between two commits or branches (use HEAD if tracking live HEAD).
python3 review/snapshot.py capture --repo /absolute/git/repo --base main --head HEAD --out review.json
python3 review/render.py review.json explain.html
# Produce a portable evidence receipt; this does not authorize merge.
python3 review/snapshot.py receipt review.json > review-receipt.json
# Compare the *selected refs* / staged state against the original snapshot.
python3 review/snapshot.py freshness --repo /absolute/git/repo review.json
```

Open explain.html in a browser. The overview summarizes ordered layers with
declared context or deterministic source relations; inspect a layer, file,
changed definitions, dependencies, findings, and one exact hunk at a time.
Search changed files or Python symbols. Findings jump to the selected
path/line/hunk. Evidence shows actual required/advisory checks and native plan.
Export the read-only receipt. The report is generated from real Git objects,
not demo status cards. It cannot approve/merge, post comments, invoke tools
or modify the repository.

For local pre-commit staged changes:

```sh
python3 review/snapshot.py capture --repo /absolute/git/repo --staged --out staged-review.json
python3 review/render.py staged-review.json staged-explain.html
```

Staged means exactly index changes versus HEAD. Unstaged worktree content is
excluded and not inspected; non-ignored untracked paths are counted, not
included. No checkout, add, commit, merge or test execution is performed.
A snapshot includes refs, exact commit IDs, raw object/path digest and full
binary-aware diff digest. Captures reobserve the selected refs/index before
returning; drift refuses the mixed capture. Freshness against a literal
pinned commit can remain true when the live branch moves; use a branch ref /
HEAD for a live freshness check. This command is an evidence check, not
atomic mediation of a later write. Never merge based on a cached verdict.

## How the layers work

Blood's `review-plan` receives a bounded declared graph and required check
results. It partitions strongly connected components (mutually dependent
groups are shown as a cycle), then produces a stable dependency-first order
independent of declaration order. Missing/duplicate graph nodes and unknown
or failed required checks do not produce a ready result. The verdict
`ready_for_review` means these checks have completed, **not** permission to
release. Native tests and an independent oracle over all 64 three-node
directed graphs check order and cycles.

The adapter resolves unique observed Python imports among changed files and
can group a test module with its actually imported changed implementation.
It reports added/modified/removed Python functions/classes and anchored
syntax errors. Sibling script resolution is a lexical candidate; dynamic
imports, runtime behavior, and unchanged transitive code are not inferred.
For general changes lacking analyzers, the exact diff remains accessible
with explicit incomplete coverage. The built-in Git whitespace/conflict
check is required, Python/JSON parsing establishes limited syntax coverage,
and literal shell=True in a newly added recognized subprocess call is an
advisory static observation, not confirmed vulnerability. Tests are explicitly
not run; changes to tests are not test results.

### Optional reviewer-authored grouping

Like a reviewer explaining a PR, supply a logical layered walkthrough
independent of folder or alphabetical order with `--layout file.json`.
See [examples/ominus-0.11-layout.json](examples/ominus-0.11-layout.json).
Each declared group contains exact changed paths, title, explanation and
dependency IDs. Unknown paths, duplicate membership and invalid dependencies
are refused. The UI labels this narrative as **reviewer-declared**, not a
finding or a model-verified explanation. Native Blood orders the combined
declared and observed graph. Any unassigned path remains visible using
automatic groups. The layout digest is part of the review report digest.

The included layout explains the real OMINUS 0.10 to 0.11 comparison in
four layers covering all fourteen changed paths. It is an authored review,
not a claim that the algorithm understands architectural intent by itself.

### Optional REA static JavaScript

```sh
python3 review/snapshot.py capture --repo /absolute/git/repo --base main --head HEAD \
  --rea /absolute/path/to/rea --out rea-review.json
```

The owner chooses a trusted installed REA executable. OMINUS materializes only
bounded **exact changed target JS/TS Git blobs** into a disposable directory
and calls the static application analyzer in structure-only mode. It validates
returned source path/content digest and source-range evidence before admitting
a resolved import edge to the native graph. An incomplete result gets no
coverage credit. REA cannot guarantee runtime execution, exploitability or
security. Evidence includes scoped file hashes, tool executable digest,
artifact and graph identifiers, parse coverage and validated static edges.
No private reference repositories or model APIs are required. As with any
third-party executable, trust its installation and behavior separately.

## Evidence and integration boundary

The portable `ominus.review-receipt.v1` includes snapshot identity, exact
report digest, selected commit IDs/mode, required check statuses, reasons
and explicit limitations. It carries **review evidence only**: the consuming
application or workflow owner retains release/completion authority. A
separate policy can choose whether to trust or require this receipt. It is
not an authenticated signature or remote attestation. REA results may vary
between analyzer runs; snapshot identity remains independent of analyzer
output. Historic review projections remain tied to their exact snapshot;
incremental issue resolution, review approval/revocation bound to that
snapshot, and actual mediated release effects are future work.

Source capture is bounded to 128 changed paths, 4 MiB diff output and 256 KiB
per inspected file. Oversized/binary/symlink/submodule/non-UTF8 content is
explicitly unsupported or the capture refuses rather than pretending to
review it. Review output includes code and can be sensitive; keep private
repo receipts and reports private. Report digest detects content changes
relative to a retained digest, not unauthorized rewrites by a privileged
process that can change both. Do not treat this optional local review
workspace as a replacement for the sealed worker enforcement profile.

## Verification

```sh
python3 review/test_review.py
OMINUS_REA=/absolute/path/to/rea python3 review/test_review.py
python3 review/demo.py ./review-fixture
# use the base commit printed by the demo; optionally run REA
python3 review/snapshot.py capture --repo ./review-fixture --base HEAD~1 --head HEAD --out fixture.json
python3 review/render.py fixture.json fixture.html
```

The synthetic fixture is a disposable real Git repository with an inventory
policy, implementation, consumer, tests, a JS import pair and deliberate
whitespace/advisory shell finding. No fixture code executes. The actual
OMINUS-publication review and the synthetic test are distinct evidence.
The browser acceptance suite uses actual generated reports:
`CHROMIUM=/path/chrome python3 review/test_browser.py actual.html fixture.html`.
