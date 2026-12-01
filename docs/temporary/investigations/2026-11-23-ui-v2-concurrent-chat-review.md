# UI v2 concurrent-chat handoff verdict

**Hold the full SWE handoff.** Reviewed 23 November 2026 against the working tree at `092c859` on `feature/mcp`, including the November 22 implementation plan and launcher edits. The composer, sidebar and main user journey are specified well enough to build. The shared host still leaves observable decisions about capacity, retries, ordering and recovery to the implementer.

**Disposition after revision, 23 November 2026.** The hold above records the verdict on the November 22 draft. The revised implementation plan accepts all five findings and the acknowledged-ID compatibility case. Its gates 13–18 specify the corresponding regressions. Engineering handoff can proceed. Release qualification still requires the implementation and test evidence.

## Requirements covered

| Requirement | Verdict on the specification |
| --- | --- |
| 1–2. Send in A, switch to B, send again | The independent drafts, per-chat acknowledgement handling and one shared kernel fit the workflow. Gates 1 and 2 require execution overlap when capacity permits. The failure and reconnect cases below affect this promise. |
| 3–4. Agent activity and progress | The active invocation supplies the ring color, even after a draft-agent change. Tint, reduced motion, waiting states and the accessible name are specified. Under the clarification recorded in FIX-0262 the single integer counts confirmed inference and outbound MCP requests for the displayed prompt. Its scope, reset and late-receipt rules are clear. |
| 5. Fit the viewport | The plan identifies the desktop minimum height and mobile page-flow rules, assigns scrolling to the transcript and editor, and tests the action group with zoom, long inputs and an open keyboard. Actual fit needs the proposed browser tests. |
| 6–8. Composer, actions, More and screenshot 3 | Control order, single Send versus Steer and Queue, unsupported-agent fallback, secondary options and the visual reference are clear. As previously clarified, Scheduling stays disabled and Workspace is agent-supplied. All four shipped agents declare Workspace unused and use the queue fallback. |

![Screenshot 3, supplied composer reference showing the workspace strip, attachment area, editor and bottom action rail.](../proposals/2026-11-22-ui-v2-composer-reference.svg)

Use the strip, card, internal scrolling and action placement as the visual reference. The plan specifies PolyInference document chips and controls for these surfaces.

## Revisions required before handoff

### 1. Release the worker after a definitively failed step

Section 2 waits for resident capacity to become available. Section 3 promises that a standalone successor runs after settled failure. A matched MCP error can make the adapter raise, leave the process paused and retain its resident slot. The archived Research journal for `ga-err.research-tool-evidence-0` still shows **paused, resident, zero MCP pool holds**. On a one-worker host the next chat can wait until its deadline despite an idle endpoint. Taking a graph out of the host's active-task map cannot free this slot. [Agent adapter](../../../src/polyinference/general_agents/os_v1.py) · [OS residency and hibernation](../../../src/polyinference/runtime/processes.py)

**Required decision.** After the agent declares terminal failure, have the host inspect its owned processes, use the OS settlement and release path for each eligible paused process, then wake admission. Record unresolved ownership and recheck it on reconciliation or restart. Add a one-worker test where A receives a definitive tool error and B completes on the same kernel. Repeat with a lost reply and assert the physical hold survives.

### 2. Bind lost-acknowledgement retries to the original state root

Section 6 retains prompt and attachment contents in tab-scoped session storage. The launcher accepts different configuration files on the same loopback port. A tab surviving that change retains the pending envelope, while the replacement root has its own message-ID table. Retrying a first Send with a null chat ID can create a second run using another workspace's bindings. Checking that the ID is absent in the new index cannot establish where it was submitted. [Launcher](../../../scripts/launch-v2.sh) · [HTTP server](../../../src/polyinference/ui.py)

