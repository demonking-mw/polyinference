# Process lifecycle

Generic explicitly started process continuations run under durable identities and bounded admission.
request_resume(records, process_id=None, text=None, request_id=None) records an
immutable operator intent under resume-request/. Explicit process signals validate
a paused, noncancelled process and link process-control/. Unscoped signals require
unfinished execution and link resume-control/run. request_id deduplicates accepted
input, including retries after acknowledgement loss. Acceptance is independent of
unsettled effects; KernelRuntime.prepare_resume and ordinary dispatch enforce
certainty before execution. No grants, budgets or coding records are interpreted.
Requests, OS resume-preparation/ and application resume-progress/ and
resume-outcome/ remain exportable.

| File | Responsibility |
| --- | --- |
| [src/polyinference/runtime/processes.py](../../src/polyinference/runtime/processes.py) | Register/start/status/wait/cancel/finish, one driver per process, deadlines and durable state. |

## Interface and ownership

`Processes.start` can reject admission with `ResidentCapacityFull`, a
`RuntimeError` subclass. The workspace host waits for capacity and keeps the
same process and original deadline. The OS releases a paused resident
through its settlement-checked hibernation path.

Managed hosts may gate `start` on a current process activation. A supervised
single read can transition from `resident` to `awaiting_mcp` only when the
owning driver directly awaits that operation. The broker retains its pool
permit. Reacquiring a worker advances the residency generation while keeping
the process owner and grant. Reattachment precedes application delivery.
Direct waits, writes, detached tasks and protected work retain their worker.

During an automatic retry the OS can change a managed process from
`resident` to `awaiting_retry` once its earlier model attempt has a
confirmed stop and a known failure. The original driver must be waiting
for that exact retry chain. The OS refuses the handoff if the process
still owns a permit, reservation, broker hold or unresolved operation.
This transition releases only the worker. The binding, deadline, retry
intent and earlier charges remain. No fresh operation may start from the
waiting state. A live continuation must reacquire the worker using the
same process generation and failed receipt. A new owner after a crash
checks the retained evidence before readmission.

On restart `release_orphan` can return a dead coordinator’s worker when
no live driver, control, permit, reservation or uncertain effect owns it.
A single prepared action may retain its pending intent without holding a
worker. The OS checks the exact request, process generation and unsent
state. A queued broker call must still be waiting for its first dispatch.
Process identity, authority and accounting stay intact. Resuming requires
a new admission under the original deadline. See `tests/scheduler/test_parking.py`,
`tests/scheduler/test_host_recovery.py` and `tests/scheduler/test_port.py`.

Applications supply ProcessSpec and an async continuation; the OS does not
decompose objectives. Resident worker capacity and model endpoint admission are
independent. Control/management treatment is explicit rather than inferred from roles.

MCP tool waits retain process residency except for the supervised read
handover described above. A known-unsent terminal result
counts as settled for parking and hibernation. Unresolved MCP controls,
possible tool sends and attached conflict permits retain their holds.

Resume text/request-ID bounds share canonical definitions with CLI/UI control
validation. See central OS configuration (`docs/guides/os-tuning.md`); process state
transitions and resource ownership are unchanged.

## Principles to preserve

- Cooperative cancellation preserves started effects and their certainty.
- A finished process need not produce source, Git commits, reports or tests.
- Do not hold an exclusive global execution lock while awaiting inference.
- Registration rejects unequal process/runtime limits before effects.
- Replacement drivers use the earlier process cutoff or inherited account deadline, including while waiting without effects.
- Durable process-residency admissions survive a paused driver; finish alone does not hibernate it.
- `hibernate(process_id)` releases resident capacity after pause, driver settlement or
  fencing, known effects and released permits and reservations. `start` rejects a
  paused process even after hibernation. Operator Resume records intent for the
  application to handle, and linked recovery can start a new ready process.
- Clean fenced parking performs safe hibernation. Unknown physical work never gains capacity from a lost driver.
- Worker publication uses OS finish; returned terminal drivers also settle residency. Paused drivers retain it.

## Verification and related reading

[General lifecycle](../../tests/test_runtime_general.py), [runtime](../../tests/test_runtime.py)
and [regressions](../../tests/test_regressions.py).

Boundary responsibilities (`design-docs/simplified-os/RUNTIME_BOUNDARY.md#responsibilities`).

After a fix/feature, update this guide and all affected docs/settings/navigation,
then record actual verification in `development-docs/FIXES.md`.
Follow documentation maintenance (`docs/maintenance.md`) in the same task.
