# OS settings for agent developers

This is the consolidated reference for OS settings exported to agents.
The schema lives in [system_settings.py](../../src/polyinference/system_settings.py);
all generic values and operational ceilings come from
[os_config.py](../../src/polyinference/os_config.py).
See central tuning (`docs/guides/os-tuning.md`) and the
file-by-file inventory (`docs/os-config-inventory.md`).
Wire resource types remain in [contracts.py](../../src/polyinference/contracts.py)
and command definitions in [execution_contracts.py](../../src/polyinference/execution_contracts.py);
the central schema uses those types, rather than separate configuration stores.

The bundled coding agent selects its OS defaults and UI preferences together in
[agent/system_settings.py](../../src/polyinference/agent/system_settings.py).
Workflow settings remain in [AgentConfig](../../src/polyinference/config.py).
There is no shared agent library. See the runtime boundary (`design-docs/simplified-os/RUNTIME_BOUNDARY.md`)
and `development-docs/FIXES.md#fix-0058` for ownership and verification.

## Configure one system block

> **Edited 2026-10-20 because** accepted changes need one current authoring
> contract, while unresolved code behavior must remain visible. The
> revision ledger (`design-docs/simplified-os/DESIGN_REVISIONS.md`) explains optional services, static
> routing, capability limits and the deferred shared library. In particular,
> the original U01–U04 gaps were repaired in the 27 October static/uniform profile:
> mandatory data constraints and supported static rules are enforced, unsupported
> weighted schedules/unequal limits reject, and paused residency requires explicit
> safe hibernation/readmission. The revision ledger retains prior evidence/limits.

Keep OS choices in one adjacent **system** block and workflow fields outside it.
All [agent examples](../../examples/agent.mixed.json) use this layout.
Python callers can pass the same dictionary as RuntimeConfig(system=...) or
AgentConfig(system=..., objective=...). The config.system property returns a
validated OS-only view.

~~~json
{
  "system": {
    "repository": "/absolute/path/to/project",
    "state_directory": "/absolute/path/to/fresh-state",
    "local": {"model": "served-model"},
    "cloud": {"model": "served-model"},
    "allowed_write_paths": ["example.py"],
    "context_policy": {
      "auto_deal_context": true,
      "auto_compaction": false
    },
    "inference_safety": {
      "output_recoveries": 2,
      "require_output_token_enforcement": false
    }
  },
  "objective": "Implement and verify the requested change."
}
~~~

This illustrates grouping, not provider installation or complete task setup.
A general agent supplies its own roles/protocols and uses bare RuntimeConfig
without requiring coding workflows, checks or Git.

Precedence is generic defaults, coding defaults when using AgentConfig, explicit
configuration, then **POLYINFERENCE_LOCAL_BATCH_SIZE** for local.max_inflight.
That environment override accepts 1–32 and is pinned at startup.
Explicit coding UI --sim-batch N (1..16) takes precedence for that server's new
runs. It suppresses the legacy capacity overlay throughout base and merged
validation, sets worker/local binding, worker/slot capacity and at least N full
context reservations. Custom Anthropic local endpoints retain every other field;
other protocols select the complete remote Haiku preset. Other bindings/providers,
per-call bounds, budgets and finishing reserves remain configured. The flag is
not serialized or written to environment/defaults; per-run config saves effective
values, while imported history is unchanged. RuntimeConfig.system is a validated
view of resolved values and never rereads ambient capacity. See
tester scope and recovery (`codex-haiku-setup.md`).

### Optional application inference simulation

UI --sim-inference exposes per-run modes. This is application test policy,
implemented by [inference_simulation.py](../../src/polyinference/agent/inference_simulation.py),
not a RuntimeConfig/Endpoint setting. Normal mode uses ordinary AgentConfig with
no new field or client. Buggy/slow runs use SimulationAgentConfig with this
top-level inference_simulation block, outside system:

