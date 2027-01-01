# Portable evidence · 0.15 alpha

A small optional, local-only cross-product handoff. One product (consumer)
issues a short-lived challenge for an **exact expected observation**.
An explicitly authorized owner-side OMINUS issuer rechecks its local source,
then signs a narrowly scoped observation. A different process verifies
with its independently pinned Ed25519 public key and transactionally consumes
that exact challenge. The receiving product can use the evidence in its own
workflow; OMINUS does not take over workflow ownership or execute anything.

This is not a remote attestation, certificate-based identity, general
authorization service or proof of external side effects. **Binding a
signature to a recorded observation is distinct from deciding what to do.**
The core Blood binary remains unchanged and is used for native decision,
review-plan and journal rechecks. Crypto uses stock OpenSSL, not a new
Blood or Rust cryptographic implementation. Native runtime stays free of
OpenSSL dependency unless the optional adapter is invoked.

## Owner and consumer setup

Linux reference profile uses trusted `/usr/bin/openssl` (OpenSSL 3.5.10
tested) plus Python stdlib/SQLite and the existing native Blood runtime on
the issuer. The **consumer is a single-file Python/OpenSSL verifier**. Copy only
`portable/receipts.py` for the `init`, `challenge`, `consume` and `accepted` commands; no repository modules or Blood engine need to be installed. It was tested from an isolated directory with Python isolated mode. It validates
the trusted issuer's signature over the exact typed observation and
retains its own challenge store. It does not receive underlying private
source or independently prove the issuer's native computation.

The issuer explicitly creates an unencrypted Ed25519 key in a private
0700 directory outside any Git checkout; the private file is 0600.
Treat it as a local development key, not a production HSM. Protect it
and the trusted issuer process, OS identity, installed binary, source
directories and clock. Never distribute or commit the private key.
Copy **only** `public.der` to the intended consumer by a trusted route;
the consumer owner verifies the SHA-256 key fingerprint out of band.
No automatic trust of a key in a receipt, no trust on first use.

```sh
# Owner side, outside Git
python3 portable/receipts.py keygen --keys /absolute/private/issuer
# Consumer side, after explicitly verifying the public key fingerprint
python3 portable/receipts.py init --consumer /absolute/private/consumer \
  --public /absolute/trusted/public.der --issuer my-ominus --audience workflow-A

# The consumer creates binding.json from its own expected session, selected
# operation, checkpoint, revision and review evidence. Example schema below.
python3 portable/receipts.py challenge --consumer /absolute/private/consumer \
  --binding binding.json --ttl 300 --max-age 300 --out challenge.json

# Issuer owner exchanges challenge.json deliberately, checks audience and
# source, and chooses the configured owner-local Work Details directory.
python3 portable/receipts.py issue --keys /absolute/private/issuer \
  --challenge challenge.json --source /absolute/private/session-a \
  --issuer my-ominus --audience workflow-A --out signed.json

# Consumer verifies against its own stored challenge and pinned key.
python3 portable/receipts.py consume --consumer /absolute/private/consumer \
  --envelope signed.json --out accepted.json
# Retry of this same challenge is refused. Read the recorded result instead:
python3 portable/receipts.py accepted --consumer /absolute/private/consumer \
  --nonce EXACT_CHALLENGE_NONCE --out recovered-accepted.json
```

This is an explicit owner command, not an agent-accessible signing server.
The issuer must independently decide to sign for this consumer; a challenge
file alone is not authority. Source must be the actual owner-local state,
not a user-supplied unsigned receipt. For a review preflight use the
configured 0.13 review state directory as `--source` and supply the exact
reviewed report via `--report /path/to/reviewed.json`. The issuer performs
live preflight recapture, so drift is refused when the consumer expected the
old positive observation. Work Details signing is a retained checkpoint
observation, NOT live Git freshness; the observation time is the checkpoint
completion time, not the signing time. A positive review observation's
signed expiry is also bounded by the native owner approval expiry.

