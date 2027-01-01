# Portable evidence 0.15 — acceptance (Linux VM)

This is an optional reference issuer/consumer protocol, not production
identity, a general authorization service, or a production sandbox.
Existing native Blood 0.12 binary unchanged (SHA-256
`bddf1c4697d1ed73a6cc1ed024a51b1e0c7473105cb196ce3c48ae8e3b5c675a`).
Issuer rechecks native decisions, review-plan and journal observations.
Consumer uses a single Python file (stdlib + trusted OpenSSL 3.5.10),
without the runtime or repository modules. Same-UID OS and key state
remain trusted.

## Verified experiment

`python3 portable/demo.py NEW_DIRECTORY` used a real disposable Work Details
session (five Git checkpoints, twelve gateway events, three mediated
operations). Independent processes generated a challenge, issued a signed
Ed25519 observation from the actual retained native-rechecked session
state, accepted it using a pinned public key and exact scope, then refused
a repeated consumption. The result is a historical accepted observation,
not an authorization to execute. The temporary signing key and state were
removed on normal exit. Only ephemeral public fixture evidence is packaged.

## Actual acceptance

- **9/9** new portable tests. Separate CLI processes, independently pinned
  key and exact expectation, persisted recovery after acceptance, actual
  replay rejection and a two-process consumption race with exactly one
  success. Copy only verifier file to isolated directory, use Python
  isolated mode to execute init/challenge/consume/accepted without native
  executable or source dependencies. Tampered payload and valid signature
  produced by wrong key both refused; failed attempts did not consume the
  nonce. Wrong audience, unknown challenge, checkpoint, Git head, operation
  ID, principal, state and review digest refused. Expired or stale source
  observation refused. Live review result after owner revocation or Git
  drift refused when consumer expected an earlier positive observation.
  Signed review expiry bounded by approval expiry. Non-Ed25519 key,
  duplicate JSON and key generation inside checkout refused.
- Actual generated Work Details browser preview: recorded accepted
  signature and expected scope, issuer and audience, pinned key fingerprint,
  operation, nonce, verification and expiration time, exact accepted
  report download, mobile layout at 390px. No claim of live validation
  in the offline UI. Chromium Chrome for Testing 159.
- REA 7.2.0 structure-only exact current JS bytes:
  `workdetails/static/app.js`, one parsed file, 3420 AST nodes,
  zero parse failures. SHA256
  `3b42ee8cd76b32fcdcf1c87bb9f23b23bc159781fb6c041af9ea5a317533e0a4`.
  This is static parse coverage, not runtime security.
- Regression: Work Details 9/9, review control 10/10, review integration
  6/6 with REA, native 72-case admission matrix, gateway 4/4, narrow
  Linux isolation 3/3 with six kernel-level direct access denials.

## Trust

The consumer verifies a signed observation from its configured issuer,
not the truth of physical side effects. It must choose its own exact
expectations and trust the pinned key out of band. Receipt security is
limited by the trusted issuer, owner-local private keys, clock and
consumer state. A recorded challenge acceptance is historical, not
revocation-proof live authorization. A deliberately fresh challenge
can request the same still-recent observation; consumer workflow
idempotency is separate. No automatic network signer, product dependency,
arbitrary merge/push or change to the native runtime. See
[portable trust model](../portable/README.md).
