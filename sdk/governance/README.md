# OMINUS Governance — 0.10 alpha

A **model- and product-agnostic mediated control boundary**, not an agent loop,
agent chat UI, general-purpose OS sandbox, or replacement for existing tooling.
Register a small set of typed effects; let an existing application keep its
own logic. OMINUS authorizes exactly those effects and records the outcome.

## Architecture and trust

- **Blood** (`src/governance.blood`): pure dynamic single-operation decisions.
  The existing composition graph and closed method contracts must pass first.
  Exactly one matching principal/service/verb/effect rule is required. Explicit
  deny and ambiguous/missing rules fail closed. Owner approval is scoped to
  principal, exact request digest, exact policy digest and expiry.
- **Blood** (`src/workflow.blood`): durable intent, typed settlement, inspect
  and reconciliation. Unknown effects are not retried.
- **Python stdlib boundary**: owner-private SQLite, transaction + advisory lock
  around admission/dispatch, client idempotency keys, canonical SHA-256 digests,
  configured principal and clock, fixed registered host route + instance,
  append-only event records. Python does not choose allow/deny. A policy snapshot
  is read at each execution; changes after durable admission do not undo an
  in-flight external effect.
- **MCP adapter**: stdio, legacy initialize protocol (tested 2025-11-25).
  Caller declares an operation, reads its own state, and requests execution.
  No approval, revocation, raw command, policy edit, recovery or host route
  tool is exposed. Configure principal and data path on trusted side.
- **Owner CLI**: review, approve exact digests, revoke before dispatch,
  reconcile uncertain outcome via original adapter's read-only receipt check,
  export evidence. No implicit approval from model text.
- **Optional offline report**: reads exported JSON, independently recomputes
  the hash chain and renders expandable details. Not a second authority.

The gateway is **mediated**, not **enforced** against hostile local code.
In this development configuration same-account processes are trusted. A caller
able to modify the database, environment, policy, executable or adapter, or
directly access protected resources, can bypass it. Do not run a hostile agent
under the gateway owner's OS identity. A production deployment needs an
authenticated broker, distinct OS identities / sandbox, resource isolation,
and externally protected checkpoints; Rust is a sensible candidate for this
boundary, not a requirement for the pure kernel. No claim of deterministic
LLM outputs, exactly-once external services, remote attestation, authenticated
host code, or general OS-level policy enforcement is made.

## Try it (Linux, Python 3.10+, native OMINUS binary)

From the repo root:

```sh
# Creates private example directories, no writes to external resources
python3 sdk/governance/demo.py ./governance-local

# Configure this as an MCP server in your existing client; the owner controls
# the command arguments, including principal (never client-supplied).
python3 sdk/governance/mcp_gateway.py --data ./governance-local --principal agent
```

Example MCP config shape (adjust paths to absolute paths expected by client):

```json
{
  "mcpServers": {
    "ominus": {
      "command": "python3",
      "args": ["/path/ominus/sdk/governance/mcp_gateway.py",
               "--data", "/path/governance-local", "--principal", "agent"]
    }
  }
}
```

Tools:

1. `ominus_propose` with `{"key":"note-1","service":"artifact@1","verb":"publish","arguments":{"value":"Release note"}}`.
   Same principal/key + same exact canonical arguments returns the same operation.
   Different arguments on the same key are refused, not silently reapproved.
2. Owner reviews the exact proposed request and active policy digest:
   `python3 sdk/governance/owner.py --data ./governance-local review OP_ID`.
3. Owner, after independently deciding, runs the command below with the
   **displayed** digests; stale review is refused.
   `python3 sdk/governance/owner.py --data ./governance-local approve OP_ID REQUEST_DIGEST POLICY_DIGEST --ttl 300`.
4. `ominus_execute` with `{"operation":"OP_ID"}`; read `ominus_status`.
   The gate rechecks the current policy and expiration. It returns a typed
   receipt on terminal success. Do not submit a new key to bypass uncertainty.
5. `owner.py ... revoke OP_ID` clears a pending owner approval.
   `owner.py ... recover OP_ID` checks the originally admitted adapter, not a
   newly configured destination; does not re-dispatch. If exact receipt cannot
   be established, state remains uncertain.

For trusted existing Python applications, import `Gateway` from the optional
`sdk/governance` adapter and call `propose(principal,key,service,verb,args)`,
`execute(principal,id)`, and `status(principal,id)`. The demo's application
principal is explicitly allowed; the agent requires approval; the blocked
principal is denied. Applications are not required to declare whole workflows.
The gateway internally creates a single-operation native workflow. Untrusted
applications should not receive direct access to the owner database or Python
object. An isolated IPC boundary is planned.

## Evidence (private by default)

```sh
python3 sdk/governance/owner.py --data ./governance-local export > evidence.json
python3 sdk/governance/audit_report.py evidence.json audit.html
# If you have separately protected the chain head:
python3 sdk/governance/audit_report.py evidence.json audit.html --checkpoint HEAD_SHA256
```

The export contains the exact native decision input/output, accepted approval,
dispatch intent, pinned route and original native journal/receipt. It can
contain sensitive arguments/output and owner-configured routes. Keep it private,
never place secrets in argv, redact only in a derivative report, and protect
the original separately. Sequence and prior hash detect accidental modification
or deletion; only a trusted external head makes rollback/rewrite detectable
against privileged modification. Report generation refuses inconsistent data.
The head supplied by the export itself is not independent authentication.
SQLite event append and state update are atomic; the host effect is external,
so the durable intent precedes it. A crash before native journal creation
remains uncertain by design. The boundary serializes operations; no parallel
throughput claims. A fresh idempotency key represents a different request.

Run a **real** disposable example and review the generated HTML:
```sh
python3 sdk/governance/run_demo.py ./governance-demo
# Open ./governance-demo/audit.html in your browser.
```

The example creates two artifacts: one approved and one recovered after the
adapter exits after committing; one explicitly denied operation creates none.
The report uses those actual events and receipts, not mock telemetry.

## Verification

```sh
python3 sdk/governance/test_gateway.py
python3 sdk/governance/test_policy_matrix.py
# Optional: installed official MCP SDK required, not a runtime dependency
python3 sdk/governance/test_official_client.py
```

End-to-end tests cover the separate stdio MCP client and direct application
adapter, cross-principal denial, duplicate-key conflict, unknown/invalid inputs,
stale policy and expired/revoked approval, failed host acknowledgement after
durable publication, externally counted perform/verify invocations, recovery
without resend, and evidence alteration/truncation against a retained head.
Native tests cover missing/duplicate/deny rules, exact owner approval
bindings/expiry, composition and contract rejection. Existing graph, workflow,
dataflow, host-bridge and SDK tests remain applicable.

## Next milestones (deliberately out of scope here)

1. Real isolation: authenticated broker and least-privilege worker/host
   identities, protect policy + evidence from agent-owned processes.
2. Explicit work/session IDs across applications and provenance projection
   in Studio (observed vs mediated vs enforced).
3. Read-only Git evidence: repo identity, baseline commit, worktree diff,
   artifact digest. Add scoped, reviewed commit/push effects only after
   isolation works; no general Git manager or arbitrary shell tool.
4. Durable policy revision management, signed/checkpointed audit export and
   crash/concurrency/latency benchmarks across multiple independent clients.
