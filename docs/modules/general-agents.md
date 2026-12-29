# Four general LangGraph agents on OS V1

These are small, trusted Python applications. The graphs have no PolyInference
import. The adapter uses the shipped OS. Invoke them with `polyinference
run-agent`, `polyinference run-agents` for a concurrent batch, or from the
local chat workspace (`docs/guides/ui.md`).

Simple or Research automatically selects anonymous MCP web search for an explicitly
public task with no supplied documents. A supplied document object
(including `{}`), a caller-defined `web.search` alias or
`builtin_web_search: false` suppresses this automatic choice. An explicit
read alias takes precedence and requires its own egress grant. In a mixed
batch each invocation receives only its selected grants.

The explicit `chatgpt` launch provider uses a dedicated pinned lookup
program for eligible public Simple and Research tasks. It inherits the
producing model turn's cutoff and retains the read-back assistant text as
project-labelled evidence under the invocation. Explicit fixture runs are
available. Automatic pairing remains release work.

Use `--search-tool ALIAS` or the batch field `search_tool` to select a configured
read alias. The older Simple spelling remains accepted. A model decision or
Research plan finishes before the adapter dispatches a lookup.
The invocation pins the search alias, task classification and egress grants.
Research uses each of its one to three planned questions as a query, including
questions from a corrected plan. The local extractor receives that question's
paired call and receipt-backed evidence. The cloud report receives all pairs
alongside the findings. The result artifact inherits their highest classification.
Each lookup keeps its receipt and labelled excerpt in the checkpoint. Every
subsequent model decision rechecks those references and the model's data
policy. A derived query inherits the effective inputs' maximum classification.
See the sample launch in `docs/modules/mcp.md`.

| File | Responsibility |
| --- | --- |
| [graphs.py](../../src/polyinference/general_agents/graphs.py) | Four public `StateGraph` designs and their `AgentIO` context protocol. |
| [os_v1.py](../../src/polyinference/general_agents/os_v1.py) | Bind graph model/lookup requests to V1 processes, durable effects and artifacts. |
| [__init__.py](../../src/polyinference/general_agents/__init__.py) | Export graph builders and context for external LangGraph callers. |
| [general-agents.v1.json](../../examples/general-agents.v1.json) | OS-only `RuntimeConfig` with raw local inference and GPT‑6.1 Sol over native Codex Cloud. |

| Design | LangGraph path | Roles | Source pattern |
| --- | --- | --- | --- |
| `simple` | Bounded decide → optional lookup → observe → answer | General model plus read lookup | Anthropic's bounded tool-using agent loop |
| `supervisor` | Plan 1–3 subtasks → local worker for each → synthesize | Cloud planner/synthesizer, local worker | Orchestrator–workers |
| `research` | Plan evidence questions → lookup and local extraction → cited report | Cloud lead/reporter, local extractor | Multi-agent research lead/worker, supplied documents or a granted search alias |
| `writer` | Set criteria → local draft → cloud evaluate → at most one local revision | Cloud planner/evaluator, local drafter | Evaluator–optimizer |

