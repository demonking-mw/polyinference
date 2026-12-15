# Runtime and provider tasks

The OS owns physical execution, resource facts, replay and durable evidence.
Provider serving behavior belongs to the provider; escalation policy belongs
to the calling agent.

| ID or trigger | Open work and completion evidence |
| --- | --- |
| Native interruption | Distinguish timeout from cancellation and drain for matching terminal evidence after requesting interruption. Preserve uncertainty when termination cannot be proved. See FIX-0068, FIX-0170 and FIX-0171. |
| Haiku input overflow | Review required-only input overflow separately from retryable output failure. The updated 96K/32K preset shipped; safe recovery routing is unimplemented. Reproduce rejection without provider submission before changing policy. See FIX-0179. |
| P1-09 | Archive long campaign history before bounded pruning. Verify rotation and visible gaps for a run beyond the retained journal limit. Old pruned events stay unavailable. |
| CONC-01 / RUN13-04 | Audit command serialization, stalled progress and journal churn with measured workloads. The effective worker-capacity fix shipped; the wider audit was not closed by it. |
| Workspace scheduler integration | After the fixed pilot, qualify a bounded late question on the running coordinator, one live objective view, input revision and attachment races, explicit continuation and independent submission. Unsupported steering must keep the draft and require consent for a new paid turn. Use the interactive follow-on in `docs/temporary/proposals/2026-11-19-scheduler-implementation.md`. |
| Scheduler batch pilot | Follow R1–R12 in `docs/temporary/proposals/2026-12-15-scheduler-design-requirements.md` and the delivery order in `docs/temporary/proposals/2026-11-19-scheduler-implementation.md`. Require a local preview, plain-language priority and time choices, controls before a PID exists, and each authorized result as it becomes available. Gate production on the paired CLI and staggered SDK workloads, worker-seat release, scoped uncertainty and reconciliation, and input provenance. Test younger pinned siblings, concurrent joins across restart, isolated row rejection, duplicate CLI clients, per-source restrictions, mixed MCP and inference account limits, clock changes and recovery probes. Verify cumulative objective budgets, expiry, no loss of accepted routine work and concurrent direct execution with policy removed. Keep learned routing out of scope. Automatic and explicit account-backed Search require verified retention of an ambiguous POST through restart before enablement. |
| Workspace shared hosting | Implementation and fixture qualification in FIX-0265. Track remaining acceptance coverage against `docs/temporary/proposals/2026-11-22-ui-v2-concurrent-chat-implementation.md`, including abrupt process termination cut points and additional browser conditions. |
| Single-kernel endpoint admission qualification | FIX-0207/0208/0265/0266 cover CLI, workspace and two-slot simulation. FIX-0267 covers four crash cuts and shared-budget restart. FIX-0268 completed 93 minutes with 192 unique chats and 256 acknowledgements. Three readers raised dashboard p95 from 0.080 s to 1.856 s in matched 300-chat runs. Reuse these baselines after scheduler integration and verify the open expiry, simulated coding and uncertain MCP release cases. |
| Expired workspace backlog | FIX-0266 reproduced 64 expired unsent followers still consuming queue capacity after restart. Verify independent deadline settlement, retained original provider hold and restored acceptance of fresh work. |
| Agent Monitoring history | FIX-0268 exercises an operator with all older invocations loaded while another client submits work. Four subsequent arrivals removed four previously visible choices. Reload recovered them. Verify continuous paging and retained selection across concurrent arrivals. |
| Coding simulator with Haiku | FIX-0266/0267 reproduced HTTP 400 with numeric temperature on both real workers and the coding-console readiness test. A fresh cloud-specialist control passed both independent repair checks. Verify the default simulated workers and both readiness entry points after an owning fix. |
| General-agent evidence ranking | Matching excerpts now cover later matches. Compare keyword count, BM25 and explicit source identity on held-out queries under the same excerpt budget. See FIX-0210. |
| ChatGPT web Search MCP option | The credential-free stdio path, explicit launch routing, saved-profile Chrome/CDP request flow and conversation read-back are implemented. Verify Codex identity pairing and run the paired Exa comparison. Run the independent cross-kernel and long-search acceptance in stage D of `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md`. |
| General-agent cloud turns | Compare Simple prefetch and local-first Research planning against current graphs on correctness, citation coverage, model calls and p95 latency. See FIX-0211. |
| MEM-02 | Reassess the proposed automatic context and explicit agent memory lifecycle against current packing and optional compaction. Keep canonical memory with the agent; test lifetime and retained evidence before expanding any generic OS interface. |
| MCP acceptance | The opt-in standalone implementation and local fixtures are in the working tree. Independently qualify deployment endpoints, remaining crash cut points around enqueue, claim, write and delivery, stateful backend isolation and workspace parity using `docs/temporary/investigations/2026-11-18-mcp-tester-handoff.md`. Managed scheduler activation requires its own checkpoint and same-process readmission qualification. |
| Queue selection implementation | Supervised discovery, session, retirement, token-fit fairness and native reply recovery passed. Section E1 of `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md` records the implemented settlement for a stopped native turn with a disposable snapshot violation. Managed scheduling still requires independent design sign-off. |
| Native managed-root settlement | A changed current or retired broker-managed root retains its reservation and uncertainty barrier. Specify how to settle confirmed provider termination and reconcile the managed effects independently before changing that disposition. |
| MCP queue progress | Both original idle-slot cases passed their new regressions. Queue, discovery, and tool reply now share the caller deadline, as specified in section E2 of `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md`. Workspace lookup titles remain a separate follow-up. |

For tools that take minutes, define a provider job handle and separately
journaled status/result lookups before enabling such jobs in an agent.
Qualify restart, duplicate submissions and late results. Decide how the agent
should end a definitively failed read when it has no recovery step. A failed
batch entry can retain a paused worker after its tool slot settles. Measurements
are in `docs/temporary/investigations/2026-11-19-agent-mcp-integration.md`.

The built-in web search task shipped in the working tree. SDK, single CLI,
mixed batch and hosted qualification are recorded in
`docs/temporary/proposals/2026-11-18-mcp-default-web-search.md`.

Read the native setup, Haiku overflow and concurrency evidence under
`docs/temporary/incidents/` before changing these paths. The runtime boundary
and open design gaps are under `design-docs/simplified-os/`. The original MEM-02
scope is in `docs/temporary/incidents/2026-10-20-memory-management-modes.md`.
