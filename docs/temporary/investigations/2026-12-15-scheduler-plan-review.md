# Scheduler implementation review against feature/mcp

15 December 2026 · Pre-implementation review of the working-tree plan at `feature/sch` (`bcd8d3d`), using `feature/mcp` (`f89f403`) as the execution baseline. A fresh-context reviewer walked the design as an implementer and exercised the current runtime. The review covers a proposal. None of the managed behavior or claimed improvement has shipped.

## What the probes established

| Probe on the direct runtime | Observation | Required regression in the managed pilot |
| --- | --- | --- |
| Two cloud Simple calls, two slots and 1,400 run tokens | The raw adapter received no output cap. The OS reserved 530 and 529. Each call reported 900 tokens. Both completed and the run settled at 1,800, unchanged after replay. | Require a trusted bound before admitting under a hard ceiling. With a bound of 900 only one request can start. With no bound neither can start under that ceiling. |
| Simple and Research, each using an offline Exa peer | Both controls issued one lookup. A first-attempt 503 followed by a successful model retry produced **zero** lookups in each graph. The lookup checked the failed original effect. Reopening reproduced the outcomes without new model calls. | Resolve the successful producing attempt, preserve its input lineage, consume one logical outcome and perform exactly one lookup. |
| Native compaction with a recorded subscription flag | The scripted client saw a subscription requirement on the parent and none on 12 summary calls. No billing or external traffic was tested. | Derive access method and verified account from OS-owned lineage. Check both before every data transfer including native thread creation. |
| Synthetic process-control row and private marker in a disposable journal | Legacy `events` and `operation` exposed the marker. Legacy `cancel` replaced the control fields. These commands can open records directly. | Route every managed reader and writer through mode and access checks, even without a running kernel. Never give a stale controller a path through direct commands. |
| Delayed ordinary LangGraph `aput_writes` with synchronous durability | A successor ran before the first pending write failed. Invocation raised after graph state had advanced. Both nodes persisted on file-backed reopen. | Test a real file-backed saver and delay both save methods independently. Recover from the committed head and consumption record. |

These are controlled reproductions with scripted providers, local journals and a graph probe. The independent reviewer used a short event-loop heartbeat for asynchronous SQLite wakeups. Rerun them on the merged revision. Keep any upstream corrections in their owning modules. Do not make the scheduler compensate for an application retry bug or relax OS accounting to improve the benchmark.

## Design decisions after review

The reviewer recommended holding implementation until the failures above and the policy interface were resolved in the design. The revised `2026-11-19-scheduler-implementation.md` assigns each correction to its owner. The following requirements are the handoff for the implementing engineer.

| Decision | Owner and required check |
| --- | --- |
| Final model outcome | The OS resolves a retry chain to a single effective outcome. The application verifies that producer before Search and consumes the outcome in the graph checkpoint. Kill at each intermediate and final receipt. |
| Budget enforcement | The OS admits only bounded attempts under hard token limits. Scripted peers attest the fixture bound. A production provider must prove its own. Cost estimates and quota observations remain separate. |
| Authorization | The OS carries account and access constraints into helpers independently of protocol grammar. The adapter checks each data-bearing handoff. Test lease loss between thread and turn. |
| Direct access | Storage and all readers enforce the journal mode. An authorized sequenced inbox supplies control commands across connections. Test rejected reads and mutations, plus a real second-process command racing dispatch. |
| Saver order | The application saver publishes a complete checkpoint with the consumption digest. Pending task writes cannot authorize a successor. Test late, duplicate and rejected writes as well as full saves. |
| Replaceable policy | Lease renewal, an opaque policy checkpoint, decision CAS and unacknowledged service facts support a fresh policy process. Replay after pruning with two free seats and a provisional failure. Controller code alone interprets rounds. |
| Detached waiters | The OS evaluates whether a ticket could proceed if attached before asking the real queue to select it. One free worker and only suspended tickets must progress. Verify token-fit protection and MCP queue credits across restart. |

