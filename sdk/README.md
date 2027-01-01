# Integration adapters

OMINUS does not require an agent, model, application framework, Node or Python.
These optional adapters sit outside the native Blood core.

## Python

```python
from ominus import Runtime, HostRegistry

runtime = Runtime("./bin/ominus")
profile_plan = runtime.compose(profile)
operation_plan = runtime.plan(workflow)
host = HostRegistry()
host.register(provider="ledger", revision="1", service="ledger@1",
              verb="append", effect="ledger.write", contract_id="ledger-spec@1",
              handler=my_application_function)
report = runtime.start(workflow, "private/run.journal", host)
```

Import from `sdk/python` (e.g. add that directory to the Python path). The callback receives a request bound to run, ticket, provider, service, revision, method, effect, contract ID and payload. It returns `{"outcome": "ok", "observed": "{...}"}` after definitively committing its external operation, `failed_unchanged` only when no effect occurred, or `unknown` when uncertain. Typed output is encoded as a JSON string. A thrown callback or malformed settlement is treated as unknown, never retried by the SDK. An exact registration mismatch is rejected before dispatching the handler. A handler is trusted application code and can access resources outside the registry; this is not OS isolation.

The runtime can inspect a journal, resolve a matching uncertain effect after external evidence has been checked, and resume. It never automatically resolves uncertainty. The SDK's methods do not authenticate a host's attestation against external systems; application developers own that check.

## Node

```javascript
import {Runtime, HostRegistry} from "./sdk/javascript/ominus.mjs";
const runtime = new Runtime("./bin/ominus");
const host = new HostRegistry();
host.register({
  provider:"ledger", revision:"1", service:"ledger@1",
  verb:"append", effect:"ledger.write", contract_id:"ledger-spec@1"
}, async request => await applicationHandler(request));
const report = await runtime.start(workflow,"private/run.journal",host);
```

Identical native workflow and registry semantics. JavaScript may use asynchronous handlers; the native runtime owns the deterministic serial execution and durable intent/settlement.

## Portable Studio packs

Export a validated saved workflow from Studio or use
[`examples/receipt-workflow-pack.json`](../examples/receipt-workflow-pack.json).
The pack is a model-independent JSON declaration (format
`ominus-workflow-pack-v1` or `ominus-workflow-pack-v2`) containing the profile, tasks, contracts and display
names. It never installs executable plugins, creates credentials or grants
external authority, includes a previous run's journal, or calls a host.
It may contain private payloads; inspect before sharing.

Python:
```python
from ominus import Runtime, workflow_from_pack
import json, uuid
runtime = Runtime("./bin/ominus")
workflow = workflow_from_pack(json.load(open("workflow-pack.json")), uuid.uuid4().hex)
plan = runtime.plan(workflow)
# Review plan; execute only with an explicit trusted HostRegistry.
```

JavaScript:
```javascript
import {Runtime, workflowFromPack} from "./sdk/javascript/ominus.mjs";
import {readFileSync} from "node:fs";
import {randomUUID} from "node:crypto";
const runtime = new Runtime("./bin/ominus");
const workflow = workflowFromPack(JSON.parse(readFileSync("workflow-pack.json","utf8")), randomUUID());
const plan = runtime.plan(workflow);
```

The converter is deliberately data-only. Native plan validation is required;
actual effects are allowed only through the calling application's explicit
registry. The SDK integration tests use the same pack format with separate
SQLite and file-receipt host implementations. Studio independently checks
native composition and plan before saving an imported pack.

## Standalone application hosts in Studio

Studio 0.7 supports explicit trusted local application adapters via bounded stdio. See the [host bridge guide](host_bridge/README.md) for configuration, protocol, real artifact publishing and recovery. Direct SDK embedding remains independent of Studio.

## MCP planning adapter

Launch `python3 sdk/mcp/server.py` as a local STDIO MCP server. It exports four **read-only** tools:
- `ominus_compose`: check declared plugin graph and authority.
- `ominus_contract_diff`: verify replacement input/output compatibility.
- `ominus_plan`: plan operations before execution.
- `ominus_reconcile`: preview safe plugin restarts.

Example local MCP server configuration for clients that use the mcpServers format (adjust paths to your checkout):

```json
{
  "mcpServers": {
    "ominus": {
      "command": "python3",
      "args": ["/absolute/path/to/ominus/sdk/mcp/server.py"]
    }
  }
}
```

The adapter implements a small planning-only tool surface using [2026-07-28 MCP discovery and per-request metadata](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) and older initialization-based revisions 2025-11-25/2025-06-18. It does not expose arbitrary filesystem operations, command execution, model calls, journal resolution or effect execution to an agent. It does not sandbox another agent's independent tools. A product can use the SDK for its explicit mediated effects; the MCP planning agent can propose and validate operations, but execution authority stays with the host. No claim of complete MCP conformance or compatibility with every agent host.

## Checks

```sh
python3 sdk/python/test_sdk.py
node sdk/javascript/test_sdk.mjs
python3 sdk/mcp/test_mcp.py
python3 sdk/mcp/test_official_client.py # optional, requires official Python MCP SDK
```

The Python application really commits SQLite mutations; the JavaScript application really creates durable receipt files. Both inject a failure after an effect, explicitly verify the external receipt, reconcile and resume without duplicate effects. Unknown registered host operations do not execute. The bare-wire MCP test covers both supported lifecycle styles as well as unregistered tool and path rejection. The installed official Python MCP SDK v1.29.0 successfully negotiated 2025-11-25 and called the real native planner.

SDK callbacks and local processes have no production deadline, authenticated transport or operating-system sandbox yet. Use a private journal directory. The thin adapters are deliberately independent of host application domain and the optional UI.


### Typed dataflow

V2 data packs are converted into workflow schema 2. The runtime, not the
SDK, resolves each task's `bindings`: `{"input":"value","task":"publish-note",
"output":"receipt"}`. The literal payload excludes bound fields. Route
identity remains the same; the host receives a resolved payload in a real
effect frame. A preflight plan's `deferred_tasks` marks templates, not effects.
Never send plan requests to application handlers directly. Run
`python3 sdk/python/test_dataflow.py` for the native boundary checks.
