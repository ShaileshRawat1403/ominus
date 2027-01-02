# Project jobs — VM evidence (unreleased alpha)

Scope: one approved coding job, with one finish and one stop, rehearsed without
AI before a real agent is used. No AI agent ran for this evidence.

## Before the change (main 4624d7b, Blood 0.0.28, Clang 19.1.1, Python 3.13)

- `blood check` and build passed, 25/25 native tests.
- All 16 Python test files and the JavaScript SDK test that can run here passed.
- Not run: 11 browser tests (Playwright not installed).
- Failing on unmodified main: the two official MCP client tests. They read
  `isError`, and the MCP SDK installed here calls it `is_error`. They name SDK 1.29.0.

## After the change

- 29/29 native tests, four of them for the job verdict.
- 1,668 verdict cases agree with a separately written oracle in Python.
- 18/18 job tests over real Blood, MCP and host processes, on Python 3.13 and
  3.12: both runs, actions after a stop and after a finish, a false "done", path
  escapes with soft and hard links, a hanging test run, a slow one, forged test
  runs, a host crash during a write, a gateway killed during a test run, the
  action limit, an outside change, a changed policy, edited evidence and
  parallel calls.
- Six planted faults were each caught: writes allowed anywhere readable, a pass
  on other files than the current ones, no stop after the end, a pass with
  missing tests, hard links followed, credentials passed to the tests.
- Every earlier test that passed still passes. The same tests did not run.

## Rehearsal on three accounts

- Seventeen probes between the agent, O minus and the tests' account ended as
  denied or stopped, including the dummy file only O minus may read.
- Run A: finished at step 6, `cart.py` changed, 5 of 5 tests ran and passed.
- Run B: stopped at step 5 on the write to `pricing.py`, nothing changed, two
  later calls refused.
- Claude Code 2.1.358, signed out, offered exactly the four O minus tools. No
  model was called, so its behaviour once signed in is not tested.

The GitHub workflow itself has not run yet.
