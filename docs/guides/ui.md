# Use the UI

## General-agent workspace

Run `./scripts/launch-v2.sh` for the bundled Haiku stand-in and Codex Cloud
configuration. See `docs/guides/launching.md` for setup and overrides.

Start with `examples/general-agents.v1.json`. Its Cloud binding uses
`gpt-6.1-sol` through Codex app-server. Sign in with ChatGPT in the
environment running PolyInference. Configure and start your local endpoint
separately, or use the Haiku stand-in below. Open the reported loopback
address in your browser.

```bash
polyinference workspace /path/to/your-general-agents.json --port 8766
```

Add `--sim-haiku` to use remote Haiku in the local model role. This requires
`ANTHROPIC_API_KEY` and a data policy that permits the cloud destination
through the local binding. Mixed agents still use the separately configured
cloud binding for their cloud role. The picker labels the stand-in as cloud
inference. It has two inference slots, each with a 96,000-token input allowance
and a 32,000-token output ceiling, including thinking. Workspace startup
opens its journal and restores accepted work under the original pins.

### Pick a model

Open the model name beside the agent. The menu groups choices by binding
and provider. With more than five choices, type part of a name or provider
and select a result. Each agent remembers its role selections in this tab.
The bundled Cloud default is `gpt-6.1-sol` through the Codex subscription.
See `docs/guides/cloud-codex-default.md`.

The server requests fresh lists on every workspace launch. A notice marks
providers that could not return a usable list. The configured default stays
available if the binding is enabled. If a saved choice disappears, select
another before sending. Accepted and queued requests keep their selections.
Provider listings may include models with different prices, limits or
capabilities. Agent Monitoring shows the selected model separately from
the provider's reported revision.

### Send a request

Choose the agent and open the model button to check its inference destination.
Simple uses one compatible model. Supervisor, Research and Writer use local
and cloud roles. Press **Enter** to submit or **Shift+Enter** for a new line.
Open **••• Options** or select the context label below the message to change
what goes with the next prompt.

- **Include previous exchange** pins only the preceding turn. If it is still
  waiting or running, the server waits for that exact reply. A missing reply
  can fail dependent work. If the last exchange is unavailable, restate the
  facts you need. Prompt and context together must fit in 12,000 characters.
  The counter includes the preceding answer once it is available.
- **Allow public web search** permits public queries on standalone Simple
  and Research prompts when configured. The V2 launcher defaults to ChatGPT
  Search MCP. Direct launches default to Exa. Selecting search turns off
  previous context and vice versa. Files pause search. Check the mode below
  the message before sending again, since search can resume without files.
- **Workspace** appears for adapters with a workspace input. **Scheduling**
  is unavailable. A message about a reminder does not create a scheduled job.

Settings carry over between prompts in a chat. A new chat reuses agent and
model choices with search and context off and no inherited documents or
workspace selection. This browser tab remembers drafts, attachments and the
selected chat for the current workspace across reloads when session storage
is available. Keep the tab open if you see a storage warning.

### Include files

Drop files, images or folders onto the conversation, use **Attach**, paste
an image into the message or choose **••• Options → Attach folder**. Check
the names and previews before sending. Select **×** to remove one item or
**Clear all** to start over. Adding a matching path replaces that attachment.
Folder paths are relative, up to 128 characters. Hidden items and
`node_modules` are skipped.

Attach up to 64 documents and 128,000 bytes in total after conversion. Use
UTF-8 text or supported raster images up to 20 MB each. The browser converts
each image to a text document with dimensions, sampled colors, a brightness
map and an encoded JPEG preview. The agent can look up excerpts. This
does not provide native vision or OCR. Files may reach the selected model.
A rejected selection leaves earlier attachments intact. Clear or reselect
the files before sending.

### Follow work and investigate failures

Work in another chat while a request runs. Filter the sidebar by title.
The ring follows the running agent and the call count covers confirmed model
and outbound MCP calls for the current prompt. **Queue** adds a follow-up.
**Steer** appears only for eligible inputs. The host retains accepted work
after navigation or browser closure. **Confirm send** checks an uncertain
receipt in the original workspace without sending a second request.

- **View processes** opens the matching request in **Agent Monitoring**.
  Check the outcome first. All recorded operations can succeed while the
  request fails. Expand **Request details and context** to review the prompt,
  previous exchange, bindings and identifiers. Open **Execution timeline**
  or select a process to inspect attempts and recorded errors.
- **OS Monitoring** shows workspace health and capacity. Use **Inspect
  latest issue** or expand **Recent requests** to jump to a specific request.
  Expand counts, reservations, waiters, token reports and hold references
  as needed. Unavailable journals and missing usage reports limit the totals.
- Use **Back to chat** and **Edit and retry** on a failed request. Finish
  your current draft first. Review the restored text and current settings,
  reattach files and supply any missing facts before submitting.

Press Ctrl+C once to stop taking work and let active turns finish within
their original deadlines. Waiting turns stay queued with the same deadlines.
Pressing Ctrl+C again forces cancellation and can leave a hold across chats.
For interrupted inference, open **OS Monitoring → Resource holds** and follow
the offline procedure in `docs/guides/recovery.md`.

