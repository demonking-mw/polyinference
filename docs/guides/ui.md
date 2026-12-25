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

The Cloud option shows **GPT‑6.1 Sol · Cloud (Codex subscription)** in the
standard configuration. The native app-server checks for a ChatGPT login
before submitting each turn. See `docs/guides/cloud-codex-default.md`.

- **Chat** has agent, model, and scheduling controls in the composer. Simple uses
  either a compatible local or cloud model. Supervisor, Research, and Writer
  each show a field for their local and cloud roles. The composer previews
  permitted destinations for prompts and excerpts. For a standalone public message in Simple or
  Research, select **Allow public web search** to let the configured provider
  handle search queries. The v2 launcher defaults to ChatGPT Search MCP.
  Direct workspace launches use Exa automatically unless a provider is selected.
  Search and previous-exchange options live under **More options (+)**.
  Attaching documents or including a previous exchange selects the private
  corpus path. An operator can disable the public option in the configuration.
- **OS Monitoring** shows the whole workspace without selecting an invocation.
  It shows current capacity and live reservations and waiters, retained holds,
  the MCP pool and owner for retained tool or discovery exchanges,
  process and operation totals, and provider-reported tokens across retained
  records. Managed requests show configured quotas in **Scheduled work**.
  Work elsewhere may use the same limits without reporting it here.
- **Agent Monitoring** shows sortable process rows and recorded model
  attempts. **View processes** under a reply opens that invocation directly.

Send in one chat, then open or select another chat to send again while the first
is running. The sidebar ring uses the running agent's color. The number counts
confirmed inference and outbound MCP requests for that prompt. It resets for
the next prompt when that turn becomes current.

An idle chat offers **Send**. In a busy chat, **Queue** creates another turn.
Use **Separate chat** to open an independent draft while the current chat
is busy. The first draft stays in its chat. **Steer this request** is available
on adapters that can consume a correction. If the original turn finishes too
soon, restore the unapplied text as a draft. Confirm a change to Queue before
paying for another turn. **Workspace** appears for agents with a workspace input.
Choosing a workspace clears public search in a scheduled workspace. For a
standalone public query, choose an agent that needs no workspace, clear the
attachment and previous-exchange options, and enable public search again.

### Prioritize and schedule work

1. Pick an agent. Leave its model on **Auto** to consider compatible providers
   or pin a specific destination. The picker distinguishes subscriptions
   from metered routes, even for the same model. Auto can use metered
   service where authorized. Open **+ → Preview request** to inspect
   possible routes without sending the task. Preview checks configuration.
   Full input, account, credential and live capacity checks happen at dispatch.
2. Choose **Priority**. Auto starts at Mid and adjusts as the agent works.
   In chat, **Auto → Low** means the selection is still Auto and its current
   service level is Low. Low, Mid and High are asynchronous. Pick **Top** for a synchronous request.
   You can press **↑ Top** in the chat header immediately after Send to promote
   outstanding turns. If the message is still being sent, **Top pending**
   applies to that chat once Send is confirmed. Use **Confirm send** in
   the same tab if the receipt was lost. A rejected message does not promote
   the next draft. With no outstanding turns, Top sets the next draft to Top.
   Earlier Top requests get first access to a contested resource. An active
   generation finishes its current step before yielding. A future start, a
   pause, a required reply or a budget limit still applies.
3. For later work open **Schedule**. Check the displayed time zone, set
   **Earliest start** and optionally **Desired finish**. If you need an answer
   by 09:00, let work start earlier and choose a finish target with enough
   time to review the reply. A target is a planning estimate. For repeating
   work choose the interval and total count,
   including the first occurrence. **Custom interval** accepts 1–24 hours or
   1–1,440 minutes between planned starts. For three eight-hour shifts choose
   8 hours and 3 occurrences. During a clock change, Daily keeps the local
   time while a 24-hour interval keeps the elapsed time. **Preview** shows
   which occurrence the time limits cover, the next start, and the last
   planned start when it differs from the next.
   Each occurrence reuses the accepted input
   and attachments. Check the filenames in **Schedule** or **Preview**.
   The copies you send stay fixed even when you change a file on disk or
   update another chat. To replace them, cancel the old request including
   any remaining repeats, attach the new files and submit again. **Cancel**
   affects only the selected occurrence. **Cancel series** also withdraws
   its future repeats. The chat records which action took effect.
   Select **Apply to draft**. Verify the start and desired finish beside
   the message before you press **Send** or **Queue**. A desired finish can
   also stand alone for work that may start immediately. The pending reply
   shows the target while the request is open.
4. Under **Hard limits**, **Stop new sends** still allows an earlier reply to
   arrive. **Hard expiry** closes the objective. Neither control recalls a
   request already sent. Preview shows the earlier of the chosen expiry and
   the workspace time limit from activation. Enforce an external action
   deadline at its destination.
