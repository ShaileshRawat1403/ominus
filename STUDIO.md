# OMINUS Studio 0.9

Studio replaces the initial three-page developer demonstration as the primary
optional application. The native Blood core now implements typed dataflow;
the standalone CLI and SDK remain independent of Studio.

## Launch
```sh
python3 studio/server.py
# Open http://127.0.0.1:8791
```
For a private isolated workspace: `--data /your/private/local/directory`.
Default state lives in `~/.ominus/studio`. This is a local, single-user app;
not a hosted service or multiuser production application.

### What's new in 0.9

The unified **Settings** workspace (Ctrl+, or command palette) gathers
appearance, profiles, extension declarations, application host health and
method compatibility. Appearance has actual dark, light and system modes,
with an independent reduced-motion choice stored only in the browser.
Profile composition now edits in the main settings panel, including explicit
add/remove grants; native validation governs save. The inspector shows
specific declarations only on request. Contract compatibility leads with
the real native result; raw JSON editing is behind disclosure. Normal
execution is the default each time the launch dialog opens, while
failure-injection modes are explicit advanced test options. The native
0.8 engine and authority model remain unchanged. See [DESIGN.md](DESIGN.md)
and `evidence/rea-09/summary.json` for the REA-led design rationale.

### What's new in 0.8

- Session-first default layout: structured literal inputs and a concise list of planned applications; completed runs show actual outcomes. Trajectory is an explicit second tab; technical inspector remains closed until requested. No chat or model dependency. See [the design direction](DESIGN.md).

- **Verified receipt chain**: import a v2 example, select a linked operation,
  and choose an upstream receipt rather than typing/copying it. Blood resolves
  the exact typed value only after definitive settlement and persists the
  resolved payload before dispatch. The graph distinguishes data links from
  ordering-only edges. Complex imported field links remain read-only in the
  editor; edit the pack to change them.
- The journal inspector prioritizes resolved input, source event navigation,
  and exact dispatch payload via disclosure; raw technical identity is still
  available. Data is read directly from the native journal, not inferred from
  a timer or mock response.
- Actual mixed-host browser test interrupts the independent notebook adapter
  after commit, before acknowledgement, confirms no SQLite write, recovers
  from the original pinned host, and checks the exact notebook receipt stored
  in SQLite and the SQLite receipt written back into a second notebook record.
- REA 7.2.0 examined the pinned DeepSeek Harness tool UI scope: 48 parsed
  JS/TS sources, 31,925 AST nodes, 767 static observations, zero parse failures.
  Additional input-trigger and selected session-flow scopes parsed 11 more
  files; REA also scanned Studio itself.
  Source review of ToolCallTree, its row model and GenericToolCard informed
  progressive disclosure, stable identities and result-derived navigation.
  Also reviewed the pinned repository's official app-guide and design-review
  screenshots: the reference prioritizes a calm primary session and puts
  trajectory/configuration behind explicit navigation, unlike Studio's current
  dense workflow editor. This milestone improves provenance but does not
  claim DeepSeek-level app UX or a full DeepSeek runtime test.

### What's new in 0.7

- Native operations now bind to independently configured application adapters.
  A workflow's **Host bindings** tab reports native identities and an actual
  host health probe. A new **Application hosts** catalog exposes the exact
  registered method identities and availability.
- The optional two-application launcher, `python3 studio/launch_example.py`,
  demonstrates a real artifact notebook adapter plus the existing SQLite
  receipt store. Each external adapter invocation uses a fixed owner-configured
  argv and bounded local stdio; no workflow can register a command. Native
  journals still control uncertainty, reconciliation and resumption. See the
  [host bridge guide](sdk/host_bridge/README.md).
- Workbench refinement: keyboard-accessible segmented tabs with animated
  indicator, adaptive navigation, persisted keyboard/pointer pane widths,
  calmer layered surfaces and consistent focus/state tokens. Actual host
  availability is shown rather than fabricated session status.

#### Targeted REA design study

A second REA 7.2.0 source-analysis pass at the same pinned DeepSeek Harness
revision examined 47 additional JS/TS files, 40,296 AST nodes, 863 static
findings and zero parse failures. The seven scopes were theme, settings
shell, keyboard shortcuts, slots, session status, selected UI primitives,
and the experimental execution-host interface. See
`evidence/rea-07/summary.json` for digest-backed results. Static findings are
not behaviour tests or bug counts. Manual source review of the theme tokens,
SegmentedTabs, connection UI and ExecHostRow informed separate navigation
and contextual state, visible keyboard selection, reversible pane widths,
restraint in motion, health feedback and exact host identity. This is an
independent design in OMINUS's own colors, not copied DeepSeek branding,
source or assets.

### What's new in 0.6

- Interactive dependency map: select an operation, edit dependency checkboxes,
  zoom/scroll the graph, inspect native tickets. The map is a presentation of
  declared edges; the Blood runtime still determines order, rejects invalid
  graphs, and executes **serially**, even when declarations branch.
- Run graphs project real intent, settlement, and reconciliation events, not
  simulated execution. Unissued operations have no ticket in the historical map.
- Each new run retains exact launch input and a recorded SHA-256 digest;
  compare the captured configuration to the current draft/profile/catalog.
  Older 0.5 runs can be opened but lack a launch-time digest for comparison.
  Local SHA-256 mismatch is detected, not authenticated against a malicious
  party with write access to both metadata and snapshot.
