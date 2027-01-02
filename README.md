# OMINUS  /  O−

## Project jobs (unreleased alpha)

One approved coding job for one agent: read a file, write a file, run the
tests. Blood ends the whole job at the first step outside the owner's approval,
after the approved number of actions, or when the approved tests pass on the
files that exist. The agent's own "done" is kept as a claim and decides nothing.
Rehearsed with a scripted stand-in; no AI agent has run through it yet.
[Rules, quickstart and limits](sdk/project/README.md).

## OMINUS Console (0.16 alpha)

The unified, session-first inspection workspace: real recorded activity,
checkpoint replay scrubber, operation ledger, Explain source review,
control decisions and portable-evidence inspector in one application.
Multiple explicitly selected session/review sources, keyboard search,
light/dark themes, desktop/mobile responsive interaction, self-contained
HTML export and optional owner-local read-only loopback server. This is
the primary inspection UI; the existing runtime and workflow editor remain
separate optional components. [Console quickstart](console/README.md).

## Portable evidence (0.15 alpha)

A generic, optional evidence handoff across product boundaries. An explicit
consumer challenge pins the issuer public key, audience, exact session
operation or review observation, and expiration. The authorized owner-side
issuer rechecks Blood evidence and signs using OpenSSL Ed25519. An
independent consumer verifies the signature and exact binding, consuming
the durable challenge once. The Work Details viewer can show the recorded
consumer verification. This is evidence, not execution or merge authority;
the native runtime stays dependency-free.
[Portable evidence quickstart and trust boundaries](portable/README.md).

## Work Details (0.14 alpha)

A separate optional session workspace correlates real mediated operation
events with a configured Git repository at explicit owner checkpoints.
Read the activity trajectory, agent/application principal and operation
ledger, native request/approval/receipt inspector, branch and revision
history, and exact Explain layers at each checkpoint. It replays recorded
Blood decisions and review plans and inspects retained native journals,
without rerunning external effects. Compact portable evidence receipts
remain distinct from private full exports. Git and runtime observations
are not causal attribution or release authority.
[Work Details quickstart and trust boundary](workdetails/README.md).

## Review control (0.13 alpha)

