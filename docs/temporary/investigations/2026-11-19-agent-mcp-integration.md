# Agent MCP integration and long-running tool calls

19 November 2026 · WSL Ubuntu 22.04 · `feature/mcp` working tree based on `85e1f30`.

**Simple and Research both completed a hosted web search on one kernel. A waiting tool process held a resident worker and zero inference tokens.** In the four-agent CLI test, Research finished a search, a local extraction and a cloud report while three other calls were still at the peer. A separate three-minute call exceeded the production deadline, retained its slot, and finished remotely two minutes after the CLI had already returned uncertainty.

## Findings and fixes

| Finding | Evidence | Action |
| --- | --- | --- |
| Research lacked external search. | The original graph always called the supplied-corpus lookup. The new hosted Research run completed all four steps and cited a URL in its own receipt. | **Implemented.** The adapter binds each query to a completed planning turn. The graph carries the receipt and its classification to local extraction and the cloud report. Simple uses its existing receipt path. |
| The workspace could accept new work after losing a discovery reply. | In the HTTP regression, discovery failed before any tool call. The broker retained a pool hold, while the workspace returned an empty blocked-run field. | **Fixed during testing.** The workspace now reads durable MCP pool holds to block the next Send. Its OS monitor also projects the pool, stage and owner. Before that second fix the monitor returned an empty hold list for the blocked run. Verified discovery evidence still owns release. |
| Head-of-line blocking wastes endpoint slots. | On a capacity-three pool, either a blocked discovery or a caller waiting for a busy session left two slots idle. A distinct session behind the head made zero tool sends before release. | **Open. Fix queue selection first.** Pick the oldest eligible ticket whose session can advance. Keep discovery ownership, one exchange per session, write conflicts and physical capacity atomic. Regression criterion: the independent session sends before either gate is released. |
| A synchronous tool has at most 60 seconds **including queue time**. | A sent read became uncertain at 60.08 s. With two 35 s reads sharing one slot, the second was sent after the first finished, then became uncertain before it received 35 s of service. | **Current contract.** For minute-scale remote work, return a durable job ID promptly and support bounded status/result reads. Define who owns outstanding jobs, what proves completion, and how to recover an interrupted submission without duplicating it. The broker's reconciliation endpoint serves a different purpose. The separate status-read experiment below tested retrieval for an existing job. |
| Waiters consume resident workers. Even a definitive tool error can leave a worker paused. | With two workers, one active read and one queued read blocked admission to an idle second pool. A matched tool error released the pool slot, but its failed Research invocation left `ga-err.research-tool-evidence-0` resident. | Size resident admission independently of endpoint capacity. For a definitively failed read, let the agent explicitly finish the failed step or preserve it for bounded recovery. Releasing unresolved work, or changing generic pause semantics, needs a separate design decision. |

The CLI and workspace now expose public search for standalone Simple and Research tasks. Supplied documents, including an explicit empty corpus, suppress automatic selection. The workspace requires an explicit public-search choice and excludes prior exchanges from this path. Writer and Supervisor have no lookup step. The coding agent keeps its existing scoped file, shell and check calls.

## Concurrent agents and real-time waits

Each CLI fixture used the installed `polyinference run-agents CONFIG MANIFEST`, one coordinator and SQLite journal, separate invocation IDs, and real loopback HTTP model and MCP peers. The model peers scripted decisions. Both inference lanes had one slot. Times below are elapsed wall time from fixture startup. The separate OS probes used individually supervised processes and sampled broker observations while the calls were outstanding.