Keep direct and managed program pins separate. Exercise a fresh FIFO controller using only the public SDK, then take the reference package out of the installation. Direct concurrent execution and managed collection must coexist on independent resources. Loss of managed policy cannot grant a new managed start.

## Direct baseline and verification limits

* On `f89f403`, 10 direct checks passed across the batch, raw and native general programs, admission, recovery, shared budgets, workspace contention and base install. Two pre-existing workspace qualification cases failed. `test_waiting_turn_expires_behind_unresolved_predecessor` left a queued follower. `test_expired_backlog_frees_input_capacity_on_restart` returned HTTP 429 with 64 expired followers.
* With the optional MCP packages available to the coordinator and its stdio child, the companion's three test targets plus `tests/workspace_qualification_edges.py::test_blocked_search_pool_with_independent_private_chat` returned 30 passes, two expected failures and one skip. The 400 cancellation fixture retained a control hold after a matched read. The Search POST 503 fixture released both holds. Live Search was disabled. An earlier parent-only `PYTHONPATH` left the isolated stdio child without the dependencies. The four resulting fixture failures cleared with an isolated Python environment that resolved both processes to the same checkout.
* A separate SDK smoke test blocked imports of `polyinference.scheduler`, then ran five fresh batches of six invocations each. Two Research roots used supplied evidence, two Simple questions shared the cloud binding and two Simple lookups shared one MCP pool. Every batch returned all six expected answers. Each used two tool calls, peak one per model binding and no new calls on replay. The cloud queue consistently served the first Research planner, ordinary Simple and urgent Simple in that order. The scripted delays were shortened. This establishes the direct order only. The managed timing result is unmeasured.
* The current models parsed all four endpoint definitions and the direct fields of the four invocations in the plan. The three JSON examples parsed and their model, set, alias and grant references matched. The new configuration fields and managed execution still need implementation tests.

For the review the Python interpreter was 3.12 with LangGraph 1.2.16. The MCP runs used `mcp==1.30.0` and `jsonschema==4.23.0`. No customer state, live provider, enrolled Search or actual GPU was used. Run the supported CI environments separately.

## Independent requirements audit

A second reviewer checked the working-tree plan against all twelve requirements without receiving the earlier conversation. The reviewer found coverage for R1–R12 and recommended withholding sign-off on the version reviewed. The six findings and their dispositions below refer to that version. Acceptance of the revised behaviors still requires implementation and the named tests.

| Requirement | Failure in the proposed design | Revision and decisive check |
| --- | --- | --- |
| R4 | A root's older flexible child could hide a younger child pinned to the only Opus route. | Evaluate every ready sibling. Minimize distinct roots losing a pinned demand and then roots losing any demand. Reverse the sibling order and repeat with 30 children. |
| R6, R9 | Advancing one serial checkpoint could invalidate a parallel sibling's claim. | Give each SDK branch a qualified head. Join a verified receipt vector once. Crash before and after the join and reverse completion order. Keep the four graph adapters serial. |
| R10 | Equal classifications can hide different location or egress restrictions. | Apply all parent restrictions to each derived use. After restart a cloud-capable consumer of a local-only source must still send zero bytes to cloud. |
| R5, R8 | A forward UTC jump could shorten a duration-based block. An invalid recovery check had no clear disposition. | Enforce elapsed and absolute floors. A definitively rejected or proved-unsent check relinquishes its probe right while the gate stays closed. Race the next two probes after restart. |
| R5 | A tool pool and principal alone do not identify the account paying for discovery, tools and status. | Map managed MCP endpoints to verified account ledgers. Test two pools sharing one request per minute and an independently authorized status endpoint. |
| R9, R12 | A duplicate CLI command would contend for the exclusive coordinator lock before joining an active submission. | Compare scope, submission and pins through a read-only handle. Race original, duplicate, changed and unauthorized clients. Count one external action. |

