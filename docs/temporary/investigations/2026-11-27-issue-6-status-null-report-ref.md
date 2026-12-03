# Issue #6 investigation — status with an unpublished task report

- Date: 2026-11-27 (America/New_York)
- Source: `fix/status-null-report-ref` at `66a9bd33b5c5fdfaa131ca506aa8028ab914b162`
- Status: investigation complete. No production code or existing test changed.
- AI disclosure: OpenAI Codex assisted with source and history analysis, wrote
  and ran the temporary tests, and drafted this report for human review.
- Public report: [GitHub Issue #6](https://github.com/demonking-mw/polyinference/issues/6).

## A. Environment

The starting status was:

```text
## fix/status-null-report-ref
?? tests/test_report_ref_status.py
```

Local `main` and the locally retained `origin/main` both pointed to the tested
commit. WSL kernel `6.18.58.1-microsoft-standard-WSL2`,
`.venv-linux/bin/python` reported Python 3.14.4, and
`.venv-linux/bin/python -m pytest --version` reported pytest 9.1.1.
SQLite reported 3.46.1. No dependencies were installed or upgraded.
The test commands used a temporary empty home and a minimal environment because
the CLI can discover a saved credential file at startup. No credential file was
opened. The main checkout's state directories were outside the test inputs.

## B. Root cause and current behavior

Issue #6 describes a run launched from the UI on the bundled fixture. It paused
at the first model step with `task/project_setup.report_ref` set to JSON null.
The saved task was valid. `agent/setup.py` creates `task/project_setup` through
`agent/tasks.py::make_task`, which explicitly writes `report_ref=None` in both
the task ledger and its typed `TaskAttempt`. The pre-fix CLI indexed the field
and tried to concatenate a Python `None` to `"resolution/"`. Python raised
`TypeError` before calling the record store or printing JSON. An omitted key
would have raised `KeyError` at the same indexing operation, by inspection.

`Records.get` returns `(revision, decoded_body)` for a present key and `None`
for an absent key. `Records.scan("task/")` returns key, revision and decoded
body for each task in key order. `Records.put_once` persists arbitrary JSON
bodies through the generic atomic publication API. It applies no task schema.
The CLI projects the task ledger dictionaries directly, keeping each body in
the output and adding `resolved`. It does not load a `TaskAttempt` or fetch the
report body. It reads the current `resolution/<report_ref>` pointer whose body
contains `action`, `query` and `resolution_ref` in production. The pointer
references a typed `ReviewResolution` event.

Current `src/polyinference/cli.py:427–436`:

```python
{
    **body,
    "resolved": bool(
        body.get("report_ref")
        and records.get("resolution/" + body["report_ref"])
        and records.get("resolution/" + body["report_ref"])[1]["action"]
        in {"keep", "revert"}
    ),
}
```

Python short-circuits at a falsey reference, so both resolution reads are
skipped. When the reference is present and the pointer is absent, the second
operand is falsey. For a present pointer, `keep` and `revert` are final
dispositions for this projection. `retry` and `defer` are valid actions and
leave the report eligible for review. `resolved: true` alone says nothing about
final run acceptance. An inspection can exit 0 while the saved run is paused.

## C. Git history and the reporting timeline

Exact change to the status predicate in `0f73c5cc`, excluding adjacent changes
to unrelated subcommands and other fields:

```diff
-                                records.get("resolution/" + body["report_ref"])
+                                body.get("report_ref")
+                                and records.get("resolution/" + body["report_ref"])
                                 and records.get("resolution/" + body["report_ref"])[1]["action"]
                                 in {"keep", "revert"}
```

| Evidence | Finding |
| --- | --- |
| `5631c5103835654cbef8f7ef5c055b40d12ffb57` | Parent of both guard commits and first parent of the later merge. Its `cli.py:176` is the unguarded line in the issue. |
| `0f73c5ccd7512b94d99504cbb4ab0a8e8ac15154` | Billy Xu authored and committed “Implement simple OS kernel and drain-before-review failure handling” on `2026-10-17T19:22:13-04:00`. Current blame credits this commit for the guard. |
| `2b23a33614b8a72564297651bdcd75e15b50ab49` | A separate commit, “fix: preserve verified first-launch runtime corrections,” with author and committer timestamps `2026-10-24T21:45:03-04:00`. It made the same predicate change from the same parent and added the focused CLI regression. Both guard commits are reachable from `f044e22`. |
| October 28 | GitHub lists Issue #6 as opened on October 28. FIX-0157 also records an October 28 branch audit where `codex/simple-os-v1` was 28 commits ahead of `main`. |
| October 30 local reflog | `main@{2026-10-30T21:58:46-04:00}` records a clone from GitHub with `main` at `5631c51`. That revision lacks both guard commits. |
| `f044e228ebe238c5b024f94ef55d93c9f696b332` | First commit on retained `main` first-parent history containing the guard. The GitHub merge of [PR #13](https://github.com/demonking-mw/polyinference/pull/13) has author and committer timestamps `2026-11-05T17:18:58-05:00` and parents `5631c51` and `eb7cc0d`. The archived merge CLI passed the null case. The public PR page could not be fetched during this investigation. |
| `a7cda90` | The November 6 PR #16 merge added missing-database coverage. Its second parent, `59c0ff8`, branched from `5631c51`. This is a separate fix for an absent `records.sqlite`. |

The strongest explanation is that the reporter used the then-current `main`
or an installation backed by that snapshot. The branch containing the guard
was merged after the report, and the reproduced traceback matches the October
30 clone exactly. An older install or another unmerged branch with the same
CLI line is also plausible. The issue supplies no checkout hash, package
version, install provenance or original database, so the source actually used
by the reporter remains unknown. Git commit metadata gives recorded timestamps
and ancestry. The local reflog and FIX-0157 give independent checkout evidence,
while the exact time the remote ref became visible was not measured.

Relevant history commands:

```bash
git show -s --format=fuller 0f73c5cc
git show 0f73c5cc -- src/polyinference/cli.py
git blame -L 430,433 -- src/polyinference/cli.py
git log --all --format='%h %P %aI %cI %s' -S 'body.get("report_ref")' -- src/polyinference/cli.py
git show 2b23a33 -- src/polyinference/cli.py tests/test_cli.py
git show 5631c51:src/polyinference/cli.py | nl -ba
git log --first-parent --format='%h %P %aI %cI %s' main -12
git log --first-parent --ancestry-path --reverse --format='%h %aI %cI %s' 0f73c5cc..main
git merge-base --is-ancestor 2b23a33 f044e22
git reflog show --date=iso-strict main
```

## D. Test evidence

### Current checkout matrix

Each row below was executed in a fresh SQLite database with its own CLI
subprocess. Each successful subprocess returned exit 0, stderr was empty,
stdout parsed as JSON, and every expected task and its original fields were
present. The matrix used minimal ledger and report bodies through `Records`.
The validity column classifies the represented state.

| Case | Application state | Expected `resolved` | Actual `resolved` |
| --- | --- | --- | --- |
| Null reference, pending | Valid before execution | false | false |
| Null reference, in progress | Valid before publication | false | false |
| Null reference, interrupted | Valid when stopped before publication | false | false |
| Null reference, cancelled | Valid when cancelled before publication | false | false |
| Missing reference field | Defensive. Normal ledger construction writes the field. | false | false |
| Empty string reference | Defensive. The typed report identifier has minimum length 1. | false | false |
| Published report with no resolution | Valid before review | false | false |
| Published report with `keep` | Valid final review disposition | true | true |
| Published report with `revert` | Valid final review disposition | true | true |
| Published report with `retry` | Valid nonfinal review disposition | false | false |
| Published report with `defer` | Valid nonfinal review disposition | false | false |
| All 11 cases in one database | Mixed test fixture | 2 true, 9 false | 2 true, 9 false |
| Empty reference with a bare `resolution/` key containing `keep` | Deliberately malformed sentinel | false | false |

The missing field stayed omitted in JSON, the empty value stayed `""`, and a
null value stayed `null`. The sentinel verifies that a bare key cannot make an
empty reference appear resolved. `TaskAttempt.report_ref` is explicitly
nullable and required in the typed record. A completed attempt with a null
reference violates its validator and was excluded from the valid-state matrix.
The null case was expanded across all four remaining execution states. The four
review actions come from both `domain.Disposition` and `contracts.ReviewResolution`.
The separate `retry/defer/stop` vocabulary for interrupted-task decisions is
outside this resolution pointer schema.

### Historical CLI comparison

The harness seeded equivalent interrupted/null rows and ran unmodified source
extracted with `git archive`. The import path was set via `PYTHONPATH` to each
archive. Source imports were checked explicitly before running the cases.
Both revisions used the existing current virtual environment, so this compares
historical source under one controlled Python/dependency installation.

| Revision | CLI exit | Stdout | Stderr |
| --- | --- | --- | --- |
| `5631c51`, pre-merge | 1 | Empty | Traceback in archived `cli.py:176` and the reported `TypeError` |
| `f044e22`, merge | 0 | Valid JSON with the interrupted task, null reference and `resolved: false` | Empty |
| `66a9bd3`, current | 0 | Valid JSON with the same task projection | Empty |

### Focused pytest runs

The first run exercised the tracked null-report regression and all three tracked
database-path tests. Pytest exited 0 and printed:

```text
....                                                                     [100%]
=============================== warnings summary ===============================
.venv-linux/lib/python3.14/site-packages/langsmith/_internal/_beta_decorator.py:92: 13 warnings
  /home/fengxu2026/projects/polyinference/.venv-linux/lib/python3.14/site-packages/langsmith/_internal/_beta_decorator.py:92: DeprecationWarning: 'asyncio.iscoroutinefunction' is deprecated and slated for removal in Python 3.16; use inspect.iscoroutinefunction() instead
    if asyncio.iscoroutinefunction(func):

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
4 passed, 13 warnings in 8.08s
```

The additional fixture run exited 0 with `15 passed in 30.02s`. That count
includes the two historical assertions, one of which intentionally verifies a
CLI failure. Each CLI invocation, source directory, exit code and stream was
recorded in `/tmp/polyinference-issue6.ObTOdb/matrix.log`.

### UI-related evidence

An HTTP launch test used the real loopback backend, `TestUI`, the kernel and
coding controller, and model clients replaced by local fixture objects. It
used a disposable local clone to avoid creating a new commit or switching
branches. The plain sandbox blocked loopback socket creation. After escalation,
the POST returned HTTP 202 and the run GET returned HTTP 200. An early harness
version incorrectly expected HTTP 201. After correcting that expectation,
the injected model error initially stopped a repository-policy query, before
the app run existed. Supplying an explicit current-branch policy bypassed
that query. The clone then failed workspace input validation because it
contains tracked paths with `:Zone.Identifier`. That launch had zero model
calls, UI state `failed`, and no `app/run` or `task/project_setup` record.
The HTTP launch check did not reproduce the reported first-task pause.
The built-in greeting fixture was not launched because creating it on a fresh
root initializes and commits a Git repository.

The separate saved-state test supplied a minimal `task/project_setup` record to
`TestUI(state=...)` and called its actual view method. It observed UI state
`paused` and then invoked the CLI on the same SQLite directory. The CLI exited
0 with empty stderr and included the interrupted setup task with a null
`report_ref` and `resolved: false`. The final test exited 0 with
`1 passed, 13 warnings in 4.24s`. An earlier saved-state fixture omitted
assignment metadata needed by the UI. That harness error was corrected by
including the setup category and specialist role.

### Reproduction commands

Run from the checkout root. The snippets use the same interpreter and isolate
the environment in the same way as the executed commands. Save the scripts
from the appendix as named files in `$work`. The historical extracts require
the existing local Git objects. The diagnostic HTTP launch requires loopback
socket access. It used no external model calls.

```bash
git status --short --branch --untracked-files=all
git rev-parse HEAD
.venv-linux/bin/python --version
.venv-linux/bin/python -m pytest --version

work=$(mktemp -d /tmp/polyinference-issue6.XXXXXX)
mkdir "$work"/{home,5631c51,f044e22}
git archive 5631c51 src | tar -x -C "$work/5631c51"
git archive f044e22 src | tar -x -C "$work/f044e22"

offline() {
    env -i PATH="$PWD/.venv-linux/bin:/usr/bin:/bin" HOME="$work/home" \
        PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
        PYTHONPATH="$PWD/src" "$@"
}

offline .venv-linux/bin/python -m pytest -p no:cacheprovider -p pytest_asyncio.plugin \
    --basetemp="$work/tracked" -q \
    tests/test_cli.py::test_status_handles_tasks_without_published_reports tests/test_cli_status.py
offline .venv-linux/bin/python -m pytest -p no:cacheprovider \
    --basetemp="$work/matrix" -q -s "$work/test_issue6_matrix.py" > "$work/matrix.log" 2>&1
offline .venv-linux/bin/polyinference status "$work/matrix/test_individual_null_interrupt0"
offline .venv-linux/bin/python -m pytest -p no:cacheprovider \
    --basetemp="$work/ui-saved-final" -q -s "$work/test_issue6_ui_saved.py"
offline git clone --quiet --local --no-hardlinks --single-branch --no-tags -- "$PWD" "$work/ui-source"
offline .venv-linux/bin/python -m pytest -p no:cacheprovider \
    --basetemp="$work/ui-final" -q -s "$work/test_issue6_ui.py"
```

## E. Coverage analysis

- Tracked `tests/test_cli.py::test_status_handles_tasks_without_published_reports`
  exercises a mixed paused database with pending and interrupted null references
  and one kept task. It invokes `main()`, decodes stdout and asserts the
  execution-to-resolution map. It does not run a subprocess, check stderr,
  or distinguish the complete preserved task bodies. It landed on the
  reliability branch in `2b23a33`.
- The three tracked `tests/test_cli_status.py` tests cover exit 2 and no database
  creation for missing paths, plus exit 0 and JSON for an existing empty
  database. They do not seed task rows.
- The temporary checks add individual and mixed coverage for all four supported
  actions, a report awaiting review, four null execution states, omitted/empty
  values, and a sentinel. They verify subprocess exits and both output streams.
  The UI saved-state check verifies shared persisted state across two entry
  points. The tracked UI resume fixture exercises a later worker reconciliation
  failure and a separately seeded controller pause. It does not directly
  assert the Issue #6 CLI result on a database produced by the first setup
  model step.
- Future checks could keep the tracked mixed regression and add a small
  parameterized case for no review yet, `revert`, `retry` and `defer`.
  A UI-launch-to-status fixture could exercise the first setup model failure
  with a committed source fixture and scripted inference if the launch
  workflow needs independent protection.
- The guard handles falsey references. The CLI still assumes a valid type for a
  truthy reference and a valid `action` in a present resolution body. Malformed
  truthy reference types, damaged resolution bodies, concurrent writers and
  historical environments were outside this test matrix.

## F. Conclusion

The exact failure is reproducible on `5631c51`. The same valid runtime state
succeeds on the first guarded mainline merge and the current checkout.
This evidence supports closing Issue #6 as already fixed by the code that
entered `main` in PR #13. The primary regression is already tracked. Expanding
coverage of the other valid review actions would protect additional behavior
and need not block closure. The exact reporter installation and original
first-model-step trigger remain unverified. No real provider, original database
or browser was used. The full suite was not rerun. The supplied `3 failed,
836 passed, 2 skipped` result is a prior baseline.

## G. Workspace and artifacts

No production file, existing test, Git branch or staged content was changed.
The pre-existing untracked `tests/test_report_ref_status.py` is a shell here-doc
despite its suffix. It was inspected and preserved, and was left outside
pytest collection. Its SHA-256 was
`45535e2c79be2d008cb5cfa7bd46d1a16df2951e2153708080d78010b51586f3`.

All scratch files are under `/tmp/polyinference-issue6.ObTOdb/`:

- `test_issue6_matrix.py`, `test_issue6_ui_saved.py` and `test_issue6_ui.py`.
- `matrix.log`, `console.stdout`, `console.stderr`,
  `ui.log`, `ui-http-expectation.log`, `ui-startup-policy.log`,
  `ui-loopback.log`, `ui-saved-incomplete-fixture.log` and `ui-saved.log`.
- `docs-check-excludes`, the one-path exclusion used during documentation verification.
- `home/`, the historical source extracts `5631c51/` and `f044e22/`,
  the disposable `ui-source/` clone, and SQLite/pytest working directories
  `tracked/`, `matrix/`, `ui-run/`, `ui-loopback/`, `ui-final/`, `ui-saved/`
  and `ui-saved-final/`. Pytest also creates `*-current` symlinks inside its
  base directories.

Project memory was refreshed from `docs/project-memory.md` at the verified
revision and retained in this session only. The project-local `.agents` and
`.codex` locations are read-only and no writable project memory service was
available. Reload the checklist next session.

### Documentation and final status

The CLI module and usage guides now describe the existing projection. The new
note is indexed in the investigation hub and file tree. The graph already
places its path in the records and research group. Its search guide gained an
example and the main reading map kept the same routes. Setup, UI, agent, SDK,
storage, design, settings and active task guidance needed no edit because the
interfaces, runtime behavior, configuration and queue were unchanged.

Both unfiltered `scripts/project_docs.py` invocations (generation and
`--check`) exited 1 because the pre-existing untracked shell snippet has
no documentation owner. Rerunning with a process-local Git exclusion for
that exact path preserved the file and returned exit 0 for both commands.
The output reported 413 files, 209 notes, 208 tree links and README
reachability verified. `scripts/obsidian_graph.py --check` exited 0 with
209 notes and 10 groups. `git diff --check` exited 0. These checks establish
the maintained docs' structure, generated file map and graph configuration.

```text
## fix/status-null-report-ref
 M development-docs/FIXES.md
 M docs/file-tree.html
 M docs/file-tree.json
 M docs/guides/cli.md
 M docs/modules/cli.md
 M docs/obsidian-graph.md
 M docs/temporary/investigations/README.md
?? docs/temporary/investigations/2026-11-27-issue-6-status-null-report-ref.md
?? tests/test_report_ref_status.py
```

## Appendix 1. CLI output

The installed entry point exited 0 with zero bytes in stderr. Its stdout was:

```json
{
  "run": {
    "status": "paused"
  },
  "processes": [],
  "reservations": [],
  "owners": [],
  "provisional": null,
  "reviewed": null,
  "repository_setup": null,
  "repository_summary": null,
  "tasks": [
    {
      "execution": "interrupted",
      "fixture_id": "null-interrupted",
      "report_ref": null,
      "resolved": false
    }
  ],
  "uncertain_operations": []
}
```

Archived pre-merge CLI stderr. Its stdout was empty and it exited 1.

```text
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/tmp/polyinference-issue6.ObTOdb/5631c51/src/polyinference/cli.py", line 218, in <module>
    main()
    ~~~~^^
  File "/tmp/polyinference-issue6.ObTOdb/5631c51/src/polyinference/cli.py", line 176, in main
    records.get("resolution/" + body["report_ref"])
                ~~~~~~~~~~~~~~^~~~~~~~~~~~~~~~~~~~
TypeError: can only concatenate str (not "NoneType") to str
```

Saved UI-state CLI stdout. The command exited 0 with empty stderr.

```json
{
  "run": {
    "blocker": "fixture model stop",
    "status": "paused"
  },
  "processes": [],
  "reservations": [],
  "owners": [],
  "provisional": null,
  "reviewed": null,
  "repository_setup": null,
  "repository_summary": null,
  "tasks": [
    {
      "assignment": {
        "role": "specialist",
        "task_id": "project_setup"
      },
      "category": "setup",
      "execution": "interrupted",
      "report_ref": null,
      "resolved": false
    }
  ],
  "uncertain_operations": []
}
```

## Appendix 2. Exact temporary test code

### test_issue6_matrix.py

```python
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from polyinference.runtime.storage import Records


ROOT = Path(__file__).resolve().parent
CASES = [
    ("null-pending", {"execution": "pending", "report_ref": None}, None, False),
    ("null-in-progress", {"execution": "in_progress", "report_ref": None}, None, False),
    ("null-interrupted", {"execution": "interrupted", "report_ref": None}, None, False),
    ("null-cancelled", {"execution": "cancelled", "report_ref": None}, None, False),
    ("missing", {"execution": "pending"}, None, False),
    ("empty", {"execution": "pending", "report_ref": ""}, None, False),
    *[
        (
            action or "unreviewed",
            {"execution": "completed", "report_ref": f"report/{action or 'unreviewed'}"},
            action,
            action in {"keep", "revert"},
        )
        for action in (None, "keep", "revert", "retry", "defer")
    ],
]


def seed(state, cases, *, sentinel=False):
    db = Records(state / "records.sqlite")
    try:
        db.put_once("app/run", {"status": "paused"})
        for name, body, action, _ in cases:
            db.put_once("task/" + name, {"fixture_id": name, **body})
            ref = body.get("report_ref")
            if ref:
                db.put_once(ref, {"fixture_id": name})
            if action:
                db.put_once("resolution/" + ref, {"action": action})
        if sentinel:
            db.put_once("resolution/", {"action": "keep"})
    finally:
        db.db.close()


def status(state, source=None):
    env = os.environ.copy()
    if source:
        env["PYTHONPATH"] = str(source)
    args = [sys.executable, "-m", "polyinference.cli", "status", str(state)]
    result = subprocess.run(args, env=env, capture_output=True, text=True, timeout=20)
    print(json.dumps({
        "argv": args, "source": str(source) if source else env.get("PYTHONPATH"),
        "exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
    }))
    return result


def assert_result(result, cases):
    assert result.returncode == 0
    assert result.stderr == ""
    payload = json.loads(result.stdout)
    assert payload["run"]["status"] == "paused"
    assert sorted(payload["tasks"], key=lambda task: task["fixture_id"]) == sorted(
        [{"fixture_id": name, **body, "resolved": expected}
         for name, body, _, expected in cases],
        key=lambda task: task["fixture_id"],
    )


@pytest.mark.parametrize("case", CASES, ids=[case[0] for case in CASES])
def test_individual(tmp_path, case):
    seed(tmp_path, [case])
    assert_result(status(tmp_path), [case])


def test_mixed(tmp_path):
    seed(tmp_path, CASES)
    assert_result(status(tmp_path), CASES)


def test_empty_reference_ignores_bare_resolution_key(tmp_path):
    case = next(case for case in CASES if case[0] == "empty")
    seed(tmp_path, [case], sentinel=True)
    assert_result(status(tmp_path), [case])


@pytest.mark.parametrize("revision", ["5631c51", "f044e22"])
def test_historical_cli(tmp_path, revision):
    case = next(case for case in CASES if case[0] == "null-interrupted")
    seed(tmp_path, [case])
    source = ROOT / revision / "src"
    result = status(tmp_path, source)
    if revision == "5631c51":
        assert result.returncode == 1
        assert result.stdout == ""
        assert str(source / "polyinference" / "cli.py") in result.stderr
        assert "line 176, in main" in result.stderr
        assert 'TypeError: can only concatenate str (not "NoneType") to str' in result.stderr
    else:
        assert_result(result, [case])
```

### test_issue6_ui_saved.py

```python
import asyncio
import json

from polyinference.runtime.storage import Records
from polyinference.ui import TestUI

from test_issue6_matrix import status


def test_ui_and_cli_inspect_saved_pause(tmp_path):
    state = tmp_path / "state"
    task = {
        "assignment": {"task_id": "project_setup", "role": "specialist"},
        "category": "setup",
        "execution": "interrupted",
        "report_ref": None,
    }
    db = Records(state / "records.sqlite")
    try:
        db.put_once("app/run", {"status": "paused", "blocker": "fixture model stop"})
        db.put_once("task/project_setup", task)
    finally:
        db.db.close()

    manager = TestUI(tmp_path / "ui", state=state)
    run_id, = manager.runs
    view = asyncio.run(manager.view(run_id))
    print(json.dumps({"ui_status": view["status"]}))
    assert view["status"] == "paused"

    result = status(state)
    assert result.returncode == 0 and result.stderr == ""
    payload = json.loads(result.stdout)
    assert payload["run"]["status"] == "paused"
    assert payload["tasks"] == [{**task, "resolved": False}]
```

### test_issue6_ui.py

```python
import asyncio
import http.client
import json
from pathlib import Path
import subprocess
import threading

from polyinference.agent.controller import ProjectAgent
from polyinference.agent.services import AgentServices
from polyinference.config import AgentConfig
from polyinference.runtime.inference import ProviderError
from polyinference.runtime.kernel import KernelRuntime
from polyinference.ui import TestUI, make_server, read_records

from test_issue6_matrix import ROOT, status


def test_ui_setup_pauses_before_first_report(tmp_path):
    repository = ROOT / "ui-source"
    config = AgentConfig(
        repository=str(repository),
        state_directory=str(tmp_path / "reserved"),
        repository_mode="in_place",
        git_policy={"mode": "current", "task_branches": False},
        prepare_repository=True,
        objective="Inspect the disposable checkout in the setup phase",
        allowed_write_paths=["README.md"],
        closure_paths=["README.md"],
        local={"model": "offline-local", "base_url": "http://127.0.0.1:1/v1"},
        cloud={"model": "offline-cloud", "base_url": "http://127.0.0.1:1/v1"},
    )
    calls = []

    class StopAtFirstModelStep:
        async def generate(self, messages, max_output):
            calls.append(len(messages))
            raise ProviderError("Issue 6 offline setup pause", category="invalid_request", status=400)

        async def close(self):
            pass

    async def runner(selected):
        runtime = await KernelRuntime(selected).open()
        try:
            for binding, client in runtime.clients.items():
                await client.close()
                runtime.clients[binding] = StopAtFirstModelStep()
            return await ProjectAgent(AgentServices(runtime, selected)).run()
        finally:
            await runtime.close()

    path = tmp_path / "config.json"
    path.write_text(config.model_dump_json())
    manager = TestUI(tmp_path / "ui", config_path=path, runner=runner)
    server = make_server(manager, 0)
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()

    def request(method, path, body=None):
        port = server.server_port
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            conn.request(method, path, body, {
                "Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}",
            })
            reply = conn.getresponse()
            return reply.status, json.loads(reply.read())
        finally:
            conn.close()

    async def wait_finished(run_id):
        async with asyncio.timeout(30):
            while manager.active is not None:
                await asyncio.sleep(0.05)
        return request("GET", "/api/run?id=" + run_id)

    try:
        code, launch = request("POST", "/api/run", "{}")
        assert code == 202, launch
        run_id = launch["id"]
        code, view = asyncio.run(wait_finished(run_id))
        assert code == 200, view
        state = Path(manager.runs[run_id]["state"])
        records = read_records(state)
        task = records.get("task/project_setup")
        print(json.dumps({
            "http_post": 202, "http_get": code, "ui_status": view["status"], "model_calls": len(calls),
            "ui_launch_error": manager.runs[run_id]["error"],
            "run_status": records.get("app/run", {}).get("status"),
            "blocker": records.get("app/run", {}).get("blocker"),
            "setup_execution": task and task["execution"],
            "setup_report_ref": task and task["report_ref"],
        }))
        assert len(calls) == 1
        assert view["status"] == records["app/run"]["status"] == "paused"
        assert task["execution"] == "interrupted"
        assert task["report_ref"] is None
        assert not any(key.startswith("report/") for key in records)
        result = status(state)
        assert result.returncode == 0 and result.stderr == ""
        payload = json.loads(result.stdout)
        assert payload["run"]["status"] == "paused"
        assert payload["tasks"] == [{**task, "resolved": False}]
        assert subprocess.check_output(["git", "-C", str(repository), "rev-parse", "HEAD"], text=True).strip() == (
            "66a9bd33b5c5fdfaa131ca506aa8028ab914b162"
        )
    finally:
        server.shutdown()
        server.server_close()
        serving.join(timeout=10)
```

## Appendix 3. AI Assistance and Prompts

The two user prompts below are reproduced verbatim from the investigation conversation.

### Original investigation prompt

~~~~markdown
# PolyInference Issue #6 — Bug Investigation and Verification

## 1. Background

Investigate Issue #6 in the PolyInference repository:

https://github.com/demonking-mw/polyinference/issues/6

The reported issue is that `polyinference status` raises a `TypeError` when a task has `report_ref=None`.

However, the current implementation contains a short-circuit guard:

```python
body.get("report_ref")
and records.get("resolution/" + body["report_ref"])
```

I have already performed a manual reproduction by creating a temporary SQLite state database containing a task with `report_ref=None`.

The CLI successfully returned:

```json
{
    "report_ref": null,
    "resolved": false
}
```

I also used `git blame` and `git show` to identify commit `0f73c5cc`, authored by Billy Xu on October 17, 2026, which introduced the guard.

Interestingly, this author date precedes the creation of Issue #6 on October 28, 2026. The reason for this discrepancy remains unclear.

The repository maintainer, Marven, has requested a detailed investigation comment on the issue, including concrete testing evidence and disclosure of AI assistance.

## 2. Environment

Use the existing local WSL Ubuntu environment:

- Repository: `/home/fengxu2026/projects/polyinference`
- Python virtual environment: `.venv-linux`
- Python executable: `.venv-linux/bin/python`

Before proceeding, verify the current Git branch, commit hash, working tree status, Python version, and availability of pytest.

## 3. Investigation Objectives

1. Inspect the current `status` implementation, storage APIs, task schemas, resolution schemas, and relevant existing tests.
2. Understand the original root cause of the reported `TypeError`.
3. Determine whether the original issue remains reproducible on the current checkout.
4. Investigate additional valid application states and relevant edge cases.
5. Examine the Git history surrounding commit `0f73c5cc`, including author date, committer date, and available evidence of when the change entered the main branch.
6. Investigate plausible explanations for why the issue was reported after the guard's author date.
7. Identify existing regression test coverage and remaining coverage gaps.

## 4. Proposed Test Matrix

Investigate and test the following scenarios:

| Scenario | Expected resolved value |
|---|---|
| `report_ref=None` | False |
| Missing `report_ref` field | False |
| Empty `report_ref` string | False |
| Valid report reference without a resolution record | False |
| Valid resolution with action `keep` | True |
| Valid resolution with action `revert` | True |
| Other valid resolution actions, if supported | Determine from schema |

For each scenario:

- Determine whether it represents a legitimate application state or merely defensive input handling.
- Verify the CLI exit code.
- Verify that stdout contains valid JSON.
- Verify that the task remains present in the output.
- Verify the correctness of the `resolved` field.
- Inspect stderr for unexpected errors.

Also investigate whether a database containing multiple tasks in different states is handled correctly.

Expand or revise the test matrix if the actual schemas or implementation justify doing so. Explain any changes.

Where practical, investigate whether the original UI-paused execution scenario can be reproduced without requiring external model calls or credentials.

## 5. Constraints

This is an investigation task, not a bug-fixing task.

- Do not modify production code.
- Do not modify existing tests.
- Temporary investigation test files may be created, preferably outside the repository.
- Do not commit, push, merge, rebase, switch branches, or create a pull request.
- Do not install or upgrade dependencies without approval.
- Do not access or disclose credentials, API keys, or unrelated personal files.
- Use the existing Python virtual environment.
- Run targeted tests first.
- Avoid running the entire test suite unless necessary.
- Do not assume the issue is resolved before collecting sufficient evidence.
- Do not artificially modify production code to manufacture a passing result.
- Clearly distinguish verified facts, reasonable hypotheses, and unresolved questions.

The previously observed full-suite baseline was:

`3 failed, 836 passed, 2 skipped`

The maintainer is already aware of those three failures. They are outside the scope of this investigation. Do not attempt to fix them.

## 6. Expected Deliverables

Produce a detailed investigation report containing:

### A. Environment
- Git branch and commit hash
- Python and pytest versions
- Working tree status

### B. Root Cause Analysis
- Relevant source code
- Explanation of the original failure
- Explanation of the current short-circuit guard

### C. Git History
- Relevant commit information
- Exact before-and-after code changes
- Available evidence concerning when the guard entered the main branch
- Possible explanations for the issue's reporting timeline

### D. Test Evidence
- Complete test matrix
- Expected and actual results
- Exact test code
- Commands executed
- Exit codes
- Relevant stdout and stderr
- Actual pytest output, where applicable

### E. Coverage Analysis
- Existing regression tests
- Newly investigated scenarios
- Remaining coverage gaps
- Distinction between valid runtime states and malformed or defensive inputs

### F. Conclusion
- Whether the original issue remains reproducible
- Whether the current evidence supports closing Issue #6
- Whether additional regression tests would be worthwhile
- Limitations and unresolved questions

### G. Workspace Verification
- Final Git working tree status
- List of any temporary files created
- Confirmation that no production code or existing tests were modified

Do not claim that a test passed unless it was actually executed.

Provide concrete, reproducible evidence rather than a generic summary. The report will be independently reviewed by another AI assistant and a human developer before being used to write the final GitHub issue comment.
~~~~

### Follow-up prompt requesting evidence and file locations

~~~~markdown
The investigation is complete. Please provide the following information for independent review:

1. The exact file path of the full investigation report.
2. The paths of all temporary test scripts and test logs.
3. The complete test matrix, including expected results, actual results, and schema validity.
4. The exact Git evidence demonstrating that the guard entered main's first-parent history on November 5.
5. A list of all modified and newly created repository files.
6. An explanation of why documentation was modified and why the process-local inventory exclusion was necessary.

Do not perform additional tests or modify any files. Only report the existing evidence and file locations.
~~~~
