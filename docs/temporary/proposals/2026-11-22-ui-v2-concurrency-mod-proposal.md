# UI v2 modification proposal for concurrent chats

**Status** Draft for review · 2026-11-22

**Source** `feature/mcp` workspace and OS audit in `development-docs/FIXES.md#fix-0260`

## Goal

Let two browser windows submit prompts to independent chats on the same v2
workspace. Both Sends should receive an acknowledgement. The OS should run
their processes concurrently when capacity permits and queue work when it is
full. A browser disconnect should leave the accepted invocation running.

## Where the current workspace stops

The HTTP server can receive multiple requests. The composer nevertheless
disables Send when any invocation is active, and the server rejects a second
Send using the same workspace-wide gate. Each accepted Send gets a worker,
event loop, kernel, and journal of its own. Removing the gates alone would
allow independent kernels to enforce separate copies of the configured
endpoint capacity and budget.

`run-agents` already runs multiple graphs on one OS kernel. Its adapter shares
endpoint admission and scopes checkpoint, process, operation, and corpus
identities to each invocation. It pins a fixed manifest before execution and
closes the kernel when the batch finishes. The workspace needs to reuse that
scoping while accepting new invocations over time.

Current implementation references include `src/polyinference/ui-workspace.js`,
`src/polyinference/ui_workspace.py` and
`src/polyinference/general_agents/os_v1.py`.

## Proposed modification

### Keep one kernel open per workspace

Give the workspace server one coordinator, event loop, and live OS journal.
The HTTP handlers should submit requests to that coordinator. Factor out the
batch adapter's per-invocation setup for reuse without its fixed manifest or
end-of-batch shutdown. Install the configured endpoint bindings and supported
MCP profiles before opening the kernel. Pin each Send's model choices, input
references, program version, data policy, and tool grant.

The OS continues to enforce resident capacity, inference reservations, tool
pools, and effect settlement. Define the shared workspace budget and each
invocation's deadline before shipping. If chats need independently enforced
budgets, add explicit OS account scoping across their processes. Keep the
first release on existing OS admission. Scheduler-driven priority and
preemption can follow under their existing process-level contracts.

### Accept Sends durably and order dependent turns

Accept new Sends into a bounded queue. Persist the stable message ID, chat
ID, invocation ID, and validated inputs before returning an acknowledgement.
The same message ID with the same input returns the original acknowledgement,
including after a lost response or restart. A changed payload for the same
identity is rejected. Report queue saturation to the sender and retain the
draft for retry.

Start independent invocations as resident capacity becomes available. A turn
that depends on prior conversation history names the transcript revision or
preceding invocation it expects. Queue dependent turns behind their predecessor
and surface a clear status if the dependency fails or the revision is stale.

### Make the browser track each invocation

Keep Send available in a different chat while a run is active. Show whether
each accepted turn is queued, running, waiting for a named resource, complete,
failed, or awaiting reconciliation. The browser should use the server's
invocation ID to follow progress, so reloads and window changes reconnect to
the same work. The existing polling model is sufficient for this first change.

Read live capacity once from the shared journal in **OS Monitoring**. Filter
**Agent Monitoring** by invocation and preserve links from replies to their
processes. Keep historical single-run journals available through their
existing read path.

### Preserve execution state through interruptions

Distinguish a normal capacity wait from an uncertain external effect. A
normal MCP wait can overlap independent inference when resident and endpoint
capacity are available. A retained hold or unknown effect can block fresh
dispatch under the current OS rules. Surface the blocker and its owner, and
preserve the hold across cancellation, disconnect, and restart. Recover using
the original intent, configuration, grants, budgets, and deadlines. Narrowing
the OS dispatch barrier requires a separate contract and tests.

## Delivery and acceptance

1. Implement the workspace-owned host and durable queue. Prove that a second
   invocation can join the same kernel after the first has already started.
2. Switch the composer and monitoring routes to per-invocation status and
   the shared journal. Verify that retained journals remain readable.
3. Qualify the browser flow with two windows and scripted providers before
   enabling it by default.

| Scenario | Required observation |
| --- | --- |
| Two independent chats | Hold Chat A's MCP response, Send from Chat B, and observe B finish before A. Both invocations use one kernel and stay within the configured capacity. |
| Full capacity | A third Send is acknowledged as queued when the queue has room. It starts when the required resident capacity becomes available. |
| Same conversation | A turn that includes the previous exchange reads the pinned predecessor after it completes. A stale input receives a clear conflict. |
| Duplicate Send and reconnect | Two windows retrying the same message get one invocation and one set of effects. A reload reconnects to that invocation. |
| Restart and uncertain effect | The server restores the recorded queue state and retained holds. Any unresolved send stays visible and is reconciled under its original authority. |
| Monitoring and history | Live resources are counted once. Each reply opens the correct processes, and a chat from a legacy journal remains readable. |

The source audit reran six offline cases covering the active-run gate,
deduplication, restart, hold monitoring, shared-kernel replay, and progress
during MCP waits. These establish the baseline pieces. The two-window path
above remains proposed and requires its own acceptance run.

The [concurrent-chat and composer implementation plan](2026-11-22-ui-v2-concurrent-chat-implementation.md)
specifies the delivery order, interaction contracts, screenshot reference and release tests.