| Field | Default | Meaning / accepted range |
| --- | --- | --- |
| mode | slow-buggy | normal, buggy or slow-buggy in launch controls; persisted simulated configs require buggy/slow-buggy. |
| tps | 30 | Nominal aggregate output TPS shared across active decoders; positive, at most 100000. Used only in slow mode. |
| batch | 2 | Worker/local slot capacity, integer 1–16; full-context reservation scales with it. |
| bug_rate | 5 | Percent chance of an incident per admitted attempt while healthy, 0–100; cooldown failures are additional. |
| seed | generated per run | Integer 0–9007199254740991; decisions hash simulator version, seed and operation identity. |
| prefill_seconds | 1.5 | Startup delay, 0–60 seconds. |
| prefill_tps | 2000 | Estimated prompt processing TPS, positive, at most 1000000; UTF-8 bytes / 4 estimate. |
| jitter | 0.2 | Relative speed variation, 0–0.5. Average active factors vary total capacity within this band. |
| stall_rate | 5 | Percent chance of a per-call predecode stall in slow mode, 0–100; independent of incident rate. |
| stall_seconds | 3 | Per-call stall duration in slow mode, 0–60 seconds. |
| restart_seconds | 15 | Server cooldown duration when a restart incident is selected, positive, at most 300 seconds. |

Selected simulation batch overrides --sim-batch and ambient capacity for that run;
normal retains the existing invocation configuration. The complete Haiku overlay
preserves custom Anthropic fields. Other local protocols select the full Haiku
preset; custom roles already bound local share its simulation. Explicit saved
simulation configs reinstate the adapter/resolved capacities on resume; old/plain
configs keep their original pins. No defaults, environment or historical state is
rewritten. The simulator version/settings are pinned in an immutable application
record. See usage, fault mix, timing and limitations (`docs/guides/sim-inference.md`)
and module ownership (`docs/modules/inference-simulation.md`).

Nested settings objects are validated with their own defaults: an explicit object replaces the
application's default object rather than recursively merging its preferences.

Legacy flat input is accepted. A field cannot appear both in system and at top
level. Unknown fields and non-object system values fail validation. Persisted
model dumps remain flat for compatibility. The CLI resolves repository, state
and output paths relative to the JSON file's parent; direct Python callers use
their working directory.

Configuration, programs and prompts are pinned for a run. Use fresh state for
incompatible changes; configuration schemas are not migrated. Updated 2026-10-23:
Resume permits one exact predecessor graph with identical other pins, recorded
by the agent as described in the runtime boundary (`design-docs/simplified-os/boundary/continuation.md#explicit-operator-resume-signals`).

## RuntimeConfig: complete OS field inventory

These are **generic OS defaults**. Coding/UI overrides are listed below.
Counts and capacities are positive unless stated otherwise.

