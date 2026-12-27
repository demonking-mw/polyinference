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
Simple offers document lookup only for a nonempty corpus without a selected external tool. The corpus is limited to 64 documents
and 128 KB. Each query returns at most three excerpts of 2,000 characters, chosen
to cover query terms within each selected document.

## Long answers and Simple recovery

Direct and scheduled Simple use the same graph. An ordinary decision uses
one JSON field. A `lookup` asks for a new query of at most 500 characters. A
`chunk` supplies a complete section of a long answer. A `final` supplies the
answer or its last section, including a clarification question if needed.
After the first section, Simple stops offering tools. The next turn gets
the original task, retained observation and up to 2,000 trailing characters
of accepted sections as data. Sections join without inserted separators so
code indentation and line breaks can cross a turn boundary. For a configured
reply limit of 2,048 tokens or less the agent gives an early section target
in the prompt. Managed selection uses the smallest declared bound among
the permitted bindings and step limits so a priority change cannot rewrite
an in-progress section. For multiline inputs longer than the target, Simple
also suggests a line boundary when the limit is 257–2,048 tokens. It asks
for the first section, then only new lines on later turns. This guidance
never cuts an answer or changes how the parts join. The OS enforces
the actual token ceiling. See `docs/guides/configuration.md` for local
providers that also support a reasoning budget.

For prose, start with a clear target such as “Write 300–380 words” or
“Draft 200 words”. At 257–2,048 output tokens, an ordinary Simple writing
request can use a word target in place of the source-code character hint.
The target applies across sections. A later turn sees the approximate
whitespace-separated count of all saved text and, when short, how many
words remain. Counts can include headings and partial words. This does
not certify length, add filler or grant extra turns.

When the task includes documents, the first decision offers lookup before
reply sizing. Word the query using terms in the document. The next turn
receives the matching text as evidence. The number of matches for each
consumed lookup appears in status on completion. Even a successful match
can lead to an incorrect answer. Check the result against the original.

For a small correction to a long inline file, Simple can ask the model for
one replacement range. Ask for the full corrected file and put the source
last, in a single fenced block or after a heading such as `Original file:`.
An unlabeled paste must be a single block after a blank line. Explicitly
ask to return the whole document and keep everything else unchanged.
For example, ask to fix the weekday in the third line and return the full
text. This optimization recognizes English revision requests with an
explicit whole-file or whole-text instruction. It applies to 2–300 numbered
lines of input longer in characters than a 257–2,048 token planning limit.
Search, document lookups, prior exchanges and appended batch results are
excluded. Other tasks keep the ordinary answer and section protocol.

The agent numbers the original and puts the user's request after the
source. It asks the model to compare surrounding lines when text repeats.
An `edit` string gives an inclusive line range on its first line and the
replacement below it. Simple joins the new lines to the original unchanged
lines and returns the assembled **answer**. It never opens, changes or runs
a file. A malformed range or unchanged edit can use the existing correction
turn. This checks the shape of the edit. Review the chosen lines and the
answer for meaning. A single edit cannot represent several disjoint ranges
without repeating the intervening lines.

The usual limit is four model decisions, including any lookups, continuations
and one correction of an invalid or repeated decision. ChatGPT Search uses
two decisions with at most one lookup. Only `final` can end the last turn.
Simple rejects duplicate fields and repeated queries after case and whitespace
normalization. At a section boundary it also checks for a substantial exact
replay of the saved ending. If the preceding 512 characters contain six
distinct nonempty lines and recur in the first 1,024 characters, it requests
a correction within the existing turn budget. The same applies when the
whole continuation matches the saved ending and has at least 160 characters
and 16 distinct words. That comparison also recognizes double-escaped line
breaks. It never removes lines or unescapes the delivered text on its own.
Intentionally repeated passages can trigger this check. It never
treats a partial provider reply as a section or action.
If a settled object stops just after a closing quote, a JSON correction
can identify the missing closing brace. Simple never supplies a missing
delimiter to accept a malformed result.

One narrow writing correction can ask for a fresh, complete answer between
standalone `BEGIN ANSWER` and `END ANSWER` lines. This applies to explicit
numeric word targets without tools, documents, edits or saved sections.
When a reply limit is known, it must allow at least three tokens per word
at the upper end of the request. Both markers must be present exactly once.
An ordinary one-field `final` is also valid on this turn. Neither a partial
reply, a tool request nor a new section can finish this correction.
The model remains responsible for correctness across sections.

A confirmed cutoff can trigger a smaller, separately charged OS attempt
within the existing allowance. A failed first attempt can lead to a successful
lookup decision. The adapter verifies the effective producer, delivered query
and input labels before Search. Each new decision still needs available time,
budget and an authorized destination. Exhausting the cutoff attempts ends the
request with an output-limit message. No partial result artifact is published.
If this happens, request a smaller section in a new task. An uncertain effect
still requires inspection. No retry reopens an incompatible source pin.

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

Use a fresh state directory for a different manifest or configuration.
The default scheduler accepts up to 256 entries including places reserved
for additions. `max_workers` bounds active steps. Only direct execution
requires as many workers as entries. All entries share the configured
kernel budget and endpoint slots. An invocation owns its checkpoint, processes,
effect identities, result and corpus grant. Results arrive as an array with one
entry per invocation; CLI exit status is nonzero if any invocation fails.
An identical completed batch can be read from its saved state without submitting
new inference. A paused or uncertain effect needs operator inspection.
`--sim-haiku` uses remote Haiku with the same placement rules as the workspace.
The browser workspace also hosts independent chat invocations on one kernel.
Its coordinator accepts additional invocations while the kernel is open and
serializes active turns of each chat. Independent work can pass a future
turn. CLI batches have immutable initial inputs and optional live additions
via `--allow-add`. See `docs/modules/scheduler.md` for previews, controls,
deadlines, model brackets, workflow branches and compatible recovery.

Managed execution wraps the same prompts and OS requests with a separately
pinned graph. Simple checkpoints every decision and lookup in both modes.
Managed Research checkpoints each lookup and extraction separately.
Supervisor and Writer reuse their original graph builders.
The managed saver checks input digests, original grants, physical attempt
lineage and verified artifacts before committing a continuation. A direct
program's historical source identity remains valid for its original launcher.
When the original lookup role is excluded by policy, managed Simple can
register a lookup with an approved general route. A Research batch can
use a qualified extraction role. The OS still verifies the principal and
data policy. These aliases grant no additional model or tool authority.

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

`tests/test_general_agents.py` runs all four pure graphs with scripted replies
and all four through the real OS journal and process boundary. Some tests
substitute an in-memory LangGraph saver to force OS receipt replay.
The file-backed cases in `tests/scheduler/test_graphs.py` cover both adapters,
including a cutoff followed by a service error, successful code assembly,
deduplicated Search, budget exhaustion and a managed checkpoint interruption.
These are shape and boundary checks, not model-quality evaluations. No local
inference or live cloud call was made. See `development-docs/FIXES.md#fix-0192`
for exact results and host limits.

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
