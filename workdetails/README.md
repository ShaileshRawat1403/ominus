# Work Details (0.14 alpha)

Optional owner-local inspection tool for a governed application or agent.
It connects **one explicitly configured gateway** and **one explicitly
configured Git repository** without changing the underlying runtime, agent
loop, application, Git branches or effect hosts. No model is required.
The native Blood 0.12 executable is unchanged; Work Details invokes its
pure `gate`, `review-plan`, and read-only `work-inspect` commands to recheck
recorded data. There is no effect execution in this extension.

## Start a real session

Use the existing [governance gateway](../sdk/governance/README.md) with a
trusted owner-side configuration. The agent/application keeps its own
interface and invokes only the mediated effects. Prefer a dedicated gateway
for a session, since all mediated events after the opening anchor are included.

From the OMINUS source checkout:

```sh
# State must be outside the reviewed Git repo and gateway directory.
python3 workdetails/session.py --state /absolute/private/session-a start \
  --repo /absolute/git/project --gateway /absolute/private/gateway \
  --title "Inventory release"

# After application work and/or Git changes, the owner observes both sources.
python3 workdetails/session.py --state /absolute/private/session-a checkpoint \
  "Candidate observed"
python3 workdetails/session.py --state /absolute/private/session-a render \
  --out work-details.html
python3 workdetails/session.py --state /absolute/private/session-a receipt \
  --out work-observation.json
# Full source evidence, paths, arguments and route data; keep private:
python3 workdetails/session.py --state /absolute/private/session-a export \
  --out private-session.json
# For rollback detection pass a separately retained terminal checkpoint hash:
python3 workdetails/session.py --state /absolute/private/session-a render \
  --checkpoint-head RETAINED_EXACT_HEAD --out rechecked.html
```

The owner can start separate sessions in separate private directories.
There is no global session discovery, background capture, browser write API,
or arbitrary repository/agent access. This is a standalone optional Work
Details workspace, not yet a unified native desktop app or a Studio server
route. The current Git branch must stay attached; a different branch
requires its own session. Git history is read-only: no checkout, commit,
stash, merge, push or branch creation is exposed. Local branch inventory and
bounded commit subjects are separately observed; author/email are not
collected. Non-fast-forward movement is labelled, not automatically fixed.
Review uses the **opening committed revision** as its baseline; dirty
worktree and staged changes are deliberately excluded here.

## Inspect the work

- **Trajectory:** chronological gateway event sequence, grouped by the first
  observed checkpoint containing each event; filter authority or effects.
  A starting anchor excludes earlier events. Existing operations that
  continue into the session are explicitly labelled.
- **Operation ledger:** configured principal, service, verb, ordered decisions,
  approval, intent and recorded settlement status. Unknown/reconciliation
  is not completion.
- **Git:** choose any checkpoint, view baseline/observed revision, bounded
  commit/branch history, logical layers and exact on-demand diff hunks.
  Download the existing interactive Explain review for that particular
  snapshot; it is not a review approval.
- **Inspector:** exact request/policy digest, event hash and native journal,
  expandable raw event data. The renderer rechecks recorded Blood decisions
  (including admission) and review-plan results and inspects retained native
  journal snapshots, binding the first intent to the admitted operation.
  It never invokes effects or reruns the agent.
- **Evidence:** download a compact, generic `ominus.work-observation.v1`
  receipt with session/chain heads, Git and review identities, operation
  states and limitations; the full private projection is a separate export.

The actual association is **observation at a checkpoint**, not proof an
agent authored a commit. Shared gateway traffic may be unrelated to the
session, and activity outside the mediated gateway is not captured.
Git can change independently of the gateway; the collector re-observes
the selected branch after capture and serializes gateway evidence reads
with its cooperative lock. It is not an atomic cross-resource commit.

## Trust and storage

The session is stored with atomic replacement/fsync in an owner-private
directory (0700, file 0600). Each checkpoint binds the fixed session scope
and native engine digest, predecessor checkpoint, ordered gateway prefix,
and exact Git/review snapshot and history. A rollback or divergent
previously observed gateway prefix is refused. A separately retained
checkpoint head detects truncation or rewrites relative to that anchor.
Local digests without an independently trusted head are not authenticated
signatures; same-UID owner, clock, SQLite database, tools and repository are
trusted. Retained historical check statuses are not rerun against today's
source, but native structural results are replayed. External effects are
not verified again by this viewer.

The compact evidence receipt does not include the raw source, host routes,
arguments or full local paths. Its operation/commit identities may still
be sensitive. Application/Flowright/DAX integration must validate the
origin and retained checkpoint independently, and retain its own workflow
completion/approval authority. There is no private-repository dependency.
No receipt can authorize execution or release.

Bounds: 512 gateway events, 24 checkpoints, 20 MiB session file, 32 commit
subjects and 64 branch refs (plus session branch) per checkpoint; review
bounds remain unchanged. Use a fresh session/gateway scope when limits
are reached. Only Linux VM validated; no Mac or native packaging claim.

## Test fixture

```sh
python3 workdetails/demo.py /tmp/new-workdetails-fixture
python3 workdetails/test_session.py
CHROMIUM=/path/to/chrome python3 workdetails/test_browser.py /tmp/new-workdetails-fixture
```

The demo contains two actual Git commits after opening, five checkpoints,
three mediated operations and twelve real gateway events, including an
MCP approval, denial and lost acknowledgement followed by receipt
reconciliation. The demo uses only disposable local fixture data; it is
not a release approval or real user's agent history.