An unresolved operation keeps its observed holds and can defer dispatch
while the queue continues to accept inputs within its bound. For a shared
ChatGPT Search hold, use the recovery command shown in OS Monitoring after
stopping the workspace host. See `docs/guides/chatgpt-search-mcp-setup.md`.

## Coding console

| Control or display | Behavior |
| --- | --- |
| Start run | Shows startup progress and selects the new run immediately. Rejected starts receive a run ID and startup process ID, remain selected as failed runs, and retain their error across polling. |
| Inference mode (only with --sim-inference) | Choose normal, normal and buggy, or slow and buggy before Start. Set shared TPS, batch, bug rate and optional seed; inspect synthetic progress separately from actual provider costs. Simulation guide (`docs/guides/sim-inference.md`). |
| Endpoint testing | Choose configured, small-cloud, local-inference or buffered timings for the local lane; click Test endpoint / warm up for one bounded query. No call on page open. Policy and limits (`docs/guides/endpoint-testing.md`). |
| Run selector | Reopen saved runs, including failed or interrupted runs. |
| Process/node list | Inspect the recorded execution order and individual node details. |
| Resume | Select a paused/interrupted run, optionally type instructions beside Resume, then click once. Recovery and process selection happen internally. Resuming shows preparation; Running shows activation. The advanced process drawer remains available for inspection. |
| Blue model node | Read the model's prompt and response. |
| Other nodes | Inspect state transitions, inputs, outputs and recorded operations. |
| Steering | Send new instructions while the selected run is active. |
| OS | Kernel health, active/finished processes, inference capacity, exclusive resources, private workspaces, outstanding operations and recovery diagnostics. Detailed budgets, reservation history and kernel trace expand on demand. |
| Memory / context | Select an OS process or model operation. Inspect original and effective prepared input, individual retry attempts, ordered parts, opaque memory references, preparation receipts and summary provenance. Full artifact text loads on demand. |
| Agents (default) | Current workflow/plan, searchable task queue and full history, separate execution/verdict/senior review, shared notes/hazards, and project acceptance/output. Select a task or senior query to inspect evidence and phase-grouped execution nodes. |
| Inspect records | Open the shared inspector drawer to search every retained durable record, including schedule contracts, grants and workspace manifests. Artifact links open the retained text. |
| Save run · JSON | Download the selected run's full diagnostic snapshot, including records/revisions, retained events, checkpoints and exact artifact bytes. |
| Open snapshot | Inspect a saved version 2 JSON snapshot without live polling or provider requests; use Live runs to reconnect. |
| Costs | View provider estimates for the run and totals across saved runs. |

Failed starts retain inputs, error type and startup process in Save and rolling
history, even when no agent nodes ran.

Admission is FIFO within ordinary/finishing lanes and alternates when both wait.
Declared process priorities do not replace that policy. Critical sections show
verification/shell owners and waiters. Activity entries sharing a journal sequence
committed atomically. **Older transactions** opens retained historical values;
the record explorer shows current values.

Queue/hold timing is recorded for new requests; older telemetry may be absent.
The journal retains up to 10,000 transactions and reports pruning. Save captures
records/events together, then checkpoints/artifacts separately: a running workload
can advance during capture. Binary artifacts use base64; integrity/read errors are
listed. Private Git objects are absent. See snapshot limits (`docs/guides/archives.md`).

Memory / context defaults to the newest outstanding caller invocation, otherwise
its latest retained outcome; compaction helpers stay separate. An operation opens
that exact attempt. Refresh preserves selection; the selector exposes other work.
Prepared input is labelled only when its embedded receipt matches; otherwise the
drawer explicitly shows original input. Byte bounds do not prove submission or
provider token usage. This view omits hidden reasoning, KV state and some adapter
framing. Node prompts label prepared/original origin and separate native transport
observations. Saved JSON uses retained records/artifacts entirely offline.

Steering closes new task starts. Started workers, including gate/model-slot waiters,
finish their assignment before senior review consumes the update. Received/pending
instructions remain visible; this does not immediately interrupt a worker.

**Resuming** means accepted intent and preparation; it does not prove remote
termination. Drafts/request identity survive lost acknowledgements and restart;
duplicate submission does not create a second run. Saved authority, config, source,
budgets and deadlines persist. New-launch settings do not alter resumed runs.
Unsupported provider recovery or incompatible program pins produce a plain error.
See recovery and compatibility (`docs/guides/recovery.md`) and explicit retries (`docs/guides/retrying.md`).
Snapshots are read-only; external --state needs saved config.json or matching
--config. Restart after Python updates and use the HTTP URL (default
http://127.0.0.1:8765); opening ui.html through file:// has no API.

Development allocation targets **10% senior / 90% junior by task count** over the
run. Setup, sprint planning and management calls do not count toward that split.
Rounding matters for small runs; it does not promise 10% of tokens, calls, elapsed
time or money. Exports include actual started-task allocation separately.

Cost reporting is approximate. Codex shows an **API-equivalent estimate**, not
an amount charged to your subscription or its remaining allowance. Missing usage
or unknown prices produce an incomplete estimate, marked with `+`; expand
**About cost estimates** for the explanation. The export retains rate dates and
source links. A zero Haiku count can be valid if no Haiku request has started;
check the endpoint bindings and recorded model operations before assuming a bug.