The source designs are [Anthropic's building-block patterns](https://www.anthropic.com/research/building-effective-agents)
and [multi-agent research account](https://www.anthropic.com/research/multi-agent-research-system).
They describe patterns, not tested performance for these PolyInference implementations.
The research graph copies the lead/worker *shape*, with serial workers and bounded evidence lookups. The writer is the fourth design because the request listed three
categories while asking for four agents. No agent promises a quality gain without
qualification on its target models and tasks.

## Run

Edit `examples/general-agents.v1.json` for the local raw-text endpoint and a
**fresh** state directory per task. Cloud defaults to GPT‑6.1 Sol through
the ChatGPT Codex login. See `docs/guides/cloud-codex-default.md`. The
three multi-level designs require distinct bindings declared `inference_location`
`local` and `cloud`; the declarations do not measure actual hardware or model quality.
The workspace's explicit `--sim-haiku` mode assigns the local role to remote
Haiku and retains its cloud location in policy and records. Ordinary
`run-agent` launches keep the original placement validation.

For Simple, set `role_bindings.general` to `local` or `cloud` to choose the
endpoint for all its model steps. The example selects cloud. Keep the
`local` role configured for the brokered document lookup.

`repository` field is required by V1 settings but the path is not opened. No Git,
checks, source writes, native tool calls, package install or local model startup is
part of these programs. The CLI takes the task as text and optionally a JSON object
of source ID → document text:

```bash
polyinference run-agent examples/general-agents.v1.json simple "Summarize the supplied notes" --documents notes.json
polyinference run-agent examples/general-agents.v1.json supervisor "Explain the tradeoffs"
polyinference run-agent examples/general-agents.v1.json research "What do the supplied records show?" --documents notes.json
polyinference run-agent examples/general-agents.v1.json research "Find the official PEP for zip strict and cite it" --task-classification public
polyinference run-agent examples/general-agents.v1.json writer "Draft a concise project update"
```

Successful invocations produce JSON with `answer` and an artifact reference. A
repeated completed invocation replays settled effects. A paused or uncertain
process remains held for operator inspection; this runner has no generic Resume.
Use a new state directory for new input or changed graph/configuration. Research cites URLs or source IDs from the selected evidence. Claim verification
depends on the reporting model.
Simple also uses this lookup when no external tool is selected. The corpus is limited to 64 documents
and 128 KB. Each query returns at most three excerpts of 2,000 characters, chosen
to cover query terms within each selected document.

### Simple lookup limits and correction

Built-in Exa, ChatGPT Search and document lookups accept up to 500 characters
per query. Simple checks the generated query, including surrounding whitespace,
before requesting a lookup. It sends accepted text unchanged. The V1 adapter
reads a directly declared nonnegative integer `properties.query.maxLength`
from the registered public capability schema. For other schemas,
`GraphContext.simple_query_max_chars` defaults to `None` and the runtime
still enforces the full schema. Plain LangGraph callers can supply this limit.

Once per invocation, an overlong query can trigger one more model decision
with the same task, role and previous observation. For example, a corrected
`decide-0` uses `decide-repair-0` and can return a final answer or supply
the query for `lookup-0`. The lookup inherits the producing decision's
inputs. The correction uses normal model accounting and deadlines. It leaves
the lookup allowance at one for ChatGPT Search and three for other sources.
The checkpoint records the spent correction. A repeat length violation
ends the invocation before another lookup. Replaying a settled step reuses
its journaled result.

## Concurrent batches

`polyinference run-agents CONFIG MANIFEST [--sim-haiku]` runs a JSON array of
invocations on one kernel. Each entry has a unique `id`, `design`, `task`,
optional `documents` object and optional `binding` for Simple. Public
Simple and Research entries can omit documents and set `task_classification` to `public`. For example:

```json
[
  {"id":"research-notes","design":"research","task":"Which result was reproduced?","documents":{"record":"The second run reproduced the result."}},
  {"id":"quick-check","design":"simple","binding":"cloud","task":"Summarize the notes","documents":{"notes":"The comparison control passed."}}
]
```

Use a fresh state directory for a different manifest or configuration. Set
`max_workers` to at least the number of entries. All entries share the configured
kernel budget and endpoint slots. An invocation owns its checkpoint, processes,
effect identities, result and corpus grant. Results arrive as an array with one
entry per invocation; CLI exit status is nonzero if any invocation fails.
An identical completed batch can be read from its saved state without submitting
new inference. A paused or uncertain effect needs operator inspection.
`--sim-haiku` uses remote Haiku with the same placement rules as the workspace.
The browser workspace also hosts independent chat invocations on one kernel.
Its coordinator accepts additional invocations while the kernel is open and
serializes the turns of each chat. The CLI batch retains its fixed manifest.

## V1 adaptation and difficulty

The pure graphs pass `AgentIO` through public LangGraph runtime context. The V1
adapter creates one static-role OS process per model/tool step, so a cloud node
cannot impersonate a local process. It creates immutable `ModelQuery` or typed
`CapabilityCall` intents with stable step IDs, saves them before execution, and
uses the OS journal for replay, grants, budgets, deadlines and result artifacts.
The corpus lookup uses a read-only `sources.lookup` capability.
The graph uses the OS SQLite checkpointer; no LangGraph internals are patched.
The shared GPT‑6.1 Sol binding uses a tool-free native `AgentJob`. The
adapter pins a subscription-only protocol with an empty private working
directory and a typed text envelope. It unwraps that envelope into the
graph's existing text contract. Raw endpoints continue to use
`ModelQuery`, and document lookup is a separate capability effect.
For Anthropic model queries, the adapter delegates sampling to the provider.
The Haiku stand-in sends a streaming Messages request with a 32,000-token
output ceiling, a top-level system instruction and a final user message.
Anthropic documents the removal of legacy sampling fields and the default
adaptive thinking behavior in its [Haiku 5.5 migration guide](https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide).

| Modification | Difficulty | Reason |
| --- | --- | --- |
| Pass `model` and `lookup` through graph context | Low | Public `context_schema` and async nodes suffice. |
| Convert text decisions to V1 effects | Moderate | V1 raw adapters have final text, not native typed tool calls; strict JSON and a brokered lookup replace stock `ToolNode`. |
| Keep cloud/local roles and replay stable | Moderate | V1 pins a role per process and an intent per operation; the adapter creates serial step processes and immutable requests. |
| Resume arbitrary interrupted graphs or native tool agents | High, outside this implementation | V1 has no generic graph activation or typed chat/tool-turn adapter. Paused/uncertain effects require operator reconciliation; stock `create_agent` cannot be dropped in unchanged. |

The graph driver itself runs in trusted application Python; every model and lookup
effect enters OS V1. This is not an isolation boundary for arbitrary third-party
Python plugins. Each chat turn starts a fresh invocation through this adapter
with pinned role aliases and a cutoff inherited from acceptance. The graph
replays settled requests under their retained IDs. One process supports one
active top-level effect. Different chat invocations can hold separate workers.

## Verification

`tests/test_general_agents.py` exercises all four graphs with scripted replies
and the real OS journal. The Simple document test uses a fresh in-memory
graph saver on replay to force journal reconstruction. The correction test
reopens a checkpoint between decisions to verify the invocation-wide limit.
The offline Exa CLI fixture reopens SQLite state after both successful and
failed decisions and checks provider and tool submission counts. See
`development-docs/FIXES.md#fix-0192` for the original host limitations and
`development-docs/FIXES.md#fix-0277` for the query correction coverage.

The MCP integration suite also runs a mixed four-entry CLI batch. Three Simple
processes hold one pool until Research extracts and reports using the other.
The workspace tests check corrected plans with multiple receipts and a lost
discovery reply. The November 19 live results and long-wait traces are in
`docs/temporary/investigations/2026-11-19-agent-mcp-integration.md`.

## Live concurrency qualification — 17 November 2026

The GPT-6.1 Sol + remote Haiku local-role cases completed concurrently in separate
fresh kernels: Research/cloud Simple, Research/local-role Simple and two of each.
These historical results cover the earlier one-invocation workspace. Agent
program/input keys are invocation scoped and endpoint admission is kernel local.
A separate five-process single-kernel probe
exercised bounded Cloud/Haiku admission and queueing with explicit resident capacity.
No dynamic endpoint optimization or physical local hardware was demonstrated.
See `docs/temporary/investigations/2026-11-17-general-agent-concurrency-tests.md`.

The live tests also exposed planning questions exceeding the 500-character
validator and keyword lookup missing supplied sources. Shorter test prompts and
smaller research corpora are diagnostic input changes; those application limits
remain open. The earlier fixture-only results above retain their historical scope.

## Single-kernel rerun — 18 November 2026

The three live cases above passed sequentially on one kernel with four resident
process slots, one GPT slot and two Haiku slots. A test adapter scoped graph
records and checkpoints by invocation and selected the corpus by process scope.
The test used an external adapter. The CLI now supports the same hosting pattern
for batches of independent invocations. See `development-docs/FIXES.md#fix-0207`
for the live test and `development-docs/FIXES.md#fix-0208` for the supported CLI.

Research now states its 500-character question limit and can request one corrected
plan after a settled invalid reply. A correction uses its own journaled step.
The lookup returns a matching passage when evidence occurs later in a document.
Document ranking and choice of agent/model turns remain topics for evaluation.
