# OMINUS Studio design direction

OMINUS is a local execution workspace, **not a chat app**. The Blood runtime
is usable with no UI; Studio is one optional client. A session starts from
a workflow or an application supplied operation, not a model prompt.

## Reference study

REA 7.2.0 analyzed the actual DeepSeek Harness source at pinned revision
`c66d0951286d8351e85186dc50d660ae2703ba4c`: session/layout/trajectory,
plugins, theme, keyboard, primitives, execution-host, tool-result and
input-trigger scopes. See the digest-backed evidence under `evidence/rea-*`.
For 0.8, the three focused reference scans parsed 59 JS/TS sources (48 tool
UI + 6 input trigger + 5 selected session-flow files), with 38,245 AST nodes
and 960 static observations, zero parse failures. Scopes can overlap earlier
scans. A separate REA pass analyzed Studio itself. These are static analyses,
not defect counts or runtime results. The official guide screenshots and
official design review cases were also visually inspected. No reference
source, asset or branding is incorporated; no DeepSeek runtime was executed.

Reference: [DeepSeek Harness source](https://github.com/deepseek-ai/deepseek-harness/tree/c66d0951286d8351e85186dc50d660ae2703ba4c)
and its `docs/web-styling.md`, `docs/ui-design-review-cases.md`.

## Borrow the useful behavior, not the product

| Reference behavior | OMINUS interpretation | Status |
|---|---|---|
| Main session, optional trajectory | Structured run setup and outcome first; graph and journal on a second tab | Implemented |
| Stable detail selection and disclosure | Resolved receipt link navigates to actual source event; reveal exact payload on request | Implemented |
| Controlled keyboard tabs and command palette | Accessible keyboard navigation, optional resizable inspection | Implemented |
| Mode selector and contextual command surface | Safe execution profile controls and typed inputs, no prompt/model requirement | Partially implemented; direct profile selection and input forms only |
| Composable workspace/sidebar | Persistent workflows and actual executions; group by project/workspace next | Workflows and runs implemented; multiple workspace groups pending |
| Plugin/settings separation | Explicit owner-controlled host registration separate from data-only workflow; unify profile/contract/extension settings UI | Host model implemented; consolidated settings UI shipped in 0.9 |
| Shared primitive/theme ownership | Red-black-white semantic colors; consistent reusable button/field/tab primitives; consolidate legacy CSS overrides | Partial; technical debt remains |
| Activity status / temporal navigation | Track definitive journal state; later add fast jump-to-event rail, replay comparison | Status/trajectory shipped; rail pending |

## Visual rules

- One primary task at a time. An editor is not an outcome page. Default to a
  generous reading column; reserve graphs and dense inspection for intentional
  switches. No fake chat bubbles, metric tiles, model branding, or decorative
  motion.
- State has meaning: red is an accent/uncertainty or required action; green
  marks settled effects; gray marks unissued operations. Never imply a host
  succeeded merely because it was scheduled.
- Reuse semantic colors and control geometry. Treat typography, line-height,
  baseline alignment and input focus as a single system. Do not solve fit by
  shrinking important content.
- Keep local controls grouped; preserve primary actions and focus on narrower
  layouts. Reduced-motion mode suppresses state transitions. Use explicit
  source-detail links rather than hover-only controls.
- Settings should be an app-level environment for providers, profiles,
  contracts and optional extension capability; core operation views should
  not require users to understand the full configuration engine.

## Review gate for each next feature

Inspect the complete rendered session, not just an isolated card. Test
empty, normal, pending, recovery and final states; desktop and narrow phone;
light/dark themes; keyboard, focus, touch and reduced motion. Verify every
decision-bearing value against the runtime/event source. Use REA for source
ownership, control flows and implementation regressions; use actual browser
recordings or screenshots for visual/interaction evidence. Explicitly state
any untested platforms/states. Ship a real feature rather than static mockups.


## Studio 0.9: settings as a coherent workspace

The 0.9 iteration is an interface release, not a new runtime capability.
REA 7.2.0 parsed 62 DeepSeek settings JS/TS files (49,592 AST nodes,
956 static observations, zero parse failures) at the existing pinned revision,
across general, model/provider, and shell settings. See
`evidence/rea-09/summary.json`. SettingsRoot, GeneralGroup, ProviderEditor,
EditorFooter, and FoldSection informed category navigation, grouped control
roles, explicit save boundaries and progressive disclosure. The shell is
original OMINUS design; no DeepSeek source or assets were copied.

Actual improvements:
- One settings entrance, searchable via command palette and Ctrl+,; a
  responsive settings rail owns general, profiles, extensions, hosts and
  contracts. The execution workspace no longer shows all configuration
  categories as primary navigation.
- Dark, light, and system theme selection with keyboard radio interaction,
  local persistence and independent reduced-motion preference. Runtime
  details read the actual binary size and stored declarations.
- Inline profile composition, explicit add/remove effect grant chips,
  validated native save, on-demand component inspector. A changed draft
  retains its unsaved-warning behavior. No imported or edited declaration
  can install an application host.
- Compare native contract compatibility before revealing advanced JSON
  editors. Fault-injection modes are folded behind a testing disclosure;
  every reopen defaults to ordinary execution.
- Whole-layout visual checks on actual desktop dark/light and a 390px mobile
  viewport. No fake data or screenshots of a design mock. Settings/browser
  tests cover persisted preferences, keyboard interaction, native profile and
  contract operations, and launch reset. Native macOS/iPad/Android not tested.

Remaining opportunities: workspace categories for multiple saved projects,
a clearer discoverable extension/host relationship inventory, a more
structured multi-method contract browser, persistent per-session filters and
richer trajectory controls. Keep those secondary to the main task flow.
