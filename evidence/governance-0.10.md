# OMINUS 0.10 governance alpha — VM evidence

Scope approved: a reusable governance/audit control layer; optional Studio.
This milestone adds dynamic operation admission (Blood) and a narrow local
MCP/application boundary. It does not claim OS-level enforcement.

## Reproduced results
- Blood pinned 0.0.28 with clang 19: check + build passed, 21/21 native tests.
- 72 finite independent oracle combinations passed (rule match, explicit deny,
  ambiguity, approval identity/policy/request/expiration, contract rejection).
- 4 end-to-end governance tests passed, including independent stdio client,
  ordinary Python application, caller separation, approval expiry/revocation,
  policy revision drift and changed input refusal.
- Independent artifact host committed then exited without acknowledgement.
  Gateway remained uncertain across restart; actual host invocation witness
  was one perform and one verify. Reconciliation committed with one artifact.
- Evidence-chain mutation and truncation against a retained head were rejected.
- Official MCP Python SDK 1.29.0 negotiated 2025-11-25 and completed mediated
  owner approval, effect and receipt.
- Existing Python, JS, typed dataflow, host transport and preflight MCP tests
  passed. SDK single local propose + dispatch measured about 199 ms in one
  observed run; this is not an isolated kernel benchmark or production SLA.
- Offline audit sample: three operation records, 12 events and two durable
  receipts. Browser verified expandable exact evidence and narrow layout.

The demo contains only disposable VM data. A consistent local SHA-256 chain
without a trusted independent checkpoint is not proof against privileged
rewrites. The owner-software boundary is trusted; no general-purpose sandbox,
remote access enforcement, cryptographic identity, or model determinism claim.
