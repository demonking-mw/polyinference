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
| Workspace scheduler integration | OS Monitoring covers the active and retained workspace invocations. Enable scheduling preferences, confirmed preemption, and shared provider capacity only after the scheduler and OS supply durable decisions, acknowledgements, and authoritative resource records. See `docs/temporary/proposals/2026-11-08-standalone-scheduler-design.md`. |
| Scheduler batch pilot | The plan was revised after two engineering reviews and is ready for owner inspection. See `docs/temporary/investigations/2026-12-01-scheduler-plan-review.md` for findings and `docs/temporary/proposals/2026-11-19-scheduler-implementation.md` for the build and pilot gates. Managed account-backed Search requires the ambiguous POST to retain ownership through restart. Investment milestones are in `docs/temporary/proposals/2026-12-01-scheduler-executive-plan.md`. |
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
