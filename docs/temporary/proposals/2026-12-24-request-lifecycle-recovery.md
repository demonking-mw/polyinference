# Request history and safe restart

**Proposal only · 24 December 2026.** Issue #23 keeps the existing journal and
recovery rules. This separate idea would let operators see how far a request
got before an interruption and rebuild the same history on relaunch.

## Record each physical attempt

Extend the kernel's SQLite records and ordered events. Commit each event with
its corresponding state change. Avoid a second, independently written log.
Key events by operation and attempt ID, linked to process, invocation, provider
and the original configuration. Keep prompts and secrets out of the event log.

| Event | Evidence |
| --- | --- |
| OPEN | Intent recorded before any possible send. |
| DISPATCH | Committed before crossing the external boundary. Sending is now possible. |
| ACCEPTED | Provider acknowledged a request. Keep a protected reference for lookup. |
| CANCEL_REQUESTED | Cancellation was attempted. Work may continue. |
| CLOSE | Authoritative completion, confirmed failure or verified stop, including usage and result references. |
| RECONCILED | Later proof resolved an unknown outcome. Retain provenance and prior uncertainty. |

## Rebuild on relaunch

Load a consistent checkpoint with its last committed sequence and apply later
events in order, once per identity. Rebuild chat progress and the outstanding
attempt list. Reuse saved terminal answers. Restore the original deadlines,
reservations, accounting and grants. Never resend a request to reconstruct history.

An OPEN without DISPATCH proves no send only where all send paths enforce that
ordering. A crash between DISPATCH and ACCEPTED is ambiguous. For example, the
provider may have received the request just before the connection died. Keep
the kernel hold until an authenticated adapter lookup, trusted local supervisor
or approved operator evidence establishes the outcome. Require the original
verifier for MCP. Missing events, timeouts and disconnects cannot prove a stop.

Retain unresolved records through compaction. Checkpoint before pruning and
fall back to authoritative records on a sequence gap. Keep legacy uncertainty
intact. First compare reconstructed and current state in read-only mode. Test
crashes on both sides of each transition, duplicate events, late responses,
multiple attempts, concurrent chats and pruning before enabling recovery.
