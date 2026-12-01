# MCP pool contention across supervised processes

Reviewed 2026-11-19 on the working tree of `feature/mcp` at `85e1f30`,
including concurrent web-search changes. Status: investigation. No runtime
implementation changed.

## Findings

The kernel admits one top-level effect per process. Each outbound exchange
needs a free slot in its server's pool and an available invocation-owned
session. External writes also need the principal's conflict permit. Each
supervised process keeps its resident worker while queued or awaiting a
reply. Model admission is independent. Kernel startup and admission limits
also apply when an unrelated process wants to use another endpoint.

The queue head can hold up independent sessions. In `runtime/mcp.py`,
`_head` checks process eligibility and write conflicts. `dispatch` checks
the head's session lock separately and retains the head ticket throughout
discovery. In both cases later callers can be ready while slots sit idle.
This costs callers part of their shared queue-and-service time budget.

## Local fixture observations

Used the existing HTTP mock, process registration and tool bindings from
`tests/test_mcp_transport.py` and `tests/mcp_support.py`. Started each
caller via `runtime.processes.start` on one kernel with a temporary journal.
Events controlled when the peer could finish. Pool counts came from the OS
journal and send order from the peer.

| Conditions | Observed result |
| --- | --- |
| Eight resident workers, eight distinct invocations, pool capacity one and then three | All eight calls succeeded in each run. At the peer the peaks were one and three respectively. Arrival order followed submission order. Both queues and hold sets ended empty. |
| Four resident workers, two independent pools, three calls held at the first peer | The fourth process finished its lookup on the second pool while all three first-pool calls were still outstanding. All three then completed on release. |
| Three distinct invocations share a capacity-three pool. Pause the first session's initial tools list. | One discovery hold and three queued tickets. The other two sessions sent no tool calls before release. A lookup on another pool completed. |
| Three processes share a capacity-three pool. A has a slow call. B uses A's invocation and matching authority. C has a separate invocation. | One tool hold and two queued tickets. C waited behind B's busy session. Another pool served a lookup. Releasing A let B and C complete. |
| Two resident workers, one active caller and one queued caller | Starting a third worker for an idle search pool raised the resident-capacity error. The search pool had no holds or tickets. |
| A sent read stalls past the production cutoff. A separate pool serves a lookup before the cutoff and receives another request after it. | At 60.1 seconds the read record showed `uncertain`, `reply_unresolved` and unknown termination. The driver could not finish with an unsettled effect. One slot stayed held. The second lookup saw `denied / reconciliation_required` and made zero additional tool sends, even though its own pool was empty. |

The tool cutoff is 60 seconds from enqueue or the remaining caller deadline,
whichever is shorter. Initial discovery also has a 10-second cutoff. A full
pool queue rejects new arrivals at 64 waiting tickets. These are v1 limits.
The existing transport suite also exercises cancellation, lost replies,
reconciliation and an independent model turn while a tool caller waits.

## Engineering follow-up

Make the pool head selection account for session availability and an active
discovery claim. Preserve ticket order among callers that can dispatch,
session serialization, write conflicts and durable ownership through discovery
and tool submission. Test with a blocked first discovery and a busy shared
session, asserting progress before releasing either gate. A long-running job
API would require a separate contract for remote job identity, status and
evidence of completion. Raising pool capacity alone cannot extend a deadline.

These runs measured kernel behavior with controlled peers. Production
latency, crash recovery under load and throughput as journal history grows
remain unmeasured.