5. Check the chat or **OS Monitoring → Scheduled work**. Open a request for
   its position, next event, time estimates, quota windows, route choices,
   usage and holds. **Next check** in the chat is a chance to reconsider
   the route. Earlier requests may still need the same allowance. Open a
   model route to see when the scheduler checked it. A rolling window can
   regain allowance one charge at a time. Fixed and monthly windows reset
   at a boundary. Availability excludes protected quota. A reset cannot
   free a slot still occupied by an active call. The estimated start and
   finish cover one step. A reply may need several calls and lookups.
   **Still running · finish time unknown** means the step is active without
   a reliable estimate. This can happen when it takes longer than expected.
   Paused schedules retain the original start. Completed rows show
   when work finished. Open the row for the submission time.
   **Outstanding only** hides finished requests. **Show chat
   titles** reveals sidebar titles, which can contain prompt text, in this
   tab. Use **Filter scheduled work** to match a request ID, agent, status,
   priority or a visible chat title. Hiding titles clears this filter. Use
   the page buttons for more than 75 matches. **Reported tokens** are counts
   from the provider. **Reserved tokens** cover pending calls. Completed calls
   without a count show a separate estimate.
   Agent Monitoring follows one invocation. When you return to either monitor,
   scheduler controls reappear after the host supplies a fresh snapshot.
   **Step wait** excludes time
   before the next step is ready, including waits for a previous answer.
   **Previous reply wait** shows how long that answer was pending after
   this turn became due. For a follow-up that waited, the completed reply
   also shows how long it took after the earlier answer arrived.
   **Time to model receipts** adds the time from each recorded handoff to
   its result. This can include recovery time. Calls can overlap. Unresolved
   handoffs show their earliest start separately. The wait for a reply can
   overlap a pause. For unsent work these
   waits stop when the request window closes. **Age** includes downtime
   until the host discovers that the request has expired.
   **Document matches by lookup** shows how many excerpts each local read
   returned for a finished Simple or Research turn. A successful lookup can
   return zero matches. Check that the request uses words from the text.
   **Since scheduled start** measures time from the
   occurrence’s start through completion or now, including downtime. A dash
   means there is no reliable estimate. Successful
   model attempts alone do not establish task success.

Use **Pause** or **Cancel** on an outstanding turn. A request in progress
can take until its next safe checkpoint to stop. Use **Resume** to continue
within the original deadline. Cancelling one occurrence leaves later ones in
place. Cancel the series to stop future occurrences. If the host skipped
a missed occurrence, check the new occurrence number before retrying an old
control. **Edit queued request** is available before the input has been
claimed or referenced by a follow-up. A corrected repeat carries that text
to its future occurrences.
To follow up before the next repeat, open **+** and choose **Use reply from
occurrence** with the displayed number. If execution has already claimed
the request you want to edit, review the correction
and explicitly send a follow-up if needed. Edits and ordinary unsent drafts
stay in the tab's memory. Save them before closing the tab.

Accepted work survives browser closure. **Confirm send** resolves an uncertain
acknowledgement on the original workspace without sending a replacement.
Leave the workspace server running for on-time execution. For a host without
a browser or web listener use `python -m polyinference.scheduler CONFIG`
with the same launch options after stopping the web server. Add `--once`
to drain currently due work. Only one host may own a workspace at a time.
On startup either host checks overdue work and coalesces missed repeats into
the latest due occurrence. A closed request window still applies. A restart
of the application keeps an activated turn’s elapsed time. After a machine
reboot an active turn may expire if the original clock can no longer be
verified. Future starts still use the saved schedule.

Attach up to 64 UTF-8 text files totaling at most 128 KB. **Include previous
exchange** pins the preceding turn, even when it is still queued or running.
While disconnected, you can edit a linked draft. Sending it waits for the
workspace to reconnect and verify the selected reply. If the selection changed,
use **More options** to clear it or choose the updated exchange.
If that turn starts later, the action changes to **Queue** and your draft
defaults to the same start. It will run once. Use **Scheduled** to change
the start, set limits or choose a repeat. Clearing the start begins the
runtime allowance when you queue the message, even while it waits.
Without a link, you can still send a separate request right away.
The pending message in Chat shows the linked reply, including its occurrence
number for a repeat. **OS Monitoring → Scheduled work** shows the linked
request ID. The server waits for that exact reply and supplies the preceding
message and answer. Reattach any files you still need. Earlier attachments and
older turns stay out of the new request. A missing reply fails the dependent
turn and ends any repeats that need that reply. If the selected occurrence
was skipped, review the new number and select it again before sending.
If the follow-up already failed, wait for the replacement answer. In that chat,
enter a new message and choose **More options → Use reply from occurrence**
with the new number. This leaves the original failure in the transcript.
Prompts and included context share the 12,000-character task bound.

In direct debug mode, chats with unfinished managed work remain readable.
The composer explains why sending is unavailable. Choose **New chat** for
an independent request or reopen with scheduling to continue the old work.
For a completed managed reply, clear **Include previous exchange** to start
an independent turn or reopen with scheduling to include that reply.

Press Ctrl+C once to stop taking work and let active turns finish within
their original deadlines. Waiting turns stay queued with the same deadlines.
Pressing Ctrl+C again forces cancellation and can leave a hold across chats.
For interrupted inference, open **OS Monitoring → Resource holds** and follow
the offline procedure in `docs/guides/recovery.md`.

An unresolved operation keeps its observed holds and can defer dispatch
while the queue continues to accept inputs within its bound. For a shared
ChatGPT Search hold, use the recovery command shown in OS Monitoring after
stopping the workspace host. If the original pending lookup is verified,
a managed chat can continue from its saved result within the original time
limits. An unverified operation stays on hold. See
`docs/guides/chatgpt-search-mcp-setup.md`.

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
