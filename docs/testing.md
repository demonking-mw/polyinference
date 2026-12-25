# Checks and verification

Documentation (`docs/README.md`) · Setup (`setup.md`) · Developer guide (`dev-readme.md`)

From the checkout with the virtual environment activated:

```bash
python -m pip install -e '.[mcp,test]'
pytest -q
ruff check src tests
python -m pip wheel --no-deps --wheel-dir .polyinference/wheels .
```

The normal suite includes `tests/scheduler`. Use a disposable browser
profile and set `WORKSPACE_BROWSER_EXECUTABLE` to the local Chrome binary
for workspace browser coverage. Run `pytest -q tests/workspace_qualification_edges.py`
and `python tests/workspace_qualification_soak.py FRESH_DIRECTORY --readers 3`
separately for release and timed workload evidence. Compare direct mode by
setting `POLYINFERENCE_SCHEDULER=off` in an independent process with fresh
state for the matching probes. See `docs/modules/scheduler.md`.

`tests/test_builtin_web_search.py` exercises public search through the
process-bound SDK with a controlled MCP peer, including replay, schema
drift, result bounds and lost replies. The MCP CI job also runs Research
classification tests, a four-agent CLI test that gates three Simple lookups
until Research reports on another pool, and workspace HTTP regressions for public search,
repaired plans and unresolved discovery holds. Concurrent CLI and hosted
results are recorded in `docs/temporary/investigations/2026-11-19-agent-mcp-integration.md`.

The automated suite uses disposable Git repositories, real TCP/stdio fixtures
and adversarial execution schedules. It covers provider protocols, workspace
contracts, setup/branch handling, brokered tools, publication/replay, steering,
UI exports and cost accounting without requiring live provider credentials.

The model retry, native worker and fallback suites cover snapshot-only native
failures, clean scratch across turns, retention of uncertain workspace and
callback holds, and release replay after a journal fault.

Historical OS validation includes agent/UI/provider regressions, the four-worker
drain/replan scenario, restart recovery and a small Codex coding run on macOS.
Those results and platform limits are recorded in the
historical OS validation record (`design-docs/simplified-os/VALIDATION.md`). Later
Linux/WSL I/O, settings and source-handoff checks are recorded in the
I/O completion report (`development-docs/io-safety-verification-2026-10-20.md`),
with the ordering and limits of its full/focused runs. Neither record proves
physical local-serving performance. Earlier agent-only WSL evidence remains in
the agent validation record (`design-docs/implementation/VALIDATION.md`).

The four-repair record (`development-docs/four-repairs-implementation-2026-10-28.md`)
contains current framework checks and source limits; the 27 October record (`development-docs/reliability-implementation-2026-10-27.md`)
retains the earlier qualification evidence.
The historical 26 October integrated-tree audit (`docs/temporary/investigations/2026-10-26-branch-integration-audit.md#verification-record`)
recorded 585 passed, 5 baseline failures and 2 skips
across a full run plus focused reruns, not one all-green suite. The separate
local Strata test (`docs/temporary/investigations/2026-10-26-local-strata-live-test.md`) passed
25 project tests but failed browser/product verification. Neither fixture counts
nor historical live checks establish current end-to-end readiness.

[Cloud recovery regressions](../tests/test_cloud_recovery.py) exercise actual
controller dispatch to a fixture cloud worker, quota immunity, shared accounts/
deadlines, transitive pending-plan rewiring, finite attempts and hard blockers.
They establish policy behavior, not live model convergence or product acceptance.

The workspace integration cases in `tests/test_ui_workspace.py` exercise the
loopback server and OS journal with scripted inference. Use Chromium to check
the top selector, both model picker layouts, draft retention, and process
inspection at desktop and narrow widths. A fixture proves the UI flow and
binding path. Real endpoint behavior requires separate verification.

## Documentation checks

```bash
python scripts/project_docs.py --check
python scripts/settings_docs.py --check
python -m pytest tests/test_project_docs.py -q
ruff check scripts/project_docs.py tests/test_project_docs.py
```

Run `python scripts/project_docs.py` after editing the JSON tree, before `--check`.
Add meaningful behavioral regressions when changing runtime guarantees. Choose
focused checks for the affected layer and record limits; historical results do
not count as today's verification. Update related module, settings, design and
usage docs plus FIXES.md in the same task. See maintenance (`docs/maintenance.md`).

Use the [qualification harness](guides/qualification.md) for three fresh small
workflows plus a settled interruption/resume. Scripted fixture results and real
model/browser qualification must be reported separately, with source/profile pins.


- [Test suite](../tests/README.md)