**Required decision.** Assign a durable, opaque identity to the server's state root, distinct from the composer Workspace input. Return it on the index, bind it to the pending request and validate it at acceptance. Preserve a mismatched envelope for the original root and keep its document contents out of requests to the replacement host. Test lost acknowledgement on root A, root B at the same URL, then reopening A. Expect zero submissions to B and the original acknowledgement from A.

### 3. Make same-chat admission decisions distinguishable on the wire

Section 1 promises a 409 for a stale idle Send. Section 3 accepts Send behind an already pending head. While resident capacity is full, two tabs can both observe idle and send standalone prompts before either runs. After the first commit, the second request looks identical to a deliberate Send from a tab that saw the pending head. The proposed request carries the observed tail only when previous context was selected. Also, the current composer hides “Include previous exchange” unless the last row completed, which would hide the control needed by FIFO gate 3. [Composer eligibility](../../../src/polyinference/ui-workspace.js)

**Required decision.** Send the observed tail/acceptance sequence on v2 idle and pending-only Sends and compare it atomically, after duplicate-ID lookup. Use a sequence that stays stable across progress polls. Define the behavior for old callers that omit it. Offer previous-exchange context for an identified pending or running predecessor and surface a dependency failure if it cannot provide a reply. Test both tabs observing idle with no resident slot, then repeat with the second tab explicitly observing the pending head. Expect conflict in the first race and a queued turn in the second.

### 4. Guarantee room for an acknowledged steer that becomes a turn

Section 1 allows 64 waiting turns globally and another 64 undelivered steers per active target. Section 3 requires an accepted, provably unconsumed steer to convert to a queued turn when the target finishes. If the waiting queue is already full, a new 429 arrives too late, dropping the steer loses accepted text, and inserting a turn exceeds the limit. This affects the capable-adapter contract exercised by gate 4. All four shipped adapters take the immediate fallback path.

**Required decision.** Reserve a potential follow-up slot at steer acceptance and release it on durable consumption, or specify an equivalently bounded conversion policy. Preserve acceptance order, original cutoff and already pinned context dependencies. Keep the original HTTP acknowledgement replayable and expose the converted turn ID in the transcript. At the last available slot, race a steer against Queue, finalize before consumption, and restart before projection. Assert one disposition, one follow-up at most, and room within the global bound.

### 5. Give the operator a usable reconciliation path for the shared journal

Section 5 preserves uncertain work and gate 6 expects it can later be reconciled. The shipped Search command opens `CONFIG.state_path/records.sqlite` and acquires the kernel's exclusive lock. The plan puts the live journal under `STATE/shared-v2/state`, uses a derived host configuration and holds its lock for the server lifetime. Supplying the workspace launch config to the existing command addresses the wrong journal. Inspection alone cannot release the hold. [Search reconciliation](../../../src/polyinference/chatgpt_search/operator.py) · [Kernel ownership and configuration pins](../../../src/polyinference/runtime/kernel.py)

**Required decision.** Document one supported route. An offline route could persist the exact effective shared configuration, show the operation ID and config locator in Monitoring, stop the host, reconcile under its original pins, then restart and project the receipt. Exercise the actual operator entry point with a retained Search fixture receipt and queued follower. The follower should run once, and the original search should keep its single provider submission.

## Compatibility detail

The current HTTP caller can use the acknowledged message ID for `GET /api/workspace/invocation?id=…`. Section 1 introduces a separate server-assigned invocation ID. Specify that an ordinary Send keeps the old ID relationship or that the read route resolves the submission ID as an alias. Keep the existing lookup test for a caller that omits `action`. [Existing HTTP test](../../../tests/test_ui_workspace.py)

## Verification

Sixteen existing offline cases passed in WSL. These comprised the complete workspace HTTP suite, two fixed-batch isolation/MCP concurrency cases, and five residency, restart and physical-hold cases in `tests/test_reliability_plan.py`. The retained Research journal independently confirms the paused resident and zero pool holds. The shipped HTTP test still expects rejection of a second active Send. Its passing result establishes the baseline. The v2 two-window workflow, visual fit and live providers remain unqualified. No implementation changed.