**Direct evidence.** On `f89f403` a second `KernelRuntime` failed to acquire `coordinator.lock` during construction. With eligible built-in search and omitted documents, public Simple selected `web.search.chatgpt` and Research selected `web.search`. A second set of seven offline batch, general-program and Resume checks passed with a 10 ms event-loop heartbeat. The ordinary run timed out after 45 seconds on this host. These results do not establish normal timing or prove managed execution. No live calls were made.

**Policy check.** With A unavailable, one slot each on B and C and a higher-ranked flexible winner, enumerate each competing child's feasible set from {B}, {C} and {B,C}. Break a tie in favor of C by profile ID. A loss is avoidable when the other choice leaves every previously feasible child a route. Sampling the oldest child caused one avoidable loss among nine sibling pairs and three among 81 cases with two roots of two children each. Evaluating all siblings and counting distinct affected roots caused zero in both enumerations. This checks the specified comparison on small sets. It proves no general throughput gain.

**Additional acceptance changes.** The managed CLI and SDK isolate invalid rows and apply the Search gate after resolving defaults. Operator failure rates identify both counts. Separate interruption traces require an accepted resumed answer and one verified external write. The paired CLI protocol uses real elapsed time, an observer for individual committed results, and predeclared evidence for all six rows. All six input shapes passed the direct manifest, binding and search-selection checks. The two corpus matches and two field-guide responses were checked in memory. No paired timing result was collected.

## Power-user review of the proposed scheduler

15 December 2026 · An independent reviewer used the workspace to assess the proposal from a developer's perspective. The most important request was to add a quick question during a long review, understand the wait and correct the question without accidentally starting another paid turn.

### What the reviewer experienced

The reviewer opened an isolated `feature/mcp` workspace at `f89f403` in Chromium with two workers. One scripted local review occupied the local endpoint, another waited and a real Codex Cloud question asked for the value of `len(set([1,1,2]))`. Its chat showed “Queued” beside a zero. OS Monitoring showed a free Cloud slot and no Cloud waiter. The reviewer had to switch views and infer why the question had not started.

The answer `2` appeared after roughly 50 seconds including the wait and model time. “Message queued” was still visible under the answer. Trying **Steer** on a running local request produced a new queued turn before the app said steering was unsupported. The four operations settled with no remaining holds. Only the Cloud question used a live model. This was one direct-mode usability session. It gives no estimate of scheduler speedup, cost savings or the share of time spent waiting.

### What changes in the design

| User need | Decision |
| --- | --- |
| “Has my question gone out?” | In the fixed pilot, show one live queue from submission onward with send evidence, elapsed wait, blocker, next event and safe actions. Show each result as soon as it is available. Keep technical details optional. |
| “Where might my files go and which account pays?” | Preview the allowed choices, missing proof, access method, budget class and reserve eligibility without contacting any service. A real cloud profile may remain ineligible under a required hard limit. |
| “Can I give this priority?” | Use **Prioritize**, **Normal** and **Background**. Explain reserve use and retain the spending class. Keep numeric scores and per-step timing in advanced settings. |
| “Can I still get the reply after my cutoff?” | Distinguish **Aim to finish by**, **Stop sending new work at** and the end of authority to deliver a result. |
| “I just thought of a question.” | After the fixed comparison, support bounded additions to the running coordinator. Prevent a restart, a duplicate submission or a competing runner from being the default response. |
| “Did my correction take?” | Confirm the version that actually ran. Keep any rejected edit as a draft. Require a fresh choice before a separate follow-up. |

The requirements revision changes R3, R11 and the corresponding success checks. It places interactive intake and correction consent after the first evaluation. The implementation guide adds a live CLI view, a machine-readable stream and a scoped result reader to the pilot. A second dashboard, numeric sliders and per-step editors in the everyday interface add learning cost. Saved restrictions, selected-row controls and local completion or intervention alerts are later conveniences. Learned routing stays outside the pilot.