| Field | Default | Meaning / units |
| --- | --- | --- |
| repository | required | Workspace root; an artifact agent need not invoke repository operations. |
| mcp | omitted | Optional `servers`, `tools` and `fixture_loopback` for process-bound tools. Install the `mcp` extra. Profile and grant fields are in `docs/modules/mcp.md`. |
| builtin_web_search | omitted | True installs the packaged anonymous MCP profile. False disables automatic selection. Public Simple and Research launches may select it when omitted. Every send needs the matching process and public egress grants. |
| web_search_provider | omitted | Application selection of `auto`, `exa` or `chatgpt` where the launch supports search. Keep the original choice when reopening a managed workspace or batch. |
| chatgpt_search_enrollment | omitted | Local directory for an enrolled ChatGPT Search profile. Requires the same authorized enrollment on recovery. Never include secrets in a task or monitoring report. |
| tuning | Canonical OSTuning defaults | Journal/paging/buffers/timing/tool/workspace controls; resolved and pinned. See central tuning (`docs/guides/os-tuning.md`). |
| state_directory | .polyinference | Durable records, artifacts, checkpoints and workspaces. |
| allowed_write_paths | [] | Exact repository-relative source grants, using POSIX paths. |
| closure_paths | [] | Additional relative inputs for workspace views. |
| checks | [] | Optional named command resources, defined below; acceptance stays agent policy. |
| local_token_limits | {"input_tokens":24000,"output_tokens":4000} | Single local worker-lane pair, including API stand-ins. Derives local context and admission. Cloud caps are provider-owned. |
| local | required | Endpoint lane using the Endpoint fields below. |
| cloud | required | Second endpoint lane; names do not determine physical inference location. |
| role_bindings | {"default":"local"} | Agent role to lane; at least one role is required. |
| prepare_repository | false | Optional repository-provider preference; the coding agent implements setup. |
| cloud_agent_timeout_interrupt | false | Strict boolean. Cloud AgentJob endpoint timeouts only log a warning and keep the same job running when false; true interrupts as before. Physical location selects cloud regardless of lane. Native stdio/proxy transport follows this choice; raw/local calls, original deadlines and explicit cancellation retain their limits. |
| output_directory | null | Optional output destination used by the coding application. |
| base_branch | null | Optional repository-provider baseline selection. |
| write_scope | explicit | explicit grants or project-wide grant selection with project; operations still need granted paths. |
| shell_execution | disabled | disabled, trusted or bubblewrap shell backend. |
| shell_fail_fast | false | Prefix shell scripts with Bash set -e -o pipefail to expose failing commands/pipelines. |
| max_workers | 2 | Durable ordinary resident cap, 1–16. The managed scheduler waits outside residency. A supervised tool read can lend its worker while retaining its physical permits. Other paused residents keep admission until safe hibernation. Independent of provider concurrency. |
| limits | defaults below | Uniform pinned RuntimeConfig operation envelope. Unequal registered process limits reject before effects. |
| data_policy | null | Optional mandatory run-wide DataPolicy ceiling; process policy can narrow it. Explicit endpoint placement is needed for a constrained location. |
| run_token_budget | 64000000 | Parent token reservation/usage allowance. |
| control_token_reserve | 0 | Nonnegative token allowance protected for management processes; less than run budget. |
| run_spend_budget_microusd | null | Optional estimated run ceiling in millionths of a US dollar. |
| max_artifact_bytes | 134217728 (128 MiB) | Run artifact storage cap. |
| max_workspace_bytes | 67108864 (64 MiB) | Per-workspace storage cap. |
| max_workspace_total_bytes | 1073741824 (1 GiB) | Aggregate workspace storage cap. |
| max_queued_operations | 128 | Inference admission waiters per endpoint, 1–4096. |
| max_command_seconds | 300 | Repository/workspace helper timeout, at most 3600 seconds. Shell/check operations have their own bounded timeout arguments. |
| max_model_response_bytes | 4194304 (4 MiB) | HTTP transport-body cap and native terminal-message cap; transport cutoff without termination proof remains uncertain. |
| max_model_request_bytes | 4194304 | Independent serialized UTF-8 request ceiling; legacy null uses the same canonical default. Token allowances remain separate. |
| context_policy | defaults below | Optional input preparation/compaction preferences. |
| inference_safety | defaults below | Output recovery and capability requirements. |
| max_repeated_model_failures | 2 | Permanent-failure circuit threshold for the same pinned model intent. |
| max_model_recoveries | 2 | Nonnegative upper bound for caller recovery and, independently, OS output adaptation; separate counters. |
| model_call_retries | 1 (bare OS); coding default 2 | Native extra attempts, 0–3. Caller additional retries follow separately; unchanged and output-adapted queries share the allowance. Unknown generation replacement requires explicit consent and retained capacity. |
| model_retry_delay_ms | 100 | Initial exponential retry delay, 0–60000 milliseconds. |
| model_retry_max_delay_ms | 60000 | Maximum retry wait, 0–3600000 milliseconds; original deadline also applies. |
| check_execution | disabled | Independently enables checks with trusted or bubblewrap. |

The former review_token_reserve spelling is an input alias for
control_token_reserve. New code should use the generic name.
Trusted execution runs host commands. Bubblewrap requires a compatible installed
Linux sandbox. Neither backend grants additional source paths.

## Endpoint: same schema on both lanes

