# Persistence, exclusive resources and blocking I/O

Durable generic records/artifacts and bounded host resource ownership underpin replay and inspection.

| File | Responsibility |
| --- | --- |
| [src/polyinference/runtime/storage.py](../../src/polyinference/runtime/storage.py) | SQLite versioned records, atomic compare-and-publish, retained journal and immutable artifact bytes. |
| [src/polyinference/runtime/exclusive.py](../../src/polyinference/runtime/exclusive.py) | Durable permits, async ownership waits and advisory filesystem locks. |
| [src/polyinference/runtime/blocking.py](../../src/polyinference/runtime/blocking.py) | Single bounded filesystem executor; cancellation joins submitted mutations. |

## Interface and ownership

Records own versions and atomic batches; applications validate their own record
semantics. Artifacts are content-addressed. Exclusive resource keys coordinate
cooperating runtimes; filesystem work is serialized off the event loop.
Artifact writers can supply a trusted classification and scoped chunk reads
verify the original digest. The MCP broker commits its principal conflict
permits with endpoint admission and releases them using its settlement path.

Retention/page defaults, SQLite busy timeout and exclusive lock polling now come from
central OS configuration (`docs/guides/os-tuning.md`). Independent record writers inherit
`runtime/os-tuning`; inspection/export/checkpoint readers inherit the saved SQLite timeout too.
A standalone database uses the canonical timeout only to discover its saved policy. Canonical records and
WAL/FULL durability are preserved.

Read-only observers use SQLite query-only mode. A managed batch requires a
matching coordinator at open and rejects stale standalone writers under
the write lock. Synchronous nested transitions use savepoints so the outer
bootstrap can publish ownership, authority and immutable inputs atomically.
If an outer commit fails with the transaction still open, the owner rolls
it back before processing another settlement. This prevents an unrelated
receipt from being trapped inside the rejected transaction.
Managed inference uses the same boundary to commit the OS submission marker
together with its call, token and priced spend reservations.
No transaction crosses a provider handoff or coroutine suspension. See
`tests/scheduler/test_port.py` for nested failure and rollback checks.

A scheduled coordinator can use connection-local SQLite TEMP triggers to
track changed effect and broker keys between queue reviews. This optional
index belongs to `scheduler/recovery.py` and disappears on close. It adds no
durable schema or evidence. The kernel still checks live records. Tests in
`tests/scheduler/test_scheduler_recovery.py` cover changes from either
connection and rollback of both an unresolved and a settled state.

## Principles to preserve

- SQLite atomicity does not make an external filesystem/Git mutation atomic.
- Stable immutable keys cannot be reused for different content.
- External editors need not honor advisory locks; detect drift before publication.
- Join mutating work after cancellation rather than asserting it never ran.

## Verification and related reading

[OS/storage](../../tests/test_os.py), [runtime](../../tests/test_runtime.py),
[recovery](../../tests/test_recovery.py) and [workspace output](../../tests/test_workspace_outputs.py) checks.

Concurrency audit scope (`docs/temporary/incidents/2026-10-20-concurrency-audit.md#os-concurrency-audit`).

After a fix/feature, update this guide and all affected docs/settings/navigation,
then record actual verification in `development-docs/FIXES.md`.
Follow documentation maintenance (`docs/maintenance.md`) in the same task.