The example demo creates the expected binding from the actual known fixture
projection. In a real integration the consumer must derive its expectations
from its own workflow intent and independently retained identifiers, never
accept a signer-provided binding automatically as a policy decision.

### Exact expected binding

For session evidence:

```json
{
  "kind": "session",
  "session_id": "<32 hex>",
  "checkpoint_head": "<64 hex>",
  "gateway_head": "<64 hex>",
  "git_head": "<40 or 64 hex>",
  "review_snapshot": "<64 hex>",
  "review_report": "<64 hex>",
  "engine_sha256": "<64 hex>",
  "operation_id": "<32 hex>",
  "principal": "application",
  "state": "committed"
}
```

For review evidence: the exact object has `kind: "review"`, current
`snapshot_id`, `report_digest`, `reviewed_snapshot`, `reviewed_report`,
`git_head`, `request_digest`, `policy_digest`, `engine_sha256`, configured
`principal` and expected observed `state` (e.g. `approved_at_observation`).
The issuer will not turn a negative or unknown state into a positive one.

### Interoperability and trust limitations

- Challenge and signed payload have closed versioned schemas. Canonical
  JSON is sorted-key, compact, ASCII-escaped, integer-only for timestamps;
  accepted fields are bounded ASCII identifiers/digests. Duplicate keys
  and non-finite numbers are rejected. Payload is signed directly with
  Ed25519 (no prehash), using domain bytes
  `OMINUS\x00portable-observation\x00v1\x00` followed by canonical JSON.
  Signature is standard base64, exactly 64 raw bytes. Public key is RFC
  8410 Ed25519 DER SPKI. See
  [OpenSSL pkeyutl documentation](https://docs.openssl.org/3.5/man1/openssl-pkeyutl/).
- Each consumer chooses fresh random 256-bit nonce, explicit issuer and
  audience, pinned DER key fingerprint, exact expected binding, challenge
  expiry and maximum observation age. The signed envelope binds the
  challenge digest, all of those scope identities and exact source digest.
  The consumer checks its own local persisted challenge before verification,
  then checks time again before committing a single acceptance via SQLite
  `BEGIN IMMEDIATE`. Two separate processes racing the same nonce can
  accept only once. A deliberate new challenge can request the same historical
  observation within its age bound; this is not global event deduplication.
- If output delivery fails after transaction commit, recover the stored
  accepted result with `accepted`. An accepted record is historical;
  it is not renewable authority. No automatic challenge sending or source
  discovery. Consumer state rollback, key compromise, trusted-clock rollback
  and dishonest issuer are outside this local reference profile; a protected
  trust store and independent time/checkpoints are required for production.
  The adapter does not claim to authenticate any real external effect.
- Data sent includes scope/operation identities, hashes, observed state
  and timestamps, not raw source, route argv, prompt or host payload.
  These identities may still be sensitive. Use an appropriate private
  transport. The sample fixture public key, challenge, envelope and
  historical accepted record are disposable demonstrations only.

### Work Details UI

```sh
python3 portable/receipts.py render-session --consumer /absolute/private/consumer \
  --nonce EXACT_CHALLENGE_NONCE --source /absolute/private/session-a \
  --out verified-work.html
```

The local renderer reads the previously accepted consumer record, matches it
against the exact retained session digest and checkpoint, replays native
evidence and shows the issuer/audience/pinned fingerprint, operation,
nonce, verification time and expiry. This offline HTML records what the
consumer verified then; it does not pretend to check live validity, Git
freshness or authorization. The original `work-observation.v1` receipt
remains an unsigned evidence projection. Use the signed envelope and your
consumer store when you need actual cryptographic verification.

## Tests

```sh
python3 portable/test_receipts.py
python3 portable/demo.py /tmp/new-portable-evidence-demo
CHROMIUM=/path/to/chrome python3 portable/test_browser.py /tmp/new-portable-evidence-demo
```

The demo runs independent processes, verifies a real session observation,
refuses replay, renders the acceptance and deletes the transient key and
consumer state on normal exit. No private key is packaged. It intentionally
does not dispatch, approve or merge anything on a real user's repo.