| Field | Default | Meaning / units |
| --- | --- | --- |
| protocol | chat | chat, responses, gemini, anthropic, codex_app_server or codex_proxy. |
| base_url | http://127.0.0.1:8000/v1 | HTTP base including API prefix; direct app-server uses command. |
| model | required | Exact served model identifier. |
| api_key_env | null | Credential variable name, never the secret value. |
| command | ["codex","app-server"] | Native adapter executable and arguments. |
| max_inflight | 2 | Admitted concurrent requests/jobs, 1–32. |
| max_context_tokens | null standalone/cloud | Local compatibility projection of input_tokens + output_tokens; omitted for cloud. |
| reserved_context_tokens | null standalone/cloud | Local projection of context sum × max_inflight; cloud has no token-pool ceiling. |
| readonly_snapshot_root | null | Proxy's separately configured exact read-only snapshot root. |
| brokered_tools | false | Native endpoint supports explicitly granted host callbacks. |
| inference_location | null | Explicit local/cloud physical location. Otherwise localhost chat/Responses is inferred local; other cases cloud. |
| supports_temperature | true | Reject an explicit sampling request when false; supported requests forward the requested temperature. |
| reasoning_effort | medium | Native turn effort: none/minimal/low/medium/high/xhigh/max/ultra. The explicit turn value takes precedence over a startup command default. |
| reasoning_budget_tokens | null | Optional positive integer for a compatible local chat endpoint. The request sends the smaller of this value and half the selected output allowance, with a minimum of one. Omitted when unset or when no output limit is available. This hint cannot enlarge the reply limit. |
| retry_model | null | Optional caller-selected alternate on this provider/protocol. Fields: model (required), reasoning_effort (medium), fallback_calls (7; 1–32). Distinct primary required; codex_proxy unsupported. Explicit null survives serialization. |
| input_token_count_path | null | Opt-in same-provider relative counting route, e.g. /chat/completions/input_tokens or /messages/count_tokens. Receives the prepared raw request body and must return integer input_tokens. Native hidden context is unsupported; failure uses a labeled conservative bound. |
| timeout_seconds | 180 | HTTP/native job timeout or cloud-agent warning threshold (see cloud_agent_timeout_interrupt), at most 1800 seconds and bounded by original deadline. Raw lifecycle mode uses its shared total instead. |
| lifecycle | omitted | Optional InferenceLifecycle: transport sse/buffered; connect_seconds=10 (0–1800], first_output_seconds=180 (0–3600], idle_seconds=90 (0–3600], total_seconds=600 (0–7200]. Original logical/process deadline still wins. |
| estimated_microusd_per_token | null | Nonnegative token-price estimate for cloud spend admission; required for a configured spend bound on that cloud lane. |

Packing and compaction never reroute to another lane. Native app-server and proxy
cannot enforce a hard generation-token ceiling. Direct native preparation sends
size guidance, rejects detectable completed overages and reports the limitation.
The proxy passes the chosen output limit through HTTP but cannot certify native
internal work. **require_output_token_enforcement=true** rejects these adapters
before submission. HTTP token parameters rely on server enforcement; reported
overages are rejected.

## Limits and optional final reserve

These wire settings are referenced by system.limits. An explicit limits object
requires all non-optional fields; its default factory supplies this full envelope.

| Field | Generic default | Meaning / units |
| --- | --- | --- |
| max_steps | 2048 | Process operation count, including OS child/recovery operations. |
| max_model_calls | 512 | Process inference operation count, including compaction/recovery. |
| max_repairs | 0 | Application repair allowance; interpreted by the coding agent. |
| max_input_tokens_per_call | 24000 | Legacy input projection of local_token_limits.input_tokens; not a cloud cap. |
| max_output_tokens_per_call | 4000 | Legacy output projection of local_token_limits.output_tokens; not a cloud cap. |
| max_total_tokens | 16000000 | Process token reservation/usage allowance. |
| max_output_bytes | 262144 (256 KiB) | Visible model/tool output bound; cut model output cannot become actionable success. |
| max_wall_time_ms | 3600000 | Process lifetime allowance in milliseconds. |
| max_api_spend_microusd | 0 | Estimated process spend ceiling; zero means no additional process spend ceiling. |
| cost_guarantee | estimate | enforced is rejected: adapters cannot certify provider-enforced dollar quotas. |
| final_phase_reserve | null | Optional finishing reserve with the fields below; must fit within totals. |

