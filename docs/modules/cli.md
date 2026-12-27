# Command line and saved credentials

The CLI loads configuration/environment and invokes application/runtime services for runs and inspection.

| File | Responsibility |
| --- | --- |
| [src/polyinference/cli.py](../../src/polyinference/cli.py) | Argument parsing, saved credential assignments, validate/probe/run/resume/status/export/steer/retry/reconcile/UI commands. |

## Interface and ownership

The installed `polyinference` entry point calls main(). Paths in configuration
resolve from its parent directory. CLI and UI share application/snapshot paths.
`run-agent CONFIG DESIGN TASK [--documents JSON]` loads the generic `RuntimeConfig`
and dispatches one of four non-coding graphs through OS V1. It resolves its two
paths relative to the configuration file, prints an answer artifact, and reuses
the exact input/intent on same-state retry. See `docs/modules/general-agents.md`.
The Simple search flags load the trusted alias, task label and egress grant.
The CLI rejects duplicate JSON fields before loading runtime configuration.
See `docs/modules/mcp.md` and `docs/guides/cli.md`.
`run-agents CONFIG MANIFEST [--sim-haiku]` runs a manifest of concurrent general
agents on one kernel, with distinct workflow IDs and a shared endpoint budget.
It prints individual outcomes in input order and exits unsuccessfully if any
invocation fails. Use fresh state for a changed manifest.
The default managed launcher accepts `--preview`, `--allow-add` and `--add-to`.
`scheduler-status` reads a consistent journal snapshot. The overview
distinguishes queue position from service and a confirmed earlier
submission from an unresolved current step or retry. Pending controls
appear alongside the current state until the host applies or rejects
them. The full control list retains request IDs. A Simple step that
uses a confirmed checkpoint also identifies that continuation. Use the mutually
exclusive `--input ID` and `--result ID` options for private, single-task
reads. A single unfinished result starts with the task's status and
local cutoff times and reports its own attempt totals. A completed result
retains its original format. Input inspection distinguishes results
waiting to load from verified receipts for each pinned prerequisite.
The overview separates the batch cutoff from earlier task and send
limits. The interval after sends stop
allows replies to arrive. The ordinary view and `--watch` omit private
inputs and answers. `scheduler-control` submits an idempotent control
to the owner or persists a supported request for the next owner.
An existing direct manifest selects its original driver.
Managed reconciliation restores the original provider wiring under the
exclusive lease with process starts disabled. See `docs/modules/scheduler.md`.
`workspace CONFIG [--port PORT] [--sim-haiku]` serves the general-agent chat workspace from
a generic RuntimeConfig. Its state directory becomes the workspace root for
fresh invocations and retained chats. See `docs/modules/ui.md`.
For offline inference reconciliation, the saved `shared-v2/effective-config.json`
selects the workspace runtime. It takes the workspace and kernel locks, restores
Search registration and checks the operation owner and type before settlement.
Coding runs still use the agent configuration. MCP retains its own verifier.

execute(..., resume_request_ref=...) calls ProjectAgent.resume after loading the
saved configuration and validating program compatibility. Coding recovery policy
lives in agent/resume.py; apply_resume remains a compatibility wrapper. CLI resume
CONFIG [--text instructions] records a run-level intent and uses this same service.
Successful activation records resume-outcome/; preparation/failure remains durable.
The agent permits its exact documented predecessor through an audited migration;
arbitrary historical programs/configurations remain incompatible.
Probes make real requests; schema validation does not establish provider readiness.
UI-only --sim-batch N validates 1..16 and passes invocation policy to TestUI;
it does not modify saved credentials or ordinary run/resume configuration.
UI-only --sim-inference reveals opt-in controls. execute installs an application
adapter only for SimulationAgentConfig; load_config recognizes that explicit saved
block for exact recovery without reapplying ambient batch overrides. Plain configs
retain AgentConfig and their original pins. Probes contact the actual provider.
See simulation ownership (`docs/modules/inference-simulation.md`) and usage (`docs/guides/sim-inference.md`).

## Principles to preserve

- Existing environment values outrank private saved credential assignments.
- Parse credentials as data; never execute env files or auto-load repo .env.
- Resume must honor program/config pins and uncertain-effect ownership.
- A noncompleted run is distinguishable by exit status and durable blocker.

## Verification and related reading

[Saved credentials](../../tests/test_saved_credentials.py), [history](../../tests/test_history.py)
and [recovery](../../tests/test_recovery.py).

CLI guide (`docs/guides/cli.md`) · Credentials (`docs/guides/anthropic-key.md`) · Recovery (`docs/guides/recovery.md`).

After a fix/feature, update this guide and all affected docs/settings/navigation,
then record actual verification in `development-docs/FIXES.md`.
Follow documentation maintenance (`docs/maintenance.md`) in the same task.
