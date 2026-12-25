# Contracts and runtime ports

The packaged boundary between agent programs and replaceable OS implementations.

| File | Responsibility |
| --- | --- |
| [src/polyinference/__init__.py](../../src/polyinference/__init__.py) | Package and graph/wire version identity and the startup-only optional scheduler switch. |
| [src/polyinference/contracts.py](../../src/polyinference/contracts.py) | Wire records for processes, contexts, effects, tasks and results. |
| [src/polyinference/workspace_contracts.py](../../src/polyinference/workspace_contracts.py) | Workspace/source/grant types and safe relative paths. |
| [src/polyinference/execution_contracts.py](../../src/polyinference/execution_contracts.py) | Optional named command/check resource definitions. |
| [src/polyinference/ports.py](../../src/polyinference/ports.py) | Structural protocols for records, artifacts, processes, workspaces and effects. |
| [src/polyinference/primitives.py](../../src/polyinference/primitives.py) | Canonical serialization, content digests, intent fingerprints and generic limits. |

## Interface and ownership

Applications call `RuntimePorts`; `KernelRuntime` is one implementation. Bootstrap
registers explicit capabilities and native protocols. A native protocol may
require the Codex ChatGPT subscription with `codex_subscription=True`.
The managed SDK exposes the optional `runtime/process-control` version 1
after a scheduler owner attaches. Use `polyinference.scheduler.batch` for
bounded trusted programs, a custom ordering policy or leased decisions.
A disabled scheduler rejects the managed launcher before it opens state.
The default SDK wait permits live account updates. Choose
`await batch.wait(until_blocked=True)` to return for offline intervention.
The process-control view cannot dispatch effects or change a grant. See
`docs/modules/scheduler.md` for an executable example and restart semantics.
`MCPToolPorts` is the optional bootstrap protocol for `runtime/mcp-tools`
version 1. It binds a process and invocation to `BoundToolPorts`. Applications
use `ToolObservation` and `ObservationRef` without importing the wire SDK.
OperationPorts.prepare_resume(request_ref)
is the generic asynchronous execution-preparation boundary; caller-owned workflow
policy consumes its ready state and retained results. InferencePolicy is a generic caller declaration in runtime/inference-policy
(version 1): additional_retries and replace_undelivered. It grants no capacity or
termination proof. OperationPorts.uncertain() reports blocking effects; explicit
include_isolated=True also reports pending generation-only computation. WriteScopeError
belongs to ports; runtime.workspace_state retains a compatibility re-export.
ContextPart.retention_priority is an optional caller retention hint from 0 to 100; zero is omitted
from serialization. Required parts and whole tool groups retain their protections. This generic
mechanism conveys no task-completion or memory policy; see context (`docs/modules/context.md`).
In `ModelQuery`, set `temperature` to `null` to use provider-default sampling.
The required field also accepts existing explicit values from 0 through 2.
Some shared wire types retain coding
records for compatibility; their presence does not make coding mandatory.
The shared `TaskSpec.allowed_change_scope` accepts an empty list to represent no source-write
authority. This is a data-contract relaxation needed for agent test assignments, not a new runtime
permission or task policy. The agent still rejects empty scope for edits. Test observations use
`agent.reports.TestReport` through existing record/artifact ports, without a `PublicationReceipt`.

## Principles to preserve

- Stable identity pins the complete intent; changed arguments require a new intent.
- Providers, persistence and scheduling stay outside the port definitions.
- A general process can complete with arbitrary artifacts and no code/check/Git.
- The four shipped general graphs use role-pinned process/effect requests and a
  read-only capability through this boundary; their application policy lives in
  `src/polyinference/general_agents/`.
- Design fixture copies are provenance, not proof of implemented guarantees.

## Verification and related reading

[Contract tests](../../tests/test_contracts.py), [general-agent fixtures](../../tests/test_runtime_general.py)
and [capability boundary](../../tests/test_capability_boundary.py).

Runtime boundary (`design-docs/simplified-os/RUNTIME_BOUNDARY.md`) · Design contracts (`design-docs/langgraph-agent/README.md`).

After a fix/feature, update this guide and all affected docs/settings/navigation,
then record actual verification in `development-docs/FIXES.md`.
Follow documentation maintenance (`docs/maintenance.md`) in the same task.

## Integrated reliability branch (2026-10-26)

OperationPorts adds settlement/park_process, inherited recovery/resource accounts,
registered response validators/schemas and progress observations/inspectors.
WorkspacePorts adds private-tree/snapshot and explicit scoped handoff methods.
These are generic optional mechanisms; application code interprets task progress.