| PhaseReserve field | Coding default | Meaning |
| --- | --- | --- |
| reconciliation_model_calls | 2 | Calls protected for reconciliation. |
| assessment_model_calls | 2 | Calls protected for assessment. |
| publication_steps | 2 | Operations protected for publication. |
| cleanup_steps | 1 | Operations protected for cleanup. |

All four reserve counts are positive when supplied. Ordinary OS compaction and
recovery preserve finishing reserves; they gain no new calls, deadlines, grants
or token credit.

## Optional context policy

| ContextPolicy field | Generic default | Meaning / units |
| --- | --- | --- |
| auto_deal_context | false | Permit OS input transformations; off means measure/report/reject unchanged input. |
| auto_compaction | false | Also permit model summaries of explicitly compactable blocks; requires automatic handling too. |
| compaction_trigger | 0.8 | Proactive trigger fraction of input allowance, greater than 0 and at most 1. |
| compaction_target | 0.6 | Best-effort target fraction, greater than 0 and below trigger. |
| max_compaction_calls | 8 | Child inference intent allowance per parent, 0–32; zero prevents new summary calls. |
| compaction_summary_bytes | 4096 | Maximum accepted UTF-8 bytes per chunk summary; joined summaries must be smaller than source. |
| recovery_headroom | 1024 | Desired headroom applied separately in token/byte units. Packing reserves at most 10% of each cap; compaction also uses its target fraction. |

Effective policy merges runtime defaults, then partial
ProcessSpec.extensions["runtime/context-policy"], then partial
OperationRequest.extensions["runtime/context-policy"]. These are host-agent
choices, not model-tool grants. Overrides cannot change routing, hard limits,
source authority or completion requirements.

| Mode | Configuration / agent responsibility |
| --- | --- |
| Manual | Both switches false. Agent manages memory, paging and decomposition; OS always checks overflow. |
| Packing | auto_deal_context=true, auto_compaction=false. OS omits eligible complete optional groups by ascending retention_priority, oldest on ties. |
| Assisted compaction | Both true. OS may also derive summaries above the pressure trigger. |
| Hybrid | Agent manages its own summaries/protected blocks and opts selected other blocks or requests into assistance. |

The service handles submitted ContextViews; it does not scan arbitrary memory
records in the background. Manual agents can opt particular requests into
assistance. There is no mandatory canonical-memory compactor.

Agents define each ContextPart:
- required=true, compactable=false: retain verbatim.
- required=true, compactable=true: retain representation; eligible data, summary
  or message blocks may be replaced with a derived summary.
- required=false: permit whole-block omission.
- retention_priority: generic 0–100 caller hint (default 0, omitted when zero);
  retain higher-priority optional groups longer. Required parts stay protected.
- call_id: keep tool-call/result groups together; a required member protects the
  group. Instructions and tool pairs are never summarized.

Compaction uses the same process, binding, grants and deadline with no tools.
Each child is a durable accounted intent. A summary-call failure is terminal for
that child, without a nested transport/output retry tree. Preparation can omit
eligible inputs or return overflow. Unknown effects stop submissions until
reconciliation. Large sources use fitting chunks within the call bound; there is
no recursive summary-of-summaries loop. If protected input still cannot fit, the
parent fails before provider submission.

Sources remain immutable artifacts. Summaries retain classification, source
lineage and data trust; retrieved data never becomes an instruction. Lossy
summaries do not prove semantic equivalence or task acceptance. Canonical memory
changes remain explicit agent decisions.

## Mandatory I/O safety and receipts

Local input allowance comes from local_token_limits.input_tokens, narrowed only by an explicitly smaller
caller context. Local raw protocols submit the paired output_tokens directly. Local context capacity and
admission derive from their sum. Cloud inference has no OS per-call token caps and its receipts identify
provider ownership. Native hidden context remains unmeasured; cumulative native thread usage is not final
response length. Completed local overages retain complete output as CompletedBudgetExceeded without
smaller-response replay; actual cutoff remains IncompleteGeneration and never executes partial actions.
Provider counters measure the exact raw body; unsupported counters retain labeled conservative bounds.
Independent max_model_request_bytes bounds serialized bytes, defaulting to 4194304 independently of response bytes.
Campaign accounting and original authority/deadlines still apply. See one local pair and startup (`docs/guides/local-token-limits.md`).