| Scenario | Observed outcome |
| --- | --- |
| Four CLI agents, three-slot LARP pool and one-slot search pool | The last of the three slow calls reached LARP at 1.523 s. The independent search returned at 2.477 s, extraction ran at 2.512 s and reporting at 2.537 s. The first slow reply came at 13.471 s. All four agents completed. Identical replay returned the same results with no new peer or model requests. |
| Eight supervised processes, each with its own session | All eight completed at capacity one and again at capacity three. Peer peaks were exactly one and three. Both final queues and hold sets were empty. |
| Three held LARP calls plus a fourth search | The fourth supervised caller completed first. Each LARP caller showed `mcp_reply`, resident true, and zero reserved inference tokens. The pool showed three holds. |
| Discovery and busy-session queues | During first-session discovery there was one discovery hold and three queued tickets. In the busy-session case there was one tool hold and two tickets. In each case the independent pool still served a lookup. |
| Two workers, one-slot LARP pool | Both the active caller and the queued caller showed zero reserved inference tokens. Starting a third worker raised the resident-capacity error before it sent anything to the free search pool. |
| One peer working for 180 s | The slow read was sent at 1.338 s. Independent Research finished its model turns around 1.44 s. The batch exited at 61.275 s. The sent read was `uncertain / reply_unresolved`; the same-pool queued read was `failed / deadline` with `not_started`. The peer finished at 181.389 s and observed the disconnected client. One physical hold remained in the journal. |
| Independent pool after unresolved send | In a separate supervised run, the independent pool served a read before the 60.08 s timeout. A fresh read on the same independent pool after timeout returned `denied / reconciliation_required`. The peer received zero additional sends. |
| Three sequential 42 s evidence lookups in Research | The peer finished the three requests at 43.300, 85.382 and 127.452 s. Research completed its report and the batch exited successfully at 127.644 s. A companion Simple agent answered at 1.301 s. This measured workflow progress across separately admitted calls. |

## A three-minute job with short status reads

A synthetic backend owned a pre-existing job, ID 7149, and ran it for
180.09 s. Two normal Simple CLI invocations queried a read-only MCP alias
with that ID. The first returned pending at 2.378 s and exited. The second
returned ready at 182.179 s. The initial journal showed three released
step processes, zero endpoint holds and zero outstanding inference
reservations while the provider continued working. The later journal also
ended with all three processes released. Exactly two status reads reached
the peer.

This demonstrates how a user can retrieve a long-running result across
invocations. The fixture started the job externally and the harness
launched the follow-up. Agent-initiated job creation, automatic wake-up,
remote job accounting and cancellation still need their own contract.

## Unusual replies, restart and provenance

| Test | Observation |
| --- | --- |
| Progress notifications before a result | A real HTTP peer streamed three SSE progress notifications and then one matching result. Research extracted and reported after the result. |
| Tool reports a quota error | A matched `isError` failed Research with `remote_tool_error` and confirmed termination. There was no successful empty observation. The independent Simple entry completed. The batch exited with status 1. |
| Peer returns the wrong JSON-RPC ID | One read reached the peer. Research returned uncertainty and the journal retained one pool hold. |
| Actual coordinator termination after send | Killed the disposable CLI coordinator 21 ms after the slow read reached the peer. Restarting the identical manifest returned the original uncertain operation, kept one slot held, and prevented the companion's next model dispatch. The peer completed at 12.978 s. It saw one slow submission across both launches. |
| Higher-classified result from a public query | A project-only model policy stopped Research before local extraction. A restricted-authorized run delivered a restricted final artifact and replayed without new model turns. A corrected two-question plan also produced two distinct, paired external-tool receipts in the cloud report. |
| Protocol and lifecycle regressions | Ran the pinned Everything Echo peer over stdio and HTTP, plus tests for discovery loss, schema drift, malformed search results, cancellation before and after send, invocation isolation, immutable replay and synthetic external-write reconciliation. No real external write was submitted. |

## Hosted and browser evidence

The hosted CLI batch used the standard GPT‑6.1 Sol subscription for cloud work, the remote Haiku stand-in for local extraction, and anonymous Exa. Simple and Research each made one successful search. Both answers cited the official PEP 618 URL, which ranked first in each retained excerpt. Simple answered that `strict` defaults to false. Research reported the `ValueError` for unequal lengths during iteration. The journal contains seven completed step processes, two search receipts and no final Exa hold. This sample used one public topic.

Headless Chromium submitted Research from the chat composer using **Allow public web search via Exa**, with scripted models and an Exa-shaped fixture response. It displayed the cited result. Including a previous exchange hid the public-search option, and the composer fit a 390 px viewport. A second Chromium run dropped the discovery reply and showed both the disabled Send and the retained Exa discovery hold in OS Monitoring. Concurrency was exercised through the batch CLI. The workspace still admits one invocation at a time.

