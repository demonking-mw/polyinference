# Command line

You can run without the UI using the same configuration and environment:

```bash
polyinference run .polyinference/agent.json
polyinference status .polyinference/my-project-state
```

Run status is printed as JSON. `run` and `resume` exit with status 2 when the run
has not reached `completed`; inspect its blocker and evidence rather than treating
any saved commit as final success.

| Command | Purpose |
| --- | --- |
| `polyinference validate-config CONFIG` | Validate configuration structure. |
| `polyinference configure-local CONFIG [--strata-config FILE]` | Derive Strata startup context from the local token pair (`docs/guides/local-token-limits.md`), preserving the original file. Restart Strata before running. Makes no inference request. |
| `polyinference probe CONFIG --endpoint local` | Make one readiness request to the worker lane. Use `cloud` for the other lane. |
| `polyinference run CONFIG` | Start/drive a run in the configured state directory. Use fresh state for a new run. |
| `polyinference run-agent CONFIG DESIGN TASK [--documents JSON]` | Run `simple`, `supervisor`, `research` or `writer` with generic OS settings and a fresh state per task. Simple and Research can use public web search. See `docs/modules/general-agents.md`. |
| `polyinference run-agents CONFIG MANIFEST [--sim-haiku]` | Submit up to 256 objectives on one kernel. Worker capacity applies to active steps. Use `--preview` for offline validation. A fixed batch with only external blockers returns queued rows and status 1. Resolve the blocker, then reopen the same manifest and state. See `docs/modules/scheduler.md`. |
| `polyinference run-agents CONFIG MANIFEST --allow-add N` | Keep room for N live additions within the 256 limit. A closed batch stays closed. |
| `polyinference run-agents CONFIG ONE_ROW --add-to BATCH_ID` | Add one invocation from a one-element JSON array to that running batch. |
| `polyinference scheduler-status STATE [--watch]` | Inspect the managed batch, controls and blockers without displaying prompts or answers. A request awaiting host confirmation has yet to take effect. |
| `polyinference scheduler-status STATE --input ID` | Read the accepted task, revisions and dependents privately. See which results are waiting to load or have verified receipts. |
| `polyinference scheduler-status STATE --result ID` | Check one task's current status and attempts, then read its private answer as soon as it finishes. |
| `polyinference scheduler-control STATE ACTION ID` | Request `pause`, `resume`, `cancel`, `set_priority --priority top`, or a live `correct --revision N --task TEXT`. |
| `python -m polyinference.scheduler CONFIG [--once]` | Serve due chat turns without opening the web listener. Stop the web host before switching. Use Ctrl+C once to drain and again to request cancellation. Inspect unresolved calls after a forced stop. |
| `polyinference workspace CONFIG [--port PORT] [--sim-haiku] [--web-search-provider PROVIDER]` | Open concurrent chats and monitoring on one kernel. Use the original config to reopen queued work. The simulation flag assigns two remote Haiku slots to the local binding. The bundled launcher defaults public search to ChatGPT Search. See `docs/guides/ui.md`. |
| `polyinference status STATE` | Inspect application status, task reports, heads and uncertain effects. |
| `polyinference steer STATE 'Updated instructions'` | Record steering for the running coordinator to consume. |
| `polyinference resume CONFIG [--text "Instructions"]` | Record a run-level Resume request and continue through the same agent/OS recovery service as the UI. |
| `polyinference operation STATE OPERATION_ID` | Inspect one journaled operation. |
| `polyinference search setup CONFIG` | Open the dedicated Chrome profile for sign-in, including for an existing enrollment, and verify the saved session. |
| `polyinference search status CONFIG` | Check the saved Chrome session headlessly without submitting a chat. |
| `polyinference search disconnect CONFIG` | Revoke fresh sends from the dedicated enrollment and retain outstanding evidence. |
| `polyinference search reconcile CONFIG OPERATION_ID` | Close a matching prepared Search request before it can send, or import verified terminal proof. Use the original journal's effective configuration. |
| `polyinference reconcile STATE/shared-v2/effective-config.json OPERATION_ID --confirm-stopped --evidence FILE` | Resolve one uncertain workspace inference offline. Verify provider and host termination first. See `docs/guides/recovery.md`. |
| `polyinference export STATE OUTPUT.patch` | Export the initial-to-provisional code diff. |
| `polyinference ui --state STATE` | View a persisted run in the UI. |
| `polyinference ui --sim-batch N` | New-run remote Haiku simulation with N workers/slots (1..16), scoped to this server invocation. Works with --port/--config/--state; explicit resume keeps old state's saved settings. |
| `polyinference ui --sim-inference` | Reveal per-run normal/buggy/slow-buggy controls. TPS, batch, bug rate and optional seed are selected before Start. Details (`docs/guides/sim-inference.md`). |

Run `polyinference --help` or `polyinference COMMAND --help` for argument syntax.

With the standard install and a configured model, try
`polyinference run-agent examples/general-agents.v1.json simple "Search for Python zip strict and cite a source" --task-classification public`
in fresh state. Omit `--documents` for automatic web search. Supplying
even an empty JSON object selects the corpus. Batch entries use the same
rules. A host can disable automatic selection with `builtin_web_search: false`.

For Simple or Research, select a configured read alias with
`run-agent CONFIG research TASK --search-tool web.search
--task-classification public --tool-egress GRANTS.json`. The grant file maps
each approved alias to its server, principal and classification ceiling.
Use the task's actual classification. Batch entries also accept these fields
as `search_tool`, `task_classification` and `tool_egress`. The original
`--simple-search-tool` and `simple_search_tool` spellings remain supported. See the
ready-to-adapt launch in `docs/modules/mcp.md`.
`ui --state` imports an existing run for inspection; **Start run** still creates a
new run rather than resuming that imported run. To continue it explicitly, select
the run, optionally add instructions and click Resume. Supply its matching
--config when no saved config.json is available beside the state. CLI resume also
records an explicit run-level request; both paths retain work and allowances,
automatically prepare supported recovery, and reject incompatible saved programs.