- Fork a historical snapshot into an independent workflow **and profile**,
  without replaying any effect, copying a journal, or modifying the original.
  Export the digest, exact source JSON, report and actual journal for inspection.
- Export portable JSON workflow packs and import them as separate declarations;
  both the native composition and native work planner must accept an import.
  Pack import has no effect execution, host installation, or journal authority.
  The Python and JavaScript SDKs convert the identical pack to native workflow
  input using a host-provided run ID; app developers still bind their own
  explicitly registered handlers. See [SDK guide](sdk/README.md).

The underlying runtime and proof remained unchanged from 0.4 for the 0.6/0.7 releases.

### Actual workflows
- Persistent workflow and profile names, operation definitions, and history;
  draft editing with an explicit save and native plan validation.
- No-code typed single-field input editor, service/effect/verb configuration,
  dependencies, add/remove operations, and actual native execution order.
- Saved profile and declaration editor, native composition diagnostics,
  catalog search and inspection. These are declarations, not an extension
  marketplace or arbitrary executable plugin installer.
- Native journal timeline, filtered event inspector, raw record, real
  SQLite lost-acknowledgement/invalid-output fault modes and receipt recovery.
  Background launch displays actual native journal progress via polling; the
  native journal remains the authority. Restart retains unresolved intent.
- Command palette, keyboard navigation, local light/dark theme, responsive
  navigation drawer and collapsible inspector.
- Contract-edit/compare uses the same native compatibility checker.

Studio directly executes only explicitly registered host methods: the built-in receipt store plus owner-configured local application adapters. Unregistered or unavailable methods block launch even when the native plan passes. The SDK remains available for embedding without Studio. There is intentionally no AI chat,
fabricated agent session, cloud requirement or untrusted shell execution.
The right panel shows real operation/record data rather than example metrics.

## REA study and design decisions

DeepSeek reference: pinned commit
[c66d0951286d8351e85186dc50d660ae2703ba4c](https://github.com/deepseek-ai/deepseek-harness/tree/c66d0951286d8351e85186dc50d660ae2703ba4c).
REA 7.2.0 focused static analysis:

| Surface | Parsed TS/JS | Parse failures | AST nodes | Findings |
| --- | ---: | ---: | ---: | ---: |
| ui-layout | 8 | 0 | 5,412 | 135 |
| ui-sidebar | 8 | 0 | 6,014 | 163 |
| ui-plugin-manager | 27 | 0 | 52,888 | 697 |
| ui-session-panel | 18 | 0 | 19,201 | 361 |
| ui-workspace | 27 | 0 | 41,427 | 685 |
| Total | 88 | 0 | 124,942 | 2,041 |

Reference findings are static candidates, not bug counts or behavioural
proof; no target source was executed. Sanitized digest-backed REA summary in
`evidence/rea-ui/summary.json`. No DeepSeek assets or source are copied.
Manual source review (AppFrame, SidebarRoot, WorkspaceBrowser, MyPluginsWorkspace,
PluginDetailShell, SessionPanel and web-client architecture docs) informs the
interaction choices below:

- Persistent navigational spine with workspace objects and historical runs,
  instead of one page for each demo.
- Main workspace and independent contextual inspector, not repeated oversized
  dashboard cards.
- Configuration and execution are distinct; persisted records and transient
  control state are projected separately.
- A catalog of extensions with details and explicit edits rather than
  decorative status cards.
- Command search, responsive side drawer, keyboard-accessible dialogs and
  restrained state transitions rather than ornamental animation.

## Validation

```sh
python3 studio/test_restart.py
# With Studio running at 8791, a fresh private workspace and installed Playwright:
CHROMIUM=/path/to/chromium python3 studio/test_studio.py
# Restart Studio with another fresh --data directory before running this suite.
CHROMIUM=/path/to/chromium python3 studio/test_maps.py
# This starts its own isolated Studio and trusted adapter processes:
CHROMIUM=/path/to/chromium python3 studio/test_hosts.py
python3 sdk/host_bridge/test_protocol.py
```
Browser tests exercise typed edit/save, native execution order, actual launch,
fault injection, explicit recovery, new workflows, history after refresh,
profile and declaration editing, contract comparison, command palette,
light/mobile layout. Separate process restart test confirms unresolved effect
recovery from persisted journal and database without repeating writes, snapshot
profile divergence and historical fork, and digest mismatch refusal. The 0.6
browser test builds a real four-operation branch/join, introduces and removes
a cycle, retrieves and recovers a lost acknowledgement, changes the source
workflow after the run, checks the historical exported digest, forks the
snapshot, exports a portable pack, verifies the same native plan through two SDKs,
then imports a fresh independent workflow and refuses an invalid composition.
Host,
origin, token and path restrictions tested. The 0.7 host browser test exercises actual mixed-host execution, host identity/availability refusal, adapter failure after durable commit, explicit read-only receipt verification, and no duplicate effects. The Studio currently polls the
native journal, not a full streaming subscription API; no claim of parity
with DeepSeek's complete app or a production plugin installer.

The prior workbench remains available for forensic tests. The new workspace
is a real initial operator interface, not an end-state design.
