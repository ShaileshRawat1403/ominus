# OMINUS Console · 0.16 alpha

The primary inspection workspace is now session-first, rather than a set
of independent review, audit and evidence HTML reports. Existing native
Blood runtime and optional legacy Studio workflow editor remain unchanged.
Console is a genuine interactive **read-only** application around the
existing runtime, not an agent/chat interface and not a browser-based
approval or effect host.

## Product design

- **Shell:** persistent session library, distinct review cases, global
  command palette (Ctrl/Command-K), actionable contextual inspector,
  consistent keyboard/focus behavior, light and dark palettes, responsive
  layout and reduced-motion support.
- **Activity:** concise observed outcomes, an exact checkpoint scrubber
  with event-colour signal points (not synthetic telemetry), chronological
  gateway trajectory, filters, actual event payload, operation history.
  Selecting an older checkpoint shows only events observed by that point.
  This is replay of retained observations, never re-execution.
- **Changes:** integrated Explain view at the selected checkpoint, logical
  native dependency layers, changed definitions, explicit prerequisites,
  file-by-file exact diffs and source-anchored findings. Standalone review
  cases show exact historical reviewed vs observed revision, never attach
  an unrelated approval to a session just because they share a filename.
- **Controls:** actual recorded gate decisions and owner approvals, or a
  historical review-control observation with its required checks and
  invalidated prior approval. No fake clickable Approve/Merge control.
- **Evidence:** consumer verification appears only at the exact accepted
  final checkpoint and exact session digest, with issuer, audience,
  fingerprint, operation, time and expiry. Offline receipt and observation
  export remain separate from granting authority.

The design uses an O− mark, restrained crimson, monochrome chrome, compact
typesetting, hierarchy, progressive disclosure and status colors only
for actual states. No animated fake agent status or decorative charts.

## Run the workspace

Owner selects explicit local sources. For a portable read-only preview:

```sh
python3 console/render.py --session /absolute/private/session-a \
  --session /absolute/private/session-b \
  --review /absolute/private/review.json /absolute/private/observation.json \
  --peer /absolute/private/consumer EXACT_ACCEPTED_NONCE \
  --out ominus-console.html
```

Every flag is optional except at least one session or review case and an
output file. See [Work Details](../workdetails/README.md),
[Review control](../review/README.md), and
[Portable evidence](../portable/README.md) to create those inputs.
Only verified native session projections are admitted; historical review
reports are digest checked against their historical observation, not
claimed freshly authenticated. Consumer approval evidence is joined from
the owner's actual consumer store only when the exact session digest,
checkpoint and typed operation binding match. A stale or unrelated
acceptance is refused instead of mislabeled.

For the owner-local browser app (refresh reads latest **retained** checkpoints):

```sh
python3 console/serve.py --session /absolute/private/session-a \
  --review /absolute/private/review.json /absolute/private/observation.json
```

Open the printed loopback URL. The server binds only 127.0.0.1 with a
random access token, fixed owner-configured source selection, exact Host
check, no-store responses, Content-Security-Policy with static script/style
hashes, and no browser write API or path selection. Keep the access URL
private. It is not a public multiuser/authenticated service; same-UID
local owner remains trusted. Click Refresh for a new projection of the
retained state. Nothing is automatically captured from unconfigured agents.
When including an accepted signature, refresh after the session changes
requires choosing a new matching acceptance or omitting it.

Static export is self-contained and uses no external network resources.
The browser may persist **only** the colour theme in localStorage;
sensitive evidence remains in the selected HTML and private owner
files. Do not publish private projections. Actual event payloads include
source and configured route evidence only on explicit inspection.
Icons are DOM-created SVG primitives; untrusted text is never interpreted
as HTML. Raw source is displayed through textContent, not execution.

## Real fixture and testing

```sh
python3 console/demo.py /tmp/new-console-fixture
CHROMIUM=/path/to/chrome python3 console/test_browser.py /tmp/new-console-fixture
CHROMIUM=/path/to/chrome python3 console/test_console.py
```

The fixture has two distinct actual local gateway sessions (12 events over
five checkpoints, and one event over two), a separate actual five-file
four-layer historical review whose owner approval was invalidated by a
new commit, one real source-anchored static observation and independent
signature acceptance. The private disposable directories and keys are
removed. No actual external coding agent was connected in this milestone,
and no real business data, private repository or external side effect is
used. It is not a production enforcement or full native desktop release.

Next: connect a real external agent through a narrow approved adapter,
capture only mediated activity, then add counterfactual policy replay
in the same Console. Retain separate native core and optional Studio
workflow editing until the corresponding setup controls can be integrated
without creating hidden new authority.