Owner-local, snapshot-bound approval on top of Explain. The trusted host
re-captures live Git refs or staged index, re-evaluates native Blood
check readiness and the existing approval gate, and records exact report,
policy epoch, required checks, principal, engine/analyzer identity and
expiry. Observed drift or revocation prevents prior approvals from silently
returning. The Control view compares reviewed and current snapshots, retains
historic approval evidence and distinguishes exact unchanged observations
from unmatched historical findings. It exports a point-in-time evidence
receipt for external workflows, never an automatic merge token.
[Quickstart, control boundary and limits](review/README.md#013-owner-controlled-review-observations).

## Explain Review (0.12 alpha)

Optional local source review: read exact committed or staged Git changes,
organize them into a deterministic dependency-layer walkthrough, inspect
changed definitions and source-anchored findings, and export a snapshot-bound
evidence receipt. Blood orders observed/declared groups and evaluates required
check readiness; optional REA static JavaScript analysis is scoped to exact
Git blobs. The offline review experience reveals precise hunks on demand.
This is evidence, not merge authority. [Quickstart and limits](review/README.md).

## Scoped isolation (0.11 alpha)

A narrow, optional Linux x86_64 sealed-compute worker profile extends the
Blood governance kernel. A small Rust broker checks per-packet kernel sender
credentials; a separate native launcher installs a seccomp allowlist before
workload code. Actual acceptance tests reject a same-UID wrong-PID attempt
to execute an already-approved operation, deny direct protected-resource
access and reconcile an interrupted artifact publication. This is not a
general agent sandbox: [isolation trust model and quickstart](isolation/README.md).

## Governance boundary (0.10 alpha)

OMINUS is a product- and model-agnostic control layer: a Blood decision kernel
for mediated operations, exact authority, typed receipts, and auditable recovery.
The optional Studio is a projection, not the control plane. Existing workflow
and composition features remain available.

- Dynamic operation admission with default denial and owner approvals bound to
  request, principal, current policy and expiry.
- Optional stdio MCP gateway and direct application SDK; neither requires a
  model or a workflow-builder UI.
- Durable intent, uncertain-effect reconciliation without resend, hash-chained
  evidence export and offline audit review.
- This is a **mediated alpha boundary**, not an OS sandbox. See the
  [governance quickstart, trust model and tests](sdk/governance/README.md).

### A small, product-agnostic runtime harness, written in Blood.

**Research milestone 0.8: native typed dataflow and verifiable recovery** (Linux x86-64). Independent of the previous Blood Harness demo, DAX, BloodMesh, Dæmon, AI models or UI. A native runtime makes configuration executable: resolve a service graph, check declared authority, derive safe lifecycle changes, coordinate a trusted process host and persist operation intents and settlements before progressing. No AI, Node, Python, server, database, GUI or network is required by the binary. Python and Node are used only by the external integration examples and tests.

## Build and run

From a fresh source checkout, first compile the executable (Blood 0.0.28 and Clang 19):

```sh
mkdir -p bin
(cd src && blood check && blood test --engine native && blood build -o ../bin/ominus)
```

```sh
./bin/ominus compose examples/local.json
./bin/ominus compose examples/authority-escape.json # nonzero + witness path
./bin/ominus profile examples/stack.json
./bin/ominus reconcile examples/local.json examples/updated.json
python3 examples/client.py examples/local.json
node examples/client.mjs examples/local.json
# Actual external worker processes, lifecycle, profile and graph conformance tests:
python3 tests/test_runtime.py
python3 tests/test_workflow.py
python3 tests/test_contracts.py
python3 tests/benchmark.py
```

The Linux binary is an unprivileged command-line build using Blood 0.0.28 and Clang 19.1.7. Native macOS/Windows/ARM64 builds are not yet tested. Rebuild from `src/` with the pinned Blood compiler:
```sh
cd src
blood check
blood test --engine native --show-output
blood build -o ../bin/ominus
```
The test suite requires Python 3 and Node; the core does not link those runtimes. No third-party JavaScript source is included. OMINUS is released under the MIT license. Research reference code is not vendored.

## Core semantics

- A manifest lists plugin identities, revisions, exact service names (encode ABI major in the string, e.g. `storage@1`), dependencies, direct effects and an explicit per-plugin effect ceiling. The profile's grants constrain all ceilings.
- Composition refuses duplicate IDs, ambiguous providers, absent dependencies, dependency cycles and **declared transitive authority escapes**. Cycles and authority escapes produce actual paths in the graph. Validated outputs are canonical with respect to input plugin and dependency order. Invalid-input diagnostic choice may depend on input ordering.
- Mount order is deterministic: the lexicographically first ready plugin wins; shutdown is reverse dependency-safe order. A revision/descriptor/provider change restarts the transitive affected consumers and preserves unaffected processes. A malformed target produces no lifecycle plan.
- Profiles layer literal configuration overlays; ordered changes can add, replace or remove plugins, but grants can only narrow relative to the prior layer. Conflicting operations and missing removals are errors. The base must be a valid composition. Intermediate overlay states don't execute; the assembled result is checked. No eval or executable config.
- All dependencies are treated as possible calls into a provider's full declared authority. This intentionally conservative overapproximation catches implicit privilege through a chain. It may reject safe programs; future method-level contracts may refine it.
- `activate` runs the lifecycle scheduler in native Blood. It dispatches typed start/stop requests to a **trusted external host** and requires the exact ticket in a settlement. Confirmed unchanged failure causes compensation of confirmed earlier operations in reverse dependency-safe order. Unknown, stale, malformed or failed compensation stops with `needs_reconciliation`. This is process lifecycle restoration, not transactional undo of arbitrary business side effects.

## Integration protocol v1

Stateless single-request JSON over stdio, `ominus request`:
```json
{"version":1,"id":"client-request-7","op":"compose","target":{"schema":1,"grants":[],"plugins":[]},"previous":null}
```
Reply correlates `id` and protocol version with a typed `plan` or `change`. For `reconcile`, pass the old manifest as `previous`; for `compose`, use null. The request has a 1 MiB byte limit. No listening socket and no compulsory daemon.

Lifecycle control is an interactive local process protocol:
```sh
ominus activate old.json target.json
```
For every `{"kind":"action","action":{"ticket":1,"operation":"start","plugin":"store","revision":"1","phase":"apply"},...}` frame, the registered host sends exactly one newline-terminated settlement, e.g. `{"ticket":1,"outcome":"ok"}`. The host must already know the actual old active configuration, have trusted implementations mapped by identity, enforce the effects contract, and only return `failed_unchanged` when no operation took effect. Unknown or ambiguous is `unknown`. Terminal statuses: `committed`, `refused`, `rolled_back`, `needs_reconciliation`. A broken connection/abrupt runtime exit before terminal is also uncertain. `tests/test_runtime.py` is a reference trusted host for two real language-agnostic plugin processes; its plugin registry is fixed and deliberately not production sandboxing.

## Durable operation harness (0.2)

A workflow describes typed, product-independent operations, declared service/provider bindings, effect labels, and operation dependencies. OMINUS validates the entire workflow, then produces a deterministic serial topological schedule. A trusted host implements the registered service and reports observations; the native core does not evaluate shell or application code. Use a private local journal directory; effect payloads and observations are stored in cleartext.

```sh
./bin/ominus work-plan examples/workflow.json
./bin/ominus work-start examples/workflow.json path/to/new.journal
./bin/ominus work-inspect path/to/new.journal
./bin/ominus work-resume path/to/new.journal
./bin/ominus work-resolve path/to/new.journal path/to/attestation.json
```

The start/resume commands speak a local interactive newline-delimited JSON protocol. For an effect frame containing an exact run ID, ticket, provider, revision, capability, service and payload, the host sends `{"run_id":"work-a","ticket":1,"outcome":"ok","observed":"external receipt"}`. The host must not return `failed_unchanged` unless it knows no mutation occurred. `unknown` is a first-class result. The runtime saves the intent via Blood's stable durable atomic file replacement (file and directory flush), then emits the request. A settlement must be persisted before any next effect dispatch. A cooperative lock serializes start/resume/reconcile for the same journal. `work-inspect` derives the current state from the recorded history without live effects.

If the process dies after recording intent, the runtime will never automatically retry the unresolved operation. A trusted operator/host may attest an exact run+ticket with definitive external evidence using `work-resolve`; the runtime records that reconciliation and moves forward only if confirmed successful. A nonempty attestation is not itself proof of correctness: the host/operator is trusted to check actual external receipt evidence. The included Python test literally kills the native process before and after SQLite commit; confirms the unresolved journal; verifies the external receipt; resumes and asserts exactly three distinct real commits. It also tests cooperative locking, stale/malformed replies, corrupt history, unchanged failure and terminal resume.

## Typed method contracts and safe replacement (0.3)

An optional catalog inside a workflow binds every operation to a specific service, method, declared effect, closed JSON input object and closed JSON output object. The catalog is stored in the durable workflow snapshot; each request carries its declared catalog ID. Legacy 0.2 workflows and journals still decode and inspect without a catalog. New typed workflows validate the actual JSON payload during preflight, before creating a journal or dispatching an effect.

```sh
./bin/ominus work-plan examples/typed-workflow.json
./bin/ominus contract-diff examples/contracts-v1.json examples/contracts-v2.json
./bin/ominus contract-diff examples/contracts-v2.json examples/contracts-v1.json
python3 tests/test_contracts.py
```

The first catalog comparison is backward-compatible; reversing it produces native diagnostics for input narrowing and output widening. A replacement must accept every previously admitted input (contravariance), promise only outputs acceptable to prior clients (covariance), retain every old method and retain its declared effect label. This is a conservative compatibility analysis for closed flat JSON objects with required/optional primitive fields, exact kind matching and bounded string byte lengths. Unknown and duplicate keys are rejected. It isn't full JSON Schema or a semantic proof that the provider will honour its contracts. Changing a field's primitive kind is conservatively breaking even where a wider type might theoretically suffice. Catalog diff is an explicit preflight API, not yet automatically connected to the lifecycle replacement command.

If a host reports `ok` after executing an effect but violates its output contract, the runtime records **unknown**, rather than falsely accept the success or retry. The matching run/ticket and a valid typed attestation must resolve uncertainty. The included real SQLite test commits an external mutation then sends a wrong-typed receipt, confirms further operations are blocked, rejects invalid attestation, verifies the actual external receipt and completes exactly three distinct effects. Structural replay rejects a forged successful record with an invalid output. Catalog IDs are declared labels, not cryptographically authenticated code/artifact identities. A compromised host or coherent journal rewrite remains out of scope.

## Bounded recovery verification

The pinned Blood `verify` package is a test-only dependency. `src/recovery_proof_tests.blood` reconstructs real `WorkJournal` records and calls the production `inspect_work` function at each state, against an independently implemented reference automaton. The model uses two typed tasks, twenty record actions at every legal prefix (wrong tickets, stale run IDs, malformed outputs, forged requests, ordinary/reconciled/unknown outcomes), and reaches closed coverage of **661 states, 660 edges, depth seven**. A deliberately planted retry-on-uncertainty result fault is caught by the two-step witness `[0,6]` (intent then unknown settlement). The full native suite has 15 passing tests. This is a bounded conformance proof of the inspector on that model; actual storage durability, arbitrary host code, liveness, unbounded schedules, and real hardware faults are not covered. Separate process-kill and external-effect tests exercise the actual VM filesystem and SQLite host.

## Plug into existing applications and agents

OMINUS can be used directly through its native CLI/stdio protocol or the optional Python and Node SDKs. Both SDKs include an explicit host method registry that binds provider, revision, service, method, effect and contract ID. The host registry refuses unregistered operations before invoking application code, converts thrown handlers to uncertain outcomes and leaves reconciliation explicit. The same Blood workflow recovered against two independently implemented real effect hosts (SQLite in Python and receipt files in JavaScript). A separate read-only MCP STDIO adapter exposes composition, method compatibility and workflow planning to MCP clients; it does not grant effect execution authority. Wire tests cover modern discovery and legacy handshake. The official Python MCP SDK 1.29.0 was tested with the legacy version. See [Integration adapters](sdk/README.md).

## OMINUS Studio (primary optional app)

Run `python3 studio/server.py` and open `http://127.0.0.1:8791`. Studio 0.9 connects to the native Blood runtime and provides a persistent workspace, interactive dependency graphs, editable typed workflows, profile/extension management, actual journal history and receipt recovery, captured configuration drift, historical forks, portable workflow packs, application-host registration and host binding inspection, a command palette and contextual inspector. Run `python3 studio/launch_example.py` for the optional two-application example. See [application host integration](sdk/host_bridge/README.md). See [Studio guide](STUDIO.md) for REA research, limits and tests.

## Native dataflow (0.8)

Schema 2 workflows can bind a primitive input field to a required, compatible
output field of a declared **direct** dependency. This is a deterministic,
bounded typed link, not interpolation or a model call. The planner refuses
missing/optional producer outputs, kind or size incompatibility, duplicate
targets, literal collisions, cycles and undeclared effects.

`work-plan` lists template requests and explicitly identifies `deferred_tasks`.
Never dispatch a plan template; a host executes only the actual `effect`
frames issued by `work-start` or `work-resume`. For each linked operation,
the Blood interpreter resolves exact input bytes from previously definitive
journal settlements, validates the resolved contract, and persists those bytes
before dispatch. Unknown outcomes block all later operations. Inspection checks
every intent against reconstructed input bytes. Oversized resolved inputs are
reported as `blocked_input` with no downstream dispatch; prior committed
effects remain recorded. This is serial execution in a trusted host, not
arbitrary data secrecy, transaction atomicity across applications, a sandbox,
or authenticated/tamper-proof storage.

Try `examples/dataflow-workflow-pack.json` via Studio's Application hosts →
Import receipt chain, or convert the portable v2 pack with either SDK. Schema
1 workflows and prior journal formats remain supported. Run
`python3 sdk/python/test_dataflow.py` for preflight, recovery and primitive
dataflow checks. The native test-only bounded oracle explores 661 states /
660 edges for a two-operation linked workflow; it rejects a planted forged
consumer input mutant. It does not prove all possible workflows.

## Legacy workbench (0.4 research surface)

```sh
python3 workstation/server.py
# Open http://127.0.0.1:8787
```

The workstation is a separate stdlib-only Python HTTP adapter and browser UI. Core composition, authority checks and workflow state are obtained from the compiled Blood binary. Profile selection, editable JSON, graph and authority witness, baseline replacement preview, closed method-contract editor and compatibility comparison, operation timeline, event inspector, and real SQLite lab with injected lost acknowledgement or invalid typed success output and verified receipt recovery are implemented. The lab's host is restricted to bundled synthetic operations; no arbitrary shell, file target, network, or AI model is executed. It binds only to loopback, checks host/origin and session token, and uses a private temporary lab directory by default. It is not a multiuser or public-facing service. Desktop and 390px mobile interaction were tested in Chromium; the app is not yet installed on a Mac or phone. The full DeepSeek UX benchmark is a goal, not a claim of parity: plugin marketplace, general extension UI, persistence of user profiles and scalable journal search/forks remain future work.

## Limits and next work

OMINUS is a research runtime, not production security or a general process sandbox. Graph checks are structural/declared-authority analysis, not formal verification of arbitrary code. A plugin can lie about its manifest; strong guarantees require a host enforcing actual capability/resource boundaries. Trusted local stdin/stdout has no external authentication. Lifecycle activation itself is not journalled yet; durable operation execution is separate. A journal keeps logical history in an atomically replaced snapshot; it is not cryptographically authenticated or a distributed exactly-once protocol. A crash between external commit and persisted settlement requires external reconciliation, by design. File locking is cooperative, not protection against hostile concurrent processes. No hardware power-loss qualification or malicious filesystem validation has been performed. Terminal history is replayed structurally, not rerun. Workflow payload/observation boundaries are limited to 4096 bytes, max 64 operations, one serial runtime and a bounded private journal. No arbitrary model code, dynamic service calls, general retry policy, parallel scheduler, or external plugin sandbox yet. CLI file mode outside workflow assumes trusted bounded local input. Linux x86-64 tested; Mac and ARM64 remain untested. No speed superiority or feature parity with DeepSeek is claimed.

Next: journal the plugin lifecycle, enforce method-level contracts at the capability transport and lifecycle boundary, add explicit immutable artifact/identity checks, bounded model verification of recovery schedules, conformance adapters, and a deeper extensible workstation. See RESEARCH.md, UI_ACCEPTANCE.md and evidence/.