Preparation records context-receipt/<operation_id>. Dispatched results expose
extensions["runtime/context-receipt"]:
- context_ref, prepared_context_ref, prepared_digest identify original/derived
  views and the adapter input fingerprint.
- policy, original_bytes, submitted_bytes, required_bytes, max_request_bytes,
  original/submitted/required_input_tokens, input_allowance, unit and pressure
  separate byte and token measurements. measurement_provenance, tokenizer_ref
  and measurement_issue label the provider count or conservative fallback.
- output_reservation_tokens, output_token_enforced and native_context_scope
  distinguish actual raw enforcement from unmeasured native hidden context.
- omitted_refs, summaries, compaction_operations and intervened expose every
  intervention, source/summary links and charged child operations.

Records under context-prepared/, context-summary/ and context-call/ retain exact
derived views, reusable summary artifacts and child intents for inspection/replay.
Unfitting input returns a failed OperationResult with
extensions["runtime/io-error"]["category"] equal to input_overflow, its receipt,
and attempted-backend.submitted=false. Provider context rejection uses that
category with provider facts and submitted status. Host code receives the failure
independently of the oversized prompt. The agent can page evidence, select less
data, revise memory or decompose work before a new intent; protected constraints
are not silently deleted.

| InferenceSafety field | Default | Meaning |
| --- | --- | --- |
| output_recoveries | 2 | Smaller-response attempts, 0–3, also bounded by max_model_recoveries; zero returns the classified failure directly. |
| smaller_response_bytes | 4096 | Initial visible response size guidance, capped by max_output_bytes; next attempt halves it. |
| require_output_token_enforcement | false | Reject native adapters without a hard generation-token parameter before submission. |
| require_completion_metadata | true | Fixed true; cannot disable completion proof/cutoff rejection. |

Confirmed cutoffs, reported generation overages and completed oversized replies
remain failed observations. Their text is never an executed action or concatenated
result. Safe bounded recovery adds smaller-response feedback under the same
declared protocol, remeasures input, creates a new durable intent and charges
normal budgets. Original failures stay immutable; execute/replay projects the
effective result. Generic feedback requests smaller visible response content
under the caller's declared protocol, without imposing JSON (FIX-0085).
Disable output_recoveries when that assistance is unsuitable; incomplete-output
rejection still applies. Output-retry records expose lineage; an exhausted cutoff
exposes polyinference/incomplete-generation.

In a managed process the default scheduler can let other work run during
backoff or before a fresh attempt. The OS must have confirmed the failure
and stopped the earlier operation. A retry still needs the same binding,
time window and grants, an available worker and a new physical charge.
An in-flight or uncertain operation cannot yield its reserved capacity.

Missing completion metadata/unusable responses cannot become success; eligible
known-ended response failures use separate bounded response/transport retry.
Disconnects, timeouts or HTTP transport-body overflow without termination proof
retain uncertainty and occupied capacity. They need reconciliation, not blind
retry. Native jobs with brokered effects cannot use automatic smaller-response
replay. Grammar correction, meaningful output units and task acceptance stay
agent responsibilities.

## Optional command resources and coding preferences

Each checks entry has these fields:

| Check field | Default | Meaning |
| --- | --- | --- |
| name | required | Unique command resource name. |
| argv | required | Nonempty executable/argument list, without shell interpolation. |
| timeout_seconds | 60 | Positive timeout, at most 600 seconds. |
| output_paths | [] | Declared relative generated-output directories; tracked/granted source retains source authority. |
| required_paths | [] | Declared runner/fixture/entry source inputs. Coding planning covers their read closure or prerequisite ownership; worker materialization includes them after dependencies are kept. |

