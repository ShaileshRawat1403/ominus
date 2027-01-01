# Research and architecture decisions — OMINUS 0.1

Prior art: https://github.com/deepseek-ai/deepseek-harness/tree/c66d0951286d8351e85186dc50d660ae2703ba4c
Analysis tool: REA CLI 7.2.0. Direct source analysis of vendored Cordis and app-boot, plus manual source reading. Previous REA pass covered the web client and trajectory package. No target code was executed or copied into OMINUS.

## What to adopt, and what to change

| DeepSeek source surface reviewed | Takeaway | OMINUS decision |
| --- | --- | --- |
| vendor/cordis/src/registry.ts and fiber.ts | Dependency-driven plugin lifecycle, ownership, cleanup | Versioned service keys, deterministic composition, exact lifecycle settlement |
| vendor/cordis/src/context.ts, events.ts | Shared context and extensible events | Explicit typed bindings and an eventual typed event API; avoid giving every plugin ambient authority |
| packages/boot/app-boot/src/profile.ts, profile-compatibility.ts, compatibility-preflight.ts | Ordered deployment composition, boot-time validation | Literal overlays, monotonic grant ceiling, preflight before any host action |
| docs/architecture.md and docs/cordis-primer.md | Replaceable services, app-specific bundles, separation of durable/live events | Minimal base, optional adapters, runtime-owned authority rules |
| docs/subsystems/web-client.md, packages/client/ui-trajectory | UI assembled from features, execution projection separate from runtime | Workstation as optional separate graph/trace projection, never required for execution |

REA findings are conservative static candidates, not bugs or guarantees about behaviour. This pass found 9 relevant source files / 9 parsed / 0 parse failures / 13,156 AST nodes / 201 findings in Cordis and 53 relevant files / 51 parsed / 0 parse failures / 121,836 AST nodes / 1,447 findings in app-boot (two relevant non-JS files). Parent evidence identifiers and source digests in evidence/rea-summary.json; full semantic graphs not retained due cache access limits. Dynamic behaviour and unresolved relationships remain unknown.

## Next source studies
- [Pi](https://github.com/earendil-works/pi): package boundary and minimal SDK; avoid optional features in core.
- [DAX](https://github.com/ShaileshRawat1403/dax): operator governance, canonical execution records and evidence.
- [OpenCode](https://opencode.ai/docs/build/plugins): workable integration hooks and version compatibility.
- [OpenHands](https://github.com/OpenHands/docs/blob/main/sdk/arch/workspace.mdx): execution environment abstraction.
- [Temporal](https://docs.temporal.io/encyclopedia/event-history): durable history/replay and recovery. Do not claim exactly-once arbitrary effects.
- [FoundationDB](https://apple.github.io/foundationdb/testing.html): deterministic fault simulation and seeded schedule exploration.

These are design references, not dependencies. Any source reuse would need prior license review. The primary research hypothesis is that explicit compositional authority and lifecycle rules can be checked before running a profile while keeping it portable/lightweight, not that plugin frameworks or replay were invented here.
