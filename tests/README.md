# Test suite

Developer onboarding (`dev-readme.md`) · Check commands (`docs/testing.md`) · Modules (`docs/modules/README.md`)

Offline fixtures use disposable repositories and transports. Tests are evidence
for specific guarantees; live providers, physical scheduling and sandbox behavior
need separately stated checks. Update affected docs and FIXES.md with every fix.

| Module | Coverage responsibility |
| --- | --- |
| [conftest.py](conftest.py) | Shared runtime/agent configs, repositories, transport fixtures and isolated XDG machine preferences. |
| [scheduler/test_admission.py](scheduler/test_admission.py) | Calendar pressure, supervised tool waits, independent capacity, shared forecasts, bulk expiry and rollback. |
| [scheduler/test_batch.py](scheduler/test_batch.py) | Managed CLI and SDK, focused and overview status, provider handoffs, per-task clocks and linked results, inherited route limits, bounded preparation, atomic claims, lost control acknowledgements, interrupted branch and result writes, cleanup, Top promotion and account recovery under contention. |
| [scheduler/test_calendar.py](scheduler/test_calendar.py) | Local time, DST, activation, catch-up and bounded recurring schedules. |
| [scheduler/test_compatibility.py](scheduler/test_compatibility.py) | Debug switch, parked historical work, ABI and source pins. |
| [scheduler/test_crashes.py](scheduler/test_crashes.py) | Real child termination at activation, handoff, checkpoint and successor boundaries, including Top workflow recovery with a newly offline model. |
| [scheduler/test_future_windows.py](scheduler/test_future_windows.py) | Protected future demand across monthly, weekly and rolling windows, prepared alternatives and projected releases. |
| [scheduler/test_graphs.py](scheduler/test_graphs.py) | Direct prompt parity, effect-level checkpoints, replay, response limits and validation of retry lineage. |
| [scheduler/test_host_recovery.py](scheduler/test_host_recovery.py) | Prepared intents, partial charges, retained response artifacts, owner validation, interrupted joins, cancellation and elapsed limits. |
| [scheduler/test_inbox.py](scheduler/test_inbox.py) | Private offline controls, pending status, revisions, duplicates and handoff to the next owner. |
| [scheduler/test_isolated_inputs.py](scheduler/test_isolated_inputs.py) | Managed documents, approved lookup roles and live aliases, workspace pins, read isolation, previous-answer labels and artifact verification across restart. |
| [scheduler/test_parking.py](scheduler/test_parking.py) | Supervised MCP read parking, reattachment order, expiry, orphans and permit retention. |
| [scheduler/test_plan_policy.py](scheduler/test_plan_policy.py) | Codex plan observations across aliases, group selection, absent CLI and metered restrictions, offline and expired evidence, Top bursts and cross-workspace account caps. |
| [scheduler/test_policy.py](scheduler/test_policy.py) | FCFS promotion, feedback, aging, agent rotation and parallel branches after a seed step. |
| [scheduler/test_port.py](scheduler/test_port.py) | Policy lease, state, watch, restart, stale decisions, parallel waits, ownership, failed commit rollback and worker release. |
| [scheduler/test_prepared_size.py](scheduler/test_prepared_size.py) | Prepared native and raw requests, reply sizes, tool excerpts, exact byte boundaries and model selection. |
| [scheduler/test_published_recovery.py](scheduler/test_published_recovery.py) | Process death after publishing a model result, retained account charges, expiry, retries and release of the only worker. |
| [scheduler/test_reply_links.py](scheduler/test_reply_links.py) | Exact occurrence selection, skipped inputs and release of quota for impossible follow-ups across restarts. |
| [scheduler/test_route_validation.py](scheduler/test_route_validation.py) | Calendar windows, multi-account pressure, refresh, spend, probe and capacity edge cases. |
| [scheduler/test_routing.py](scheduler/test_routing.py) | Model constraints, deterministic selection, measured duration, shared capacity, rolling reservations and observed quotas. |
| [scheduler/test_routing_transport.py](scheduler/test_routing_transport.py) | Loopback inference timing, authority at transport, retries and actual handoff accounting. |
| [scheduler/test_runner.py](scheduler/test_runner.py) | Normal and forced headless shutdown during startup, operation and drain, including one-shot runs and unresolved holds. |
| [scheduler/test_scheduler_recovery.py](scheduler/test_scheduler_recovery.py) | MCP holds, reconciliation scope, cancellation during discovery or handoff, controller failure, retries, deadlines and reply collection. |
| [scheduler/test_usage_evidence.py](scheduler/test_usage_evidence.py) | Same-time usage and quota snapshots, retry charges, missing token reports and unknown prices. |
| [scheduler/test_verified_tools.py](scheduler/test_verified_tools.py) | Verified Search settlement, matching intent, exact service authority and replay across repeat openings. |
| [scheduler/test_web.py](scheduler/test_web.py) | Browser controls, pause confirmation, later expiry previews, monitoring, privacy, 4,096-entry filtering, token evidence, stale drafts, disabling and narrow layouts. |
| [scheduler/test_workflow.py](scheduler/test_workflow.py) | Trusted fork and join, permitted host roles, dependency pins, shared allowance and synchronous defaults. |
| [scheduler/test_workspace.py](scheduler/test_workspace.py) | Chat scheduling, edit, interruption, preview, routing and runner parity. |
| [scheduler/test_workspace_resilience.py](scheduler/test_workspace_resilience.py) | Shutdown, interrupted controls, running and answer writes, overdue repair, shared conversations and inherited residency. |
| [test_agent.py](test_agent.py) | Coding orchestration and acceptance. |
| [test_agent_transitions.py](test_agent_transitions.py) | Validated attempts, retained long notes and replacement/replay. |
| [test_anthropic.py](test_anthropic.py) | Anthropic wire framing, payload limits and response handling. |
| [test_capability_boundary.py](test_capability_boundary.py) | Typed grants/ABI, native callbacks and non-coding programs. |
| [test_context_safety.py](test_context_safety.py) | Prepared bounds, context modes, compaction and grouped settings. |
| [test_contracts.py](test_contracts.py) | Packaged wire/schema invariants. |
| [test_costs.py](test_costs.py) | Usage/pricing estimates and aggregation. |
| [test_endpoints.py](test_endpoints.py) | Endpoint transport, admission, routing and concurrency. |
| [test_general_agents.py](test_general_agents.py) | Graph roles, OS V1 journal/replay, mixed-batch search selection, Simple continuations and inline edits, document lookup and Research evidence classification. |
| [test_history.py](test_history.py) | Shared snapshot archives, retention and failure isolation. |
| [test_http_integration.py](test_http_integration.py) | Complete coding workflow over real local HTTP fixtures. |
| [test_in_place_repository.py](test_in_place_repository.py) | Git setup, verified integration, concurrent/serial worktrees, source reuse and retained current-source review evidence. |
| [test_inference_simulation.py](test_inference_simulation.py) | Opt-in/normal parity, TPS sharing, faults/cooldowns, usage, durable replay, cancellation/deadlines and real coding runs. |
| [test_incident_fixes.py](test_incident_fixes.py) | Incident-derived lifecycle, provider and recovery regressions. |
| [test_inference_lifecycle.py](test_inference_lifecycle.py) | Split UTF-8/SSE terminals, malformed events and restart holds, message completion after delivery or retrieval, heartbeat/idle/total deadlines, native/caller quotas, shared adaptation allowance, late-result fencing, generic probes and real loopback streaming. |
| [test_mcp_base_install.py](test_mcp_base_install.py) | Optional SDK loading and configuration errors in a base environment. |
| [test_mcp_everything.py](test_mcp_everything.py) | Pinned independent Echo peer over stdio and loopback HTTP through the real broker. |
| [test_mcp_transport.py](test_mcp_transport.py) | MCP grants, labelled checkpoint replay, endpoint and conflict holds, recovery, deferral, cancellation and one-slot inference progress. |
| [test_builtin_web_search.py](test_builtin_web_search.py) | Packaged profile resolution, SDK authority, wire fingerprint, ranked result limits, replay and terminal versus unresolved errors. |
| [test_model_retries.py](test_model_retries.py) | Durable bounded retries, accounting and recovery composition. |
| [test_model_fallback.py](test_model_fallback.py) | Availability routing/window/restart, trusted native continuation, callback replay and original resource guards. |
| [test_four_repairs.py](test_four_repairs.py) | Corrected error lifecycle/replay, independent context units/counters/priorities, focused diagnosis authority/search novelty and actual linked source recovery. |
| [test_native_events.py](test_native_events.py) | Bounded native telemetry and terminal evidence. |
| [test_native_worker.py](test_native_worker.py) | Native brokered coding phases and source authority. |
| [test_os_config.py](test_os_config.py) | Nondefault OS tuning, persisted writer/inspector policy, validation, native buffers, private environments, workspace classification and config pins. |
| [test_os.py](test_os.py) | Kernel resources, effects, publication and replay. |
| [test_output_limits.py](test_output_limits.py) | Completion/cutoff classification and bounded smaller-output recovery. |
| [test_outputs.py](test_outputs.py) | Explicit artifact delivery, conflicts and interrupted recovery. |
| [test_resume.py](test_resume.py) | Generic automatic preparation, Responses/receipt recovery including token and UTF-8 byte limits, predecessor compatibility, exactly-once steering, multi-worker source and restart activation. |
| [test_recovery.py](test_recovery.py) | Persistent restart, known/uncertain effects and explicit recovery. |
| [test_regressions.py](test_regressions.py) | Adversarial workflow, drain/replan and incident schedules. |
| [test_runtime.py](test_runtime.py) | Runtime tools, scopes, cancellation and effect settlement. |
| [test_runtime_general.py](test_runtime_general.py) | Non-coding/artifact-only HTTP/native lifecycles and generic operator resume signals. |
| [test_saved_credentials.py](test_saved_credentials.py) | Data-only private key loading and environment precedence. |
| [test_setup_tools.py](test_setup_tools.py) | Setup/check selection, durable task-start/quota accounting and bounded coding tool behavior. |
| [test_sim_batch.py](test_sim_batch.py) | Invocation-only UI simulation, CLI/precedence, provider framing, admission/refill, saved settings and startup failures. |
| [test_tool_environment.py](test_tool_environment.py) | Private homes/caches and command cleanup. |
| [test_ui.py](test_ui.py) | UI launch/project picker/API/export/default settings, 128K machine preferences, owned Strata cleanup/signal exits and run-level Resume with both repository providers and durable recovery rejection. |
| [test_ui_agents.py](test_ui_agents.py) | Coding task/review/history projections. |
| [test_ui_frontend.py](test_ui_frontend.py) | Python wrapper invoking supported Node frontend checks. |
| [test_ui_os.py](test_ui_os.py) | Generic OS snapshot/inspection projections. |
| [test_ui_workspace.py](test_ui_workspace.py) | Workspace HTTP, pinned bindings, shared-kernel overlap, queue and Steer ordering, state-root confirmation, resident release and offline Search reconciliation. |
| [test_ui_workspace_browser.py](test_ui_workspace_browser.py) | Real Chromium chat switching, lost receipt confirmation across state roots, concurrent binding owners, agent drill-down, retry status, composer dimensions and keyboard controls with scripted providers. The workspace-browser job requires Playwright Chromium. |
| [Isolated host](workspace_qualification_host.py) and [live client](workspace_qualification_client.py) | Synthetic prompts against the shipped workspace. `followups` checks queued context and replay. `same-document` submits identical Research questions with different private records under the same source ID. Choose a fresh directory for submissions. `observe` reads an existing manifest, including older chats. |
| [Workspace release probes](workspace_qualification_edges.py) and [timed soak](workspace_qualification_soak.py) | Explicit pytest probes cover crash cut points, budget and token accounting, context limits, shared search, deadlines, receipt races, a free cloud lane behind a waiting local user and a Chromium operator paging through growing history. The soak uses a loopback wire peer. Set `--readers 3` for index and dashboard latency on the browser poll cadence. `--profile-final-monitor` saves a CPU profile after timing ends. Use `--report` on an existing directory to read its evidence. |
| [Coding simulator qualification](coding_sim_qualification.py) | Opt-in live two-assignment coding trial, lower-layer pacing probe, cloud-specialist control (`--cloud-workers`) or coding-console and CLI endpoint comparison (`--readiness`). Each trial uses a new evidence directory. |
| [test_user_briefs.py](test_user_briefs.py) | Durable notifications and evidence-based senior briefs. |
| [test_workspace_outputs.py](test_workspace_outputs.py) | Declared output/source precedence and dependency environments. |
| [ui_start.test.cjs](ui_start.test.cjs) | UI JavaScript launch/snapshot/inspection, direct Resume, optional persistent instructions, request replay, progress, guards and stale replies. |

