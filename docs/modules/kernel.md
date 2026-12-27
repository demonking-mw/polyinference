# Kernel and durable effect execution

KernelRuntime composes OS services and settles stable operation intents with retained execution evidence.

| File | Responsibility |
| --- | --- |
| [src/polyinference/runtime/kernel.py](../../src/polyinference/runtime/kernel.py) | Bootstrap, effect dispatch, authority/budget checks, settlement, publication and reconciliation. |
| [src/polyinference/runtime/process_policy.py](../../src/polyinference/runtime/process_policy.py) | Static registration/dispatch policy, declared location/destination/classification and uniform limits. |
| [src/polyinference/runtime/resume.py](../../src/polyinference/runtime/resume.py) | Durable resume preparation/progress, completed response recovery and adapter recovery coordination without coding policy. |
| [src/polyinference/runtime/adapter.py](../../src/polyinference/runtime/adapter.py) | Historical StandaloneRuntime compatibility alias. |
| [src/polyinference/runtime/__init__.py](../../src/polyinference/runtime/__init__.py) | Runtime package boundary; sprint policy stays in the agent. |

## Interface and ownership

A managed batch pins its host contract under the coordinator lease, before
recovery writes. Optional guards check process activation, authorized route,
actual prepared inputs and attempt allowance at handoff, including retries.
For managed inference, the kernel commits the call count, token allocation,
priced spend allocation and submission marker together. A crash inside that
transaction leaves the original preparation with no new charge. A crash
after commit retains the original charge and requires settlement. No
provider call runs inside this transaction. Direct dispatch is unchanged.
An installed process-control port negotiates `runtime/process-control` version
1. Without a controller an offline managed collector may settle existing
evidence but cannot start processes. Only proven independent requests can
pass an unresolved scoped MCP hold. Unknown inference remains fenced.
See `docs/modules/scheduler.md` and `tests/scheduler/test_scheduler_recovery.py`.

Open KernelRuntime, install trusted application handlers/protocols and register
processes before dispatch. execute(original) follows retained OS retry outcomes;
individual attempts remain immutable. Generic publication invokes installed policy.
The kernel pins optional subscription requirements in native protocols and
rejects transports that cannot enforce them. Codex verifies its account and
model before sending the turn. Protocols without that requirement retain
their existing definition digest.
Endpoint retry_model is caller-selected; the kernel runs durable availability
routing through ModelFallback (`docs/modules/retries.md`) without choosing a coding model default.
Context preparation measures the complete adapter body, bounds counting by the original deadline,
enforces a separate byte ceiling and reserves measured/bounded input tokens plus output. The
OS accepts caller priorities without interpreting coding relevance; see context (`docs/modules/context.md`).
prepare_resume accepts a retained intent under the runtime coordinator lease,
recovers host receipts/completed query artifacts or an adapter-retrievable response,
and records OS-owned resume-preparation/ readiness separately from agent progress.
Cloud AgentJob calls use the OS cloud_agent_timeout_interrupt boolean (default false).
False logs once at endpoint.timeout_seconds and awaits the same job under its
original deadline, retaining admission and accounting. True enforces interruption.
Warnings are stored under runtime/warning/cloud-agent-timeout/ and sent to Python
logging; they do not change effect/process status or authorize replacement.
Completion receipts store artifact references, not duplicate response bodies. Unknown work keeps reservations; strict effects block dispatch, while explicitly isolated query-only computation is separately accounted for;
unsupported recovery is a bounded failure, never an inferred remote stop.
On a completed query, Resume rechecks reported output tokens against
the original allowance and UTF-8 bytes against the operation limit. It
performs these checks even if a saved response bypasses the provider
adapter. An over-limit result settles as failed and releases the physical
reservation. The original usage and failure stay available for audit.
The native finalizer verifies provider disposition, input integrity and brokered
callbacks before recording a completion receipt. A verified stop with an
unauthorized write confined to an operation-owned directory produces
`NativeWorkspaceViolation`. The receipt keeps diagnostics and verified usage.
Publication releases inference capacity atomically and replay returns the same
failure. Modified managed or retained views, unverified scans and unsettled
callbacks keep the relevant holds for reconciliation.
An enabled `mcp` block loads the optional broker under the coordinator lease.
It pins the catalog, creates a journal namespace, restores tool and control
owners, and charges remote steps before pool admission. Resume uses pinned
verification to settle a held exchange. Local tool settlement and reconstruction
from host receipts classify full results and excerpts before publication.
On open the kernel indexes successful receipts before accepting new work, so
outbound admission can account for data the process previously received. See
`docs/modules/mcp.md`.
Recovered accounting and application notification are restartable. Explicit Resume
also attempts status/receipt recovery for isolated generations without making them
blocking. Their original delivery remains discarded after physical settlement. Native jobs with
possible broker/host effects do not use the query-only recovery shortcut.
Trusted HTTPInference subclasses may implement generate_operation(request,
messages, max_output, prepared=...). This optional adapter owns its transport
timeout/service pacing inside the original operation deadline; normal clients retain
their old call path. Admission/grants/budgets/completion bounds still surround it.
terminal_call retrieves cancellation outcomes before settlement. The
application simulator (`docs/modules/inference-simulation.md`) is one caller; the kernel imports
no simulation settings or provider-specific pacing policy.

The resolved OS tuning (`docs/guides/os-tuning.md`) reaches records, primary/fallback
adapters, tools and context/recovery helpers and is retained for independent writers.
Kernel diagnostics and the durable version pin use one identity constant.

## Principles to preserve

- Replay returns settled evidence without duplicate execution.
- Unknown tools/native/effectful execution retains ownership/capacity and blocks dispatch.
- Explicit caller consent can isolate one undelivered generation-only call per lane;
  physical holds remain, late delivery is fenced, and replacements need spare capacity.
- Every actual submission consumes its own real resource reservation.
- No coding-record names, verdict grammar or Git prerequisites enter generic policy.
- Mandatory data constraints and compatible static hard rules are checked at registration and dispatch; unsupported weighted schedules reject.
- Unspecified placement cannot satisfy a local-only/cloud-only constraint; URLs and lane names are not placement attestations.
- Process limits must equal the runtime envelope; recovery cannot widen data policy or grants.

## Verification and related reading

[OS](../../tests/test_os.py), [runtime](../../tests/test_runtime.py), [recovery](../../tests/test_recovery.py)
and [general-agent](../../tests/test_runtime_general.py) fixtures.

Runtime boundary (`design-docs/simplified-os/RUNTIME_BOUNDARY.md`) · Open gaps (`design-docs/simplified-os/DESIGN_REVISIONS.md#open-implementation-gaps`).

After a fix/feature, update this guide and all affected docs/settings/navigation,
then record actual verification in `development-docs/FIXES.md`.
Follow documentation maintenance (`docs/maintenance.md`) in the same task.

## Integrated reliability branch (2026-10-26)

The kernel composes generic settlement/account lineage and read-only execution
observations through `runtime/lifecycle.py` and `runtime/progress.py`. The historical
adapter remains an import alias. No new OS dependency on coding-agent grammar or
Git policy is introduced. See recovery (`design-docs/implementation/WORKER_RECOVERY.md`)
and observations (`design-docs/implementation/PROGRESS_MONITORING.md`).
