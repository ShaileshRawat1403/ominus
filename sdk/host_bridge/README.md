# OMINUS application-host bridge (0.7 experiment)

OMINUS Studio can invoke a developer's explicitly trusted local adapter through
bounded JSON stdio. The adapter is a separate process; it owns application
state, durable receipts, and verification. Blood owns composition, typed
contracts, deterministic serial execution and journal transitions.

## Try both example hosts

Run from the checkout after building the native binary:
```sh
python3 studio/launch_example.py
# Open http://127.0.0.1:8791
```
The optional launcher creates a private, separate example workspace and a
private artifact notebook. It does not modify the default Studio workspace,
download a model, expose a network service beyond Studio's loopback HTTP, or
run any workflow automatically. Select **Application hosts**, select the
notebook and **Import example**. Validate the workflow and inspect **Host
bindings**. Normal execution produces two actual notebook text artifacts and
one SQLite audit receipt. The files stay in the local demo data directory.
The test-only `--test-drop-ticket-one` adapter option intentionally exits after
its first durable commit and before responding; it is absent from the launcher.

## Integrate another product

Create an owner-only registry JSON at a location you control, mode 0600:
```json
{
  "schema": 1,
  "hosts": [
    {
      "id": "my-app",
      "name": "My local application",
      "instance": "32-lowercase-hex-characters-here",
      "argv": ["/absolute/path/to/my-adapter", "--configuration", "/absolute/path/to/config"],
      "bindings": [
        {
          "provider": "my-app", "revision": "1",
          "service": "notes@1", "verb": "publish",
          "effect": "notes.write", "contract_id": "notes-pack@1"
        }
      ]
    }
  ]
}
```
Replace the illustrative instance with a stable, independently stored 32-hex
ID. Start Studio using `python3 studio/server.py --host-registry /path/to/hosts.json`.
The exact registry identity includes provider, revision, service, verb, effect
and contract ID. Only the application's owner can configure the command.
Workflow packs cannot supply executable paths, arguments, host registration or
authority; imported definitions cannot install a host. Each request starts the
same configured argv without shell evaluation; the native request is data on stdin.

### One request / one response

Use UTF-8 JSON, newline-terminated, at most 65,536 bytes including newline.
Protocol string `ominus-host-v1`. Echo the expected independently configured
instance. A `ping` request includes version, instance, and op; respond with
version, instance, `status: "ready"`, and `bindings` containing supported
identity objects. Identity or method mismatches fail the health probe.

A `perform` request includes `request`, the actual native effect request.
Validate the entire binding and identity, execute the exact effect at most once
per native request, and report the definitive output only after committed state.
For an uncertain effect, return `unknown`; never claim `failed_unchanged`
unless no effect occurred. Return version, instance, run_id, ticket, outcome,
and observed. The observed field is a string containing the typed JSON response
when a contract applies. The bridge verifies response identity and bounds;
Blood validates the output contract.

A `verify` request includes the same request and must be **read-only**. Answer
`ok` only if the adapter's own durable receipt matches the exact request and
provides its original valid typed output; otherwise answer `unknown`. The
runtime reconciles only after a matching verified response. An adapter crash,
timeout, malformed response or lost acknowledgement after dispatch becomes
unknown and must not trigger an automatic retry. Studio pins binding, host ID
and instance in launch metadata; recovery refuses a mismatching configured
instance or unavailable original host.

## Boundary and limits

The adapter is trusted local application code. This is not an OS sandbox,
cryptographic attestation, authenticated remote transport, or unbounded workflow
proof. Register only code you have independently authorized. A malicious
same-user process able to change registry, launch metadata or application state
can lie about receipts. The adapter subprocess is bounded to one response and
a 3-second exchange (a gateway route may set its own
`seconds`, 1 to 120, for `perform`), but arbitrary trusted descendant processes are not
contained. Studio serializes recovery. Current transport uses portable local
stdio rather than Unix sockets (not available in the development VM).
A developer can use Python, Node, a native binary, or any executable capable
of the defined stdin/stdout protocol.

```sh
python3 sdk/host_bridge/test_protocol.py
CHROMIUM=/path/to/chromium python3 studio/test_hosts.py
```
The browser test creates real artifact and SQLite receipts, makes the artifact
adapter exit after its first commit before replying, refuses the original host
when offline or when its instance ID changes, then verifies the exact receipt
and resumes. Two distinct text artifacts and one audit row, no duplicates.