Documentation-tool regressions have their own feature guide:
[test_project_docs.py](test_project_docs.py), described in
documentation tooling (`docs/modules/documentation.md`).

Run only appropriate checks, record actual results/limits, and keep historical
results separate. Follow documentation maintenance (`docs/maintenance.md`)
before finishing, including affected guide/settings/navigation updates.

The MCP CI job installs the Python and Node locks under
`tests/fixtures/mcp-everything/` and requires both Echo transports.
[mcp_support.py](mcp_support.py) builds the fixture's process specs and
process-bound grants using the public runtime API.
For local installation and independent qualification see
`docs/temporary/investigations/2026-11-18-mcp-tester-handoff.md`.

## Integrated reliability coverage

- [test_check_diagnosis.py](test_check_diagnosis.py) checks bounded checking-agent observations and read expansion.
- [test_exception_recovery.py](test_exception_recovery.py) checks fenced worker exceptions and inherited recovery limits.
- [test_inference_retry.py](test_inference_retry.py) checks bounded response attempts, replacement windows and replay.
- [test_module_planning.py](test_module_planning.py) checks versioned interfaces and dependency plans.
- [test_progress.py](test_progress.py) checks execution observations and evidence-based stagnation.
- [test_retry_export.py](test_retry_export.py) checks attempt provenance in shared run export.
- [test_semantic_review.py](test_semantic_review.py) checks source-backed exact-tree completion.
- [test_validation_feedback.py](test_validation_feedback.py) checks application-origin validation feedback without invented tools.

- [test_cli.py](test_cli.py) checks private runtime status and delivery commands.
- [test_cli_status.py](test_cli_status.py) checks a missing state directory,
  a missing database and successful status from existing records.

- [test_branch_integration.py](test_branch_integration.py) verifies attached-source preservation, context compaction with response validation, shared response-repair bounds across transport retries, and physical-attempt certainty/admission through recovery and restart.

[test_p0_repairs.py](test_p0_repairs.py) covers mandatory local file boundaries, cloud placement, immutable tuning, real proxy routing, inherited inspection timeouts, one local token pair/Strata restart configuration and uncapped native cloud completion with replay/accounting.

[test_testing_tasks.py](test_testing_tasks.py) covers test-only assignments without implementation/result
paths, empty write grants, optimistic-verdict correction, commit-free success/failure reporting,
manager review and publication replay in isolated and in-place repositories.