The coding agent's adjacent defaults select senior/cloud, worker/local and
specialist/cloud; enable repository preparation, shell fail-fast and automatic
packing; disable compaction; reserve 32000 control tokens; and use the envelope
above with max_repairs=2 and the finishing reserve above.
UI preferences in the same module select endpoints, grants, checks, one worker,
96000 input / 32000 output allowances and trusted shell/check backends. The Haiku
examples and general-agent workspace `--sim-haiku` use the same allowances with
128000-token endpoint context envelopes.
The Anthropic adapter sends the local pair's 32000 output cap as `max_tokens`.
In the coding UI, explicit configuration and machine preferences can select a
different pair. The `--sim-batch` overlay uses 96000/32000 when it replaces the
endpoint with the complete Haiku preset. It retains the explicit pair for an
already configured remote Anthropic endpoint. Native cloud jobs have no
enforced hard generation-token parameter.

Coding-only fields remain outside system: objective, repository_mode, git_policy,
dependency_prepare, prerequisite_checks, acceptance_checks,
senior_development_fraction, max_sprints, max_senior_corrections and
max_protocol_corrections, inference_policy, local_strata_config, local_strata_profile,
inference_retry, check_diagnosis, acceptance_criteria, max_review_reads,
max_worker_recoveries, max_cloud_recoveries, default_retry_model and progress_monitor. The
agent reliability reference (`docs/guides/agent-reliability.md`) gives all
nested defaults, bounds, semantic criteria and recovery interactions.
`max_review_reads` defaults to 16 (0–16), with eight source ranges per proposal.
Application planner messages expose total/used/remaining read and correction allowances,
schema read bounds, planning limits and process resources. The generic OS does not own this policy.
Agent default_retry_model selects Terra/high/seven for native cloud when the
endpoint has no explicit retry_model; null disables the default. The OS has no
model default. Agent input overrides OS defaults; explicit endpoint configuration
overrides the agent's default preference. See model fallback (`docs/guides/model-fallback.md`).
Absent inference_policy is omitted. Its additional_retries (0–3, default 0) and
replace_undelivered (default false) travel through runtime/inference-policy. The former
model_output_target_tokens input migrates to local_token_limits.output_tokens and is not serialized.
Local Strata startup settings can be synchronized with configure-local; cloud native jobs receive no
output-token allowance. local_strata_profile opts the UI into named-runtime startup;
new instances are bound to its process and cleaned up at exit, while reused ones
remain separately owned. See launch lifecycle (`docs/guides/launching.md`).
Fresh UI chooses one caller retry and the application Haiku 96000/32000 pair unless
machine preferences replace it; this machine selects 114688/16384 (128K total).
Generic OS defaults remain 24000/4000.
See endpoint lifecycle/testing (`docs/guides/endpoint-testing.md`).
max_protocol_corrections defaults to 3
consecutive malformed-reply corrections (0–16); valid replies reset the count.
The agent owns full evidence inspection, canonical memory and repository-aware
reuse of interrupted work through preserved_source_ref / resume_from.
Preservation never makes unfinished source an accepted commit.

> **Edited 2026-10-21 because** FIX-0086 added check-purpose selection in the
> coding agent, not the generic OS command schema.

| Coding check selection | Default | Meaning |
| --- | --- | --- |
| prerequisite_checks | [] | Setup/environment criteria. When present, setup runs these; they do not authorize final product acceptance. |
| checks | [] | Task criteria. Explicit legacy entries also serve final acceptance when acceptance_checks is omitted/null. |
| acceptance_checks | null | Separate final product criteria. Explicit [] disables the legacy fallback and requires initial setup to discover meaningful final criteria. Missing final criteria block completion. |

Setup can pin one discovered combined command per unconfigured purpose with
`checks.configure {name, argv, purpose, timeout_seconds?, output_paths?}`; purpose
is prerequisite, task (default), or acceptance. Discovered task criteria never
silently acquire final authority. Workers may use task/product checks, not
prerequisite-only criteria. All purposes use the generic Check fields above;
shared names must retain identical definitions. Explicit criteria cannot be
replaced and discovery closes after setup/planning. See the
configuration guide (`docs/guides/configuration.md`) for selection and fresh-state rules.
