# Console 0.16 — integrated product workspace (Linux VM)

## Design decisions

The prior split between offline review, Work Details, governance Control
and portable evidence made the interface feel like a collection of
inspection reports. Console takes the user through one session-first
workspace, with nested activity/operations/changes/controls/evidence views.
Existing DeepSeek source-level research on workspace/session navigation,
trajectory as an event projection and contextual panels informed this
structure; no DeepSeek branding or code was copied. The O− identity uses
restrained red, dark monochrome chrome and a light workspace option.
The signal strip depicts only actual event types as compact status marks;
the scrubber changes the observed event prefix and Git checkpoint, not
external state. The contextual inspector exposes source evidence in place.
The command palette navigates to exact recorded sessions, events and paths.

## Acceptance

- **4/4** Console integration tests: exact source scope/duplicate rejection,
  independently recorded consumer acceptance exact join (unrelated
  session refused), historical review/observation mismatch refusal,
  owner-local loopback server rejecting missing access, bad Host, POST.
  Actual browser loaded the CSP-protected server; a real new gateway event
  and checkpoint were captured by the owner and appeared after Refresh.
- **Real fixture**: two actual local gateway sessions, one 12-event,
  five-checkpoint session and one one-event, two-checkpoint session.
  Separate five-file, four-layer actual Git review and native approval
  invalidation on subsequent revision; one exact source finding.
  A separate consumer accepted a signed observation for the first session.
  No unrelated review is claimed as a session decision.
- **Browser (Chrome for Testing 159)**: checkpoint filtering and arrows,
  visible exact effect event and raw native receipt, operation history,
  separate session selection, integrated Explain reading order, exact
  finding-to-hunk highlight, historical stale approval decision, exact
  receipt exports, cross-session keyboard file search, persisted dark/light
  selection and 390px navigation/inspector. Reduced-motion screenshot mode.
- **REA 7.2.0**: exact current `console/static/app.js` parsed, one file,
  9150 visited AST nodes, zero parse failures, two static observations
  (theme localStorage get/set). Structure-only, no module dependencies.
  SHA-256 `b6de60d0c2cddf1124a40536b678af95c49e53b8492f761c8c23f4f6d533c72d`.
  This is not runtime or security proof.
- Regression: existing Work Details 9/9, portable evidence 9/9 and
  review control 10/10. Native core and Rust broker unchanged.

## Boundary and remaining work

The owner explicitly selects session stores and historical review evidence.
Native replay, existing digest checks and exact accepted-consumer join
are performed by the existing trusted code; the Console is not a new
runtime or authority. It renders actual local data, not a mockup. It is
read-only, with an optional loopback access-token server and no arbitrary
file selection or browser write route. Browser storage contains theme
preference only. Full private source and effect evidence can appear in the
selected report; keep private reports private. No real external coding
agent, production key custody, general sandbox or native desktop
packaging is proved here. The legacy workflow editor is not merged into
the Console; the unified scope in this milestone is inspection, reviews,
recorded control and evidence. Actual non-mock cross-product integration
and counterfactual policy replay remain next steps.