## Reading and reproducing the evidence

The local run bundle is `testing/mcp-agent-qual-1119/` in the tested checkout. It is ignored by Git. The observations and operation prefixes below identify the original runs even when sharing only this note. Each CLI fixture directory contains the manifest, effective config, wire timestamps, CLI output and `state/records.sqlite`. Operation prefixes are scoped to their own journals.

| Directory or file | Evidence |
| --- | --- |
| `live/` | Hosted answers, excerpts and calls. Simple `cd60a90b1eab`, Research `9518258b1b45`. |
| `job-status-5j1gi5v3/` | Monotonic backend and model trace plus separate pending and ready CLI journals for externally started job 7149. |
| `mcp-cli-pfvwcne7/`, `probe.log` | Four-agent timings and replay, plus all seven supervised pool/admission probes. |
| `mcp-cli-fm2u3obe/`, `mcp-cli-l0uvaohv/`, `mcp-cli-8v_rqrgg/` | Three-minute read `dc687de9fffc`, unsent waiter `ca403a5dbfb3`, queued 35 s read `fe98236e58e3`, and the successful three-stage workflow. |
| `mcp-cli-gs44hytt/`, `mcp-cli-_t75pz36/`, `mcp-cli-l0ttg7sr/`, `mcp-cli-_l2c4unq/` | Progress, matched error, mismatched ID and coordinator kill. Crash operation `4d4d4cca9c78`. |

To repeat the focused checks from the checkout, activate the MCP test environment and put the locked Everything fixture's Node 24 on PATH, as described in `docs/modules/mcp.md`.

```bash
POLYINFERENCE_MCP_FIXTURE_REQUIRED=1 python -m pytest -q \
  tests/test_mcp_transport.py tests/test_mcp_everything.py tests/test_builtin_web_search.py \
  tests/test_general_agents.py tests/test_ui_workspace.py
```

The checked-in `test_cli_research_reports_while_simple_agents_hold_other_pool`
uses event gates to repeat the four-agent test without sleeping for 12 seconds.
It requires all three Simple calls to still be outstanding at both Research
extraction and reporting. The long wall-clock probes remain manual.

The local `cli_probe.py` accepts `short`, `long`, `queue`, `stages`, `progress`, `error`, `wrongid` and `crash`. Each mode creates fresh state. `PYTHONPATH=tests:src .venv-mcp/bin/python testing/mcp-agent-qual-1119/probe.py` repeats the lower-level admission measurements. For a hosted run, use fresh state and explicitly public tasks in `run-agents`. Preserve the original journal for any unresolved operation.

The tested source SHA-256 prefixes are `521469c030ea` for the graphs, `d937bcaedeaf` for the V1 agent adapter, `7884f9adc214` for the MCP broker, `f5f5dad5bbd9` for its transport and `4b18dd42e2ad` for the final workspace backend. The earlier workspace run used `bfc124ad9332` before the monitor display fix. These identify working-tree changes beyond the base commit. The timings establish OS reservation and admission behavior on one kernel. Physical GPU occupancy, fleet-wide capacity, production throughput, and crash windows around external writes remain unmeasured.

## Verification and outstanding diagnostic

The final combined run passed **140 tests**, including 26 documentation tests.
The base environment without the optional MCP SDK passed its separate startup
test. The retained `verification.log` also contains an asyncio diagnostic
from a native Codex interruption: `_await_agent_job` raised `UnknownExecution`
with no task retrieving its exception. The five targeted native-timeout tests
passed separately without that diagnostic, including under asyncio debug.
The exact triggering test and impact beyond logging remain unverified. Trace
the cancellation path and who awaits its terminal task before changing it.
The hosted batch completed both entries.

Documentation generation and validation covered 440 files, 216 notes and 215
parent links. The Obsidian preset covered 10 groups. Exported settings,
changed Python lint, workspace JavaScript syntax and tracked whitespace
were checked. The full repository test suite was outside this targeted run.
