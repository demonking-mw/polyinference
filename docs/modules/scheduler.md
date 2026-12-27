# Scheduler, routing and recovery

The standard workspace and `run-agents` launch one coordinator over one state directory. Both use the same step scheduler. The coding console and direct SDK still work independently. See `docs/guides/ui.md` for chat controls and `docs/guides/cli.md` for command syntax.

## Choose a host

* `polyinference workspace CONFIG` keeps running when tabs close. For a server without a web listener, stop the workspace and run `python -m polyinference.scheduler CONFIG` against the same files and flags. Add `--once` to drain current work and exit. Either host checks for overdue work on startup. No service is installed. In the background runner, SIGTERM or the first Ctrl+C starts a graceful shutdown. A further Ctrl+C requests cancellation once. An interrupted remote call can still need reconciliation.
* `polyinference run-agents CONFIG MANIFEST --preview` validates and lists candidate routes without sending prompts, enrolling users, discovering tools or opening the kernel. Omit `--preview` to run. Each managed batch needs its own private directory. Keep the original config, program versions, launch flags, submission order and state to reopen.
* For debugging, stop the host and set `POLYINFERENCE_SCHEDULER=off` for the new process. Unset it to restore the default. Use a plain runtime config and fresh state to compare direct execution. No migration or deletion is required. Missing scheduler code also selects direct mode. The direct path cannot operate managed batches, start managed chat turns or include a managed reply in a new request. Reopen with scheduling to reuse that answer. This preserves its data and destination restrictions. The explicit `open_managed_batch` API also rejects a disabled launch before acquiring the journal. A direct config cannot silently discard scheduler-only account restrictions or substitute different endpoints. Older batches keep their direct launcher. Managed startup imports compatible outstanding direct chats with their original authority.

With a plain configuration, reopening the same workspace in direct mode also allows an independent chat while a managed request remains queued. The composer explains why the earlier conversation needs the scheduler and preserves the draft while switching chats. Confirm an outstanding receipt before attempting a new submission. Reload the browser after a host mode change.

Each journal has one writer. Use one coordinator for demand sharing physical capacity. Independent coordinators on the same machine under the same OS user can share a fixed account budget as described below. Separate directories cannot discover shared credentials, other machines or an external consumer. A path, role or display name cannot attest a physical device.

The one-shot host waits through known quota and cooldown timers for work that is already due. If the remaining work needs a fresh account observation or offline reconciliation, it reports the wait on standard error, preserves the queue and releases the workspace. It first drains active processes, including readers waiting for a worker, and keeps independent eligible work running. Refresh the observation or resolve the hold with verified evidence and reopen under the original cutoff. A continuous host stays available for updates.

A fixed CLI batch also returns if all active objectives are waiting on account evidence or offline reconciliation. It prints the queued rows with their blockers and exits with status 1. Use the original manifest and state after resolving the blocker. It still waits for scheduled starts, known cooldowns and operator-paused tasks. A batch opened for live additions and the SDK's default `batch.wait()` stay open for intervention. Use `await batch.wait(until_blocked=True)` for the same early return in a trusted host.

## Submit a batch

This manifest uses synthetic input, local placement, an explicit limit and a prerequisite. Use a config with the local binding available. The second invocation receives the first accepted answer as data. Both require their own acceptance by the caller.

A batch dependency passes the named result only. The second program does
not inherit the first prompt, attachments, tool access or hidden context.
Carry any required assumptions into the result or supply them again in
the next task. For example, a driver count by zone alone cannot determine
how many drivers to move when six deliveries change zones. Include the
capacity per driver in the next request.

```json
[
  {
    "id": "brief", "agent_id": "desk", "design": "simple", "binding": "local",
    "task": "Name the delayed item.", "documents": {"status.txt": "Amber delayed. Birch on time."},
    "preferences": {"priority": "low"}, "budget": {"max_calls": 3, "allow_metered": false}
  },
  {
    "id": "update", "agent_id": "desk", "design": "simple", "binding": "local",
    "task": "Write the prerequisite's delayed item name only.",
    "depends_on": ["brief"], "dependency_revisions": {"brief": 1},
    "preferences": {"priority": "high"}
  }
]
```

Use 1–256 rows including `--allow-add N` capacity. Each row is at most 1 MiB before tighter program limits. `--add-to BATCH_ID` takes a one-row array while the coordinator is still accepting work. Read the launch receipt on stderr. A repeated identity with changed input cannot replace an accepted receipt. A rejected row is reported separately. A dependency must complete at its required revision. A failed or cancelled prerequisite blocks its dependents. Preview, submission and protected-quota estimates follow known classifications through the dependency graph. A stricter preflight can reject a newly submitted route that a previous version accepted. Older accepted rows remain inspectable on an exact reopen and require a currently authorized route before any fresh send. A dependent invocation uses its own objective limits. For one shared objective budget across forks use a Workflow.

Inspect `polyinference scheduler-status STATE` or add `--watch`. Use `polyinference scheduler-control STATE ACTION ID` with `pause`, `resume`, `cancel` or `set_priority --priority top`. Pass `--request-id` for safe repeats and `--revision` to compare the observed control revision. A stopped owner can receive up to 256 pending controls in its private inbox. Check their outcome when it restarts. The live-only `correct --revision N --task TEXT` compares the input revision and refuses already claimed or depended-on work.

When a paused task changes, check `polyinference scheduler-status STATE --input ID`
in a private terminal. This reads the currently accepted task text and both
revision numbers together. It omits attached documents and prior drafts.
Use the returned **control revision** for `resume --revision N` to detect an
intervening edit. Resuming after the scheduled start lets the task rejoin
the queue, subject to dependencies, capacity and the original time limits.

An accepted follow-up locks its source revision, even if the follow-up is
later cancelled. A refused correction leaves the original task unchanged.
Pause it before its start if you need time to check the draft. Use
`--input ID` to see which tasks refer to it in `used_by`. These are direct
links. A `dependency_warning` means the journal could not confirm the list.
To replace an obsolete pair, cancel the old source and check the outcome.
Submit the corrected task and its follow-up under new IDs in a fresh batch
or add them to the current batch if it is still accepting work. To keep
the original timing, supply `preferences.release_at` on the replacement.
Otherwise it can run immediately. A blocked follow-up's `--result` names
the failed prerequisite and its revision when the records are available.

Use `--result ID` to read one completed answer without waiting for its peers.
Routine status and monitoring omit raw prompts, tool arguments, provider
URLs, credentials and account identifiers. Chat titles and explicit input
or result lookups can contain user data.

The CLI starts each status and watch report with `overview`, one line per task
in manifest order. Look here first for the ID, priority and current activity.
An invalid ID appears by row number. The detailed `objectives` list follows.
While a task is active, `--result ID` starts with its own `status_line`.
The next line gives that task’s cutoff and any earlier send limit.
The status line names a distinct earlier soft target and the earliest
future start of a visible queued prerequisite when its revision matches.
The target never extends or shortens the task’s authorization.
The result uses the same committed evidence as the overview, including the
pending controls, selected provider and the task's inference counters.
Linked tasks contribute their state without revealing their answers.
An unreadable prerequisite is unconfirmed. Once the task finishes,
the command returns its original result.

When task limits differ from the overall batch, the CLI adds a `timing`
line. The batch cutoff is an outer limit. A task can have an earlier
`cutoff` and stop sending new model requests even sooner at
`stop_sending_at`. That gap allows earlier calls to return before the
task cutoff. Check individual rows when these times vary by task.
The soft target is a scheduling preference. It grants no extra time.

An offline pause, resume, cancellation or priority change appears next
to the last committed state as **requested, awaiting host confirmation**.
An unfinished `--result ID` shows the same warning. The first two requests
appear in submission order, followed by a count if more are waiting.
The owner checks each request against the control revision when it reopens.
Check `controls.pending` for the full list and `controls.recent` for applied
or rejected requests. Reuse the original request ID if delivery was unclear.

A dependent task names the prerequisite and its pinned input revision
alongside the current state. A scheduled row can therefore show a
completed prerequisite and a future start together. For more than two
inputs the overview shows two, with unfinished inputs first, and a count
of the rest. See `depends_on` and `dependency_revisions` for the full list.
Use `--input ID` on the dependent task to check which results the
scheduler actually loaded. Each `prerequisites` entry gives a task ID,
input revision and `result_receipt`. A value of `loaded` means the host
recorded the expected result and input digests. Before a receipt exists
the field says `not recorded`. Inconsistent receipts say `unconfirmed`.
Before a queued task starts, `dependency_status` explains that its inputs
are waiting to load, with the state of the named prerequisites. Even if one
result is ready, the next task may need another result or have a future
start time. A matching receipt establishes that it loaded the result. The model might
still ignore it or fail before responding. A dependency supplies only the
named result. An answer can quote its original attachments. The attachments
themselves stay separate. Use `--result ID` to read the referenced answer.

An applied control receipt records what the host accepted at that moment.
For example, cancelling a scheduled repeat immediately removes its next
start and shows `cancelling`. The original `release_at` stays in the history.
The host records `cancelled` once the stop settles. An already active call
can finish first. Pausing active work likewise shows `pausing` until a safe
checkpoint. Replaying a request ID returns the original receipt. Use status
for the latest outcome. A batch that includes a deliberate cancellation
returns exit code 1 even if the other tasks succeeded. Read their individual
results before deciding whether anything needs to run again.

Model submission confirmation refers to a request to the inference provider.
It cannot verify answer content or a separate action such as sending a message.

Queue position counts waiting steps. First in that list can still mean a
wait for capacity or a scheduled Top request. For a running task with an
unconfirmed model call, let the host continue. Sending a second request can
duplicate work. When exactly one call is in flight after a confirmed
submission, the overview identifies a new model step or a retry of an
earlier attempt. The count in `inference.in_flight_retries` applies to
unsettled calls. The cumulative `retries` also includes settled retries.

For Simple, “Continuing from a saved checkpoint” means the current
decision's process and parent are linked to the preceding decision or
lookup receipt. This does not imply a crash. An ordinary second section
can continue this way after a Top handoff. A retry instead repeats an
attempt for the existing step. On completion, the overview can confirm
prior use of a checkpoint. It never reads a draft to make that determination.

Simple can also use its one correction opportunity to replace a malformed
or repeated decision. A new checkpoint records that transition without the
rejected text. The overview distinguishes the correction from a draft
continuation and an OS retry. `inference.reply_corrections` counts those
correction attempts separately. Older journals may lack this distinction.

The batch status field `status_line` reports the selected or candidate model, reason for a wait, position, retries and estimated step finish when known. Times in this line use the reader's local zone. Raw timestamps retain their UTC offset. A job can need several steps. Submission evidence for the objective appears in both `sent` and `process.sent` when a process exists. A null value leaves submission unconfirmed. An earlier successful call can set this flag while the next step still waits. Check reconciliation instructions before trying again. The command reads a committed snapshot even when the owner is offline. Automatic resumption requires a running host.

When a step starts, the host saves the selected process with the
running state. A journal from an older host may still show a waiting
process inside a running task. In that case the monitor suppresses
the outdated queue rank, estimated start and candidate. Submission
remains unconfirmed until the OS records evidence of delivery.

Each output limit applies to one model response. In the batch status,
`inference.output_cutoffs` counts confirmed incomplete replies and
`output_recoveries` counts recovery attempts when present. The
`accounted_tokens` field covers inputs and outputs across all attempts,
including active reservations. It is the sum of `reported_tokens`,
`unreported_token_estimate` for settled calls missing usage and
`reserved_tokens` for unresolved calls. A short `token_accounting` note
explains the scope in each task with model use. A shorter retry still uses the
original response limit. An earlier cutoff can confirm submission while
the current attempt is still waiting for evidence.

For newly finished batches, `last_selected_provider` identifies the last
route selected when known. Selection alone does not prove receipt. For
Simple and Research turns with local documents, `document_matches` lists
verified excerpt counts per consumed lookup. An empty list means no read
was recorded, zero means no matches, and null means the receipt could not
be verified. These fields omit filenames, queries and passages. Completing
Simple means it produced an answer. It does not run any code it generates.

The earliest start is when the task may compete for service. An estimated
finish covers just the current step. An in-flight attempt may still lack
confirmation from the model even if a previous request went through.
Let the host handle normal waits. Look for an explicit pause, expired
window or reconciliation request before intervening. A completed Simple
response can contain claims or source code that have yet to be verified.

Managed Queue requests can pin the observed admission count, target and previous input revision. A change from waiting to running alone keeps the same target. Another admission requires review when the count is pinned. Older v2 clients with no `scheduling` field can continue to use zero as a Queue placeholder. The target and previous-exchange checks still apply.

Each managed chat keeps its own accepted document mapping and workspace selection. A follow-up includes only the preceding user text and answer when requested. Reattach any files it needs. An adapter workspace selection defaults to project data. A `classification` of `restricted` on a pin narrows eligible routes. A selection cannot enable public search. Search requires a standalone turn without a workspace. The host routes the follow-up using the most restrictive classification of the new turn, prior input and reply artifact. It rechecks scope, digest and answer bytes against the retained artifact before use. A pending reply can change the classification shown at preview. In OS Monitoring, **Previous reply wait** counts the time that reply remained pending after the new turn was due, including any overlapping pauses. **Step wait** starts only when a step becomes ready. Waits for an unsent request end at the sending limit or expiry even if the host learns about the closure later. A message used as a prerequisite for a later turn is no longer editable.

Selecting a future reply in the browser changes the action to **Queue**. The draft initially uses that occurrence’s start so the normal runtime allowance does not run down overnight. Only that start carries over. A different start, an explicitly cleared start or the follow-up’s own limits remain in force. A raw API request gets the timing it specifies. After a turn that had to wait completes, chat and monitoring show the interval from the required answer to completion. **Time to model receipts** adds each settled attempt’s time from recorded handoff to the result. It excludes confirmed non-submissions and unsettled attempts. It can include recovery or overlap another attempt. **Oldest pending handoff** shows the earliest unresolved start. These intervals measure different things and can overlap.

The workspace saves unsent drafts in this tab's session storage under the workspace ID. In managed mode this includes files, timing, priority and the exact selected predecessor, revision and occurrence. Review the draft after a change in available routes. A missing selected pin requires a new choice. A revised or skipped predecessor must be selected again. Sending clears the timing, search permission and context link for the next message. A pending submission has its own confirmation receipt. A direct host cannot silently submit a restored scheduled draft.

## Time, urgency and service

`preferences` supports `priority`, `release_at`, `target_at`, `stop_sending_at` and `expires_at`. Use timestamp strings with explicit offsets. A target guides service. A send cutoff also blocks new retries. The coordinator may collect an earlier handoff after that cutoff until expiry. The original hard limit always applies, including after restart. A fixed batch shares its launch wall-time limit across every arrival, scheduled start, retry and pause. A late result can settle a hold without satisfying the objective. Set a per-action `step_preferences` entry such as `"decide-0": {"not_before":"2027-01-08T10:00:00Z"}` when preparation may run earlier.

A new batch records both UTC and elapsed deadlines when it opens. The workspace saves both at activation. A clock adjustment cannot grant extra runtime to those jobs. An activated job with an unrecognizable elapsed clock, such as after a machine reboot, closes to fresh work. Holds on earlier sends survive. A future workspace occurrence has no elapsed clock until it activates. Earlier receipts that recorded only an absolute limit still use that UTC limit.

In the workspace, schedule one occurrence or choose a repeat rule with a start and named time zone. Set `count` to 2–366 including the first run, or set `until_cancelled` to true and omit the count. Daily, weekday, weekly, monthly and first-Monday schedules use the original wall time. A custom interval measures elapsed time between intended starts. Set `repeat` to `"interval"` and `interval_minutes` to an integer from 1 through 1,440. For example, use 480 for eight-hour shifts. A clock change can shift the displayed hour. Only this repeat type accepts an interval.

An open series has a null `remaining` value. Zero ends a series. Preview shows the next start and omits the final start for open series. Each run reuses the accepted input, attachments, route permissions and relative windows. Every handoff still needs the usual capacity and quota checks. The host coalesces missed starts to the latest due one, using elapsed intervals or a calendar search bounded by the outage. A skipped occurrence still counts toward the total. Deterministic successor IDs prevent duplicates even across interruption. If a receipt ID belongs to another submission, the next occurrence takes the next deterministic ID. Coalescing a previously acknowledged receipt to a later shift advances its control revision, so a delayed Cancel cannot stop that newer shift. A future occurrence without a tighter deadline starts its runtime allowance once on activation. Pauses and restarts cannot renew it. The ordinary waiting queue holds 64 turns. The calendar admits up to 4,096 live scheduled turns and keeps each slot through activation, pause and succession. A later independent turn can proceed before a future chat head.

**Edit schedule** shows the first affected occurrence. It changes the unclaimed future run in place when no dependent has pinned it. A claimed, activated or pinned run keeps its existing timing. If it has a successor, the host stages the edit for that successor and later runs. Select **Once** to end after the first affected run. A new count starts with that run. The history and occurrence numbers stay intact. Changing timing preserves the input revision, files, pause state and priority.

While repeats remain, **Cancel occurrence** skips the current run and
**Cancel series** withdraws the rest as well. **Pause occurrence** holds
the current request. A normal successor has its own controls. Catch-up can
advance an unclaimed paused request across missed starts while preserving
the pause. Refresh its occurrence and revision before sending a control.
If the current run expires, a later run can still proceed. A confirmed
pause shows the projected expiry in the viewer’s time zone and still
requires a manual resume.
An executing step may first need to reach a safe checkpoint.

The preview shows the reader's time zone and any different calendar zone.
`next_expires_at` and `last_expires_at` project the corresponding windows
when there is a next or last start. They assume on-time activation and use
the earlier of the shifted explicit expiry and the workspace time limit.
The host sets the actual runtime allowance on activation. An explicit
deadline never moves because activation was late.

For API clients, use `preview_schedule` and `reschedule` on `POST /api/workspace/scheduler`. Send the observed `state_root_id`, turn `id`, `revision`, `series_revision`, `occurrence`, and `effective_occurrence` from `schedule_target.occurrence`, with a fresh 32-character lowercase hexadecimal `request_id`. Supply the replacement timing in `scheduling`, including a future start and any limits to keep. The writer validates the scope again and stores the receipt and change together on the turn. Repeat the exact save with the same request ID after a lost response. A stale edit returns a conflict. Old finite receipts start at series revision 1. Reopen edited or open-ended schedules with a host that supports these fields.

For unchanged future turns the host checks the next start time instead of sorting them again for each active step. An edit or control invalidates that entry. Startup rebuilds the index from the journal. Protected quota forecasts still include the future turns.

When many scheduled turns come due, the host first checks their eligible routes without starting every graph. It normally prepares up to twice the worker count or four graphs, whichever is greater. A blocked account can defer construction, freeing space for a different provider. A parked reader and tickets queued behind its tool pool can also leave a worker free. The default scheduler can then prepare one independent model-only driver per available worker without expanding the search queue. For each blocked pool and account, the host prepares enough of the oldest Top requests to fill the available workers and slots when the provider recovers. An observation, a quota renewal or a released slot can precede the next calendar poll. Preparation may close a request’s editing window earlier. It consumes no model quota. A deferred chat head earns eligible time until its first process ticket takes over. Pauses and time blocked behind a previous turn earn no credit. The host persists this clock in `scheduling.admission_wait`, consumes it once and clears it for each new occurrence.

A large SDK or CLI batch ranks work awaiting setup alongside process tickets. A fresh workflow competes on its ready root steps. A calculation can start even if a later model step has to wait. The coordinator normally prepares twice the worker count or four drivers, whichever is greater. A higher-ranked arrival, another possible route or a stalled driver can bring in additional work. A waiting tool call represents its broker pool. It leaves a path for a local calculation or independent inference when a supervised read returns its worker. Previously claimed graphs reopen from their journals. A custom policy still receives the full set of presented tickets. No early choice consumes model quota.

A receipt with the `preparation` blocker remains queued. An unclaimed task remains editable subject to the normal prerequisite rules. Its first eligible wait starts when an initial step can run, stops during a pause and survives restart. The first process ticket inherits that clock. The default scheduler considers step targets and start windows. It counts an active agent’s current turn when choosing which drivers to prepare.

The host sets one alarm for the next scheduled release. A resource may become available before the host handles that alarm. At a competing grant, the default scheduler wakes the host for a due Top start and allows up to 50 ms for the host to present it. An earlier Top ticket keeps its turn. The alarm also watches the first allowed steps of deferred Top programs. It grants no worker or provider access. The normal activation, dependency and admission checks still apply.

Mixed batches let ready drivers present their first steps together for up to one host poll (100 ms). If another group is ready to compete sooner, rank all presented steps together. A starting Top driver has up to 50 ms to present its first ticket when an ordinary request or a later Top could take a free worker. A returning Top model has up to 160 ms to publish a reply before ordinary setup can take a free worker. Keep the shorter 50 ms limit if a competing step would lack enough time for its estimated service before its soft target. A result by itself cannot hold up another Top request. A newly ready Top dependent or workflow branch keeps its original order and has up to 50 ms to present a ticket. After a successful local document lookup, the same allowance lets the owning Top turn present the step that consumes the excerpt. The first admission pass also identifies an earlier queued Top chat follow-up. It allows up to 50 ms for publication of the prior reply. After admission the new driver has its own 50 ms to present the first step, even if publication took longer. Polling cannot renew either interval. Another step from the preceding turn removes that protection. These checks do not transfer priority or provider access to a prerequisite. A ticket, pause, cancellation or completed turn ends this window early. A new grant must meet all cutoffs. The window is a limit on deliberate scheduling delay. Blocking I/O can still delay the event loop. An early check cannot authorize a send. Recovery, live dispatch and the final transport guard still use the original permissions, time limits and budget. A protected quota forecast for a scheduled High or Top objective extends to the first model step's effective start, including any later `not_before`.

* `auto` begins at Mid. Ten seconds of accumulated occupied service demote sustained work one tier. A short burst up to two seconds followed by a confirmed blocking read promotes one tier. Queue delays, polling and the duration of the remote read earn no boost.
* Explicit Low, Mid and High stay fixed. Soft targets boost near-deadline work. Every 30 eligible seconds earn one aging increment. Pauses freeze credit, including dormant tickets when the next batch owner commits an offline pause. The owning store saves the clocks for each unserved process with the pause or resume receipt. Recovery can restore a later model step even if the control never reached a live driver. Within a tier the policy rotates agents and then the agent's objectives. Each gets one offer before a parallel branch from that same group can take a second place. An offer still needs a usable worker and route.
* Top is explicit, including promotions after Send or a synchronous program declaration. Eligible Top work runs in order of promotion or initial Top submission. A busy provider may still hold an earlier request. Yield at the next safe step. The default policy offers one checkpoint to the oldest eligible ordinary contender after eight Top grants, or after 120 eligible seconds and a Top bypass. Waiting for a blocked route never grants a slot. A provider call already in flight may exceed the soft target. Monitoring shows requests, pending suspension and confirmed state separately.

A scheduled Top step can reserve the last suitable lane in the final
15 seconds before release when a new ordinary call would run across it.
The scheduler looks up to 60 seconds ahead when an explicit Top target
would be missed in that order, reserving the lane would meet it and
ordinary work would still fit its own window. A separate timely lane or
a shorter ordinary step lets useful work continue. The next check is at
release. The waiting step's estimated start includes expected Top service.
Cancellation and changes in capacity trigger reevaluation. These estimates
cannot stop a call already submitted or promise an exact finish.

An ordinary model request can also yield between a confirmed failure and
an automatic retry. The default scheduler gives up the worker during
backoff and lets Top compete at this boundary. The original process keeps
its model binding. The router checks capacity and charges each physical
attempt separately. A held retry cannot offer service before the original
timer, and a user pause freezes its eligibility clock. An uncertain or
active provider call retains its reservation.

### When another task needs the same route

Auto can keep a local slot free for a task that has no other eligible
model. It first considers whether the other task could still finish on
time after using that slot in sequence. For example, two four-second jobs
with a minute of slack can share one local model. Their overlap alone
does not justify a paid request. An expiring opportunity, a deadline
or the last remaining allowance may change that choice. A second provider
still needs a worker. If using it would also miss the other task's target,
it provides no scheduling benefit for that target.

When a subscription reopens, aliases that use the same account and physical
pool may share an estimate for the next service opening. The comparison
keeps different eligible reserves, token-window demands and reset times
separate. Each candidate retains its own model, duration and send window.
The estimate gives no authority to make a call.

Within one planning pass, jobs with different prompt sizes may reuse the
same account reading after their individual eligibility and budget checks.
Each keeps its own token estimate. A new claim or observation invalidates
the snapshot. The runtime checks the actual request again before sending.

### Plan evidence and shared caps

For native Codex CLI models, use one account and pool for the aliases of a subscription. Set `"codex_plan": true` on that account, and use `["codex","app-server"]` as the endpoint command. The workspace, background runner and batch host start one read-only monitor per distinct command. The monitor in `scheduler/routing/codex_plan.py` checks subscription login and reads `account/rateLimits/read` at startup and at least once per minute, sooner at reset. Missing, invalid or stale evidence suspends that route, with a retry after 20 seconds. The monitor sends no inference prompt. Offline preview never launches the CLI.

All reported Codex primary and secondary windows must allow use. A fully consumed window prevents a grant through the latest applicable reset. A new reading must authorize the next call. Percentages are provider usage figures, never a count of requests. Inspect the observation time, percentages and reset times in the route details. An explicit provider or model requirement remains binding. With Auto, an eligible alternative can serve instead. Once a soft target has passed, prefer an eligible unmetered option that can still start within its sending window. An explicitly chosen metered binding or a paid-only route set remains eligible.

Unless the operator supplies a different bracket, local models and Luna use bracket 1 (Small worker), Sol uses 2 (Solid worker), and Astra uses 3 (Frontier). Terra is excluded. Configure the models as named routes. A plan observation cannot register new endpoints or change accepted destination permissions.

For a fixed aggregate limit, give each participating account an identical `"shared_cap":{"key":"team-plan","seconds":86400,"max_calls":100}` object. Optional `max_tokens` and `max_microusd` require verified attempt bounds for token and paid usage. Periods align to the Unix epoch. `scheduler/routing/shared.py` serializes debits under `~/.local/state/polyinference/account-caps` before each transport, including retries. Policies sharing a key must agree. A changed policy or unavailable ledger cannot open new spending authority. Even after a crash the full reserved amount remains charged until renewal. This conservative ceiling covers participating hosts sharing that state directory. It cannot constrain other applications or machines. Live route checks include it. An offline preview has no runtime ledger.

Concurrent hosts can preview the shared limit without waiting for a writer.
When a provider cooldown, subscription limit or other quota also applies,
the earliest projected recovery is the later known opening. Unknown
provider evidence stays unknown. A planning pass can reuse one read for
calls sharing a count-only policy. Token and cost limits also distinguish
the proposed charge. This projection gives no authority to spend.
At dispatch, a provisional reservation keeps another host from also
claiming the last call. An unused claim returns its allowance on release
or after 30 seconds if the owner disappears. It grants no permission to
send. The final transaction checks the current allowance and converts the
claim to a debit. Expired claims must still pass that transaction. Each
write allows up to 250 ms of SQLite lock contention. The scheduler rechecks
the sending window and billing period before transport. A failure after
the debit can consume that allowance even if no request left the machine.
Include that margin when scheduling close to a cutoff.

The managed and direct Simple graphs can request complete answer sections and a final section within their existing turn allowance. The runtime retries confirmed cutoffs within configured recovery bounds. An exhausted limit produces a visible failure. A partial generation never becomes a completed answer. Finish old work with its original source and settings before adopting changed graph pins. Keep historical journals separate.

The [plan monitor](../../src/polyinference/scheduler/routing/codex_plan.py) handles the CLI, and the [shared cap ledger](../../src/polyinference/scheduler/routing/shared.py) owns cross-workspace debits. Exercise both with `python -m pytest tests/scheduler/test_plan_policy.py`.

Slack subtracts ready demand due at or before a soft target on the tightest known resource. The policy considers workers, account limits and physical pools. It allows 90 seconds for subsequent steps plus half the observed 75th percentile, capped at another 120 seconds. With this adjustment the policy adds one credit at 180 seconds of slack, three at 120 seconds and six at 60 seconds. At 60 seconds Mid also gets one credit, and up to 120 seconds of earlier eligible waiting time carries forward. A sequential continuation gets two credits without compounding. Parallel siblings from the same objective share their ordinary tier without the continuation bonus. Aging can overtake these bounded boosts.

The coordinator rebuilds the in-memory index of confirmed usage when it opens the journal. This startup cost grows with retained attempts. A running host updates it as outcomes arrive. Requests and tokens expire in start order. Provider health follows finish order. An out-of-order receipt updates both views. Pending grants and unresolved handoffs are checked on every decision and again before sending. The index is disposable and is never a source of permission.

Per binding, the ledger uses up to 15 successful, settled calls from the preceding 24 hours. A median from three samples can raise the configured duration estimate. Four samples also supply a 75th percentile for contention. These observations include transport time. They cannot establish an exact time to first token.

Switching away from a monitor suspends its polling. On return, the scheduler waits for the first fresh snapshot before showing the previous selection, filters and controls. The monitor estimates a single step from known wake times, admission order, current slot owners and configured route durations. It suppresses a forecast if an owner has overrun, a hold has no known release, or the estimate would fall outside the applicable window. A running step without a reliable finish time is labelled “Still running · finish time unknown” in its details. The monitor removes this label after the step finishes. An internal expiry timer never predicts availability. Quota waiters can wake together even when only one will regain access. The projection tracks earlier work in service order across account limits, physical pools and the host’s worker limit. A cooldown timer and a credible next start can differ. A recovery probe needs its account to itself. Only the first 16 projected waits in a pass receive a forecast. When all routes are busy, the earliest check can precede the most likely service opening. The estimate compares known recoveries using the finish target, billing and price. Forecasts cannot make claims. Each route shows a snapshot of limits at evaluation, available units after protection, the next known rolling charge expiry or a fixed renewal, and any next check separately. Age includes scheduled and dependency delays. Step wait begins at readiness. Workflow totals sum the time each branch waited until its own grant. Parallel waits can exceed elapsed age. Eligible wait excludes time paused and a replayed step adds no second interval. Provider attempt success and task success are separate. On finished Simple and Research turns with attached documents, **Document matches by lookup** lists the number of excerpts from each committed local read in order. The same file may match more than once. A zero is a verified empty result. Unknown means evidence could not be verified. The monitor retains only the counts, omits queries and excerpts, and makes no claim about relevance. The optional title display reuses the tab’s sidebar data. It sends no prompts to the monitoring endpoint. The monitor receives a complete snapshot, filters locally and displays 75 rows per page. Reported tokens count provider evidence only. Reserved tokens cover unresolved handoffs. Completed calls missing a provider count retain an estimate for accounting. The total `tokens` field remains the sum of all three categories.

An automatically generated future or withdrawn occurrence can follow an answered occurrence in the same chat. The composer offers the last completed reply from that series as an explicit context choice. Pending turns in Chat identify linked replies. For a repeat the label includes the selected occurrence. The expanded monitor shows both the number and the linked ID prefix. After a failed refresh the managed composer leaves linked drafts editable and withholds new sends until it can check the selection. Pending receipts remain confirmable. Preview and acceptance recheck the series, previous identity, input revision and selected occurrence. A new ordinary tail invalidates the old choice. If the last turn failed before starting because a linked shift was skipped, the composer can offer the completed replacement on that same receipt. Select it explicitly for a new message. The failed request remains linked to its original shift. API clients should include the observed positive integer `scheduling.included_occurrence` (which can exceed 366) only when linking to a recurring reply. Earlier clients can omit it when no shifts were skipped on that receipt. If a selected shift is skipped, refresh the chat and choose again. A queued link never moves to the replacement shift. For legacy links following a skip, the host requires evidence that the new shift was already due at first receipt or had completed before the follow-up was accepted.

If the required reply becomes impossible, the scheduler fails its unstarted dependents, including indirect ones, before offering their reserved quota to other work. A repeated follow-up always refers to the same reply. Its unused repeats end with that failure. Pausing a prerequisite leaves the dependency in place. An operation already under way keeps its settlement checks.

## Declare providers and quota

Ordinary configurations need no additional keys. `RoutingConfig` adds `routes`, `accounts` and `background_budget` at the runtime config root. Keep the standard `local` and `cloud` endpoints and role bindings. This example fragment assumes an unpriced local endpoint and an existing subscription-backed cloud binding. Replace the synthetic model, port and limits with verified deployment data.

A document or Search lookup uses a registered process role separate from its model call. If policy excludes the default local role, a managed Simple turn can use an approved general route's alias. A Research batch can use one of its qualified extraction roles. Registration still checks permissions and input labels. The alias neither calls the model nor adds a destination. Named pins use the same role catalog at preview, addition, correction and execution.

```json
{
  "routes": {
    "local": {"pool": "gpu0", "account": "rack", "bracket": 1},
    "studio": {
      "endpoint": {
        "base_url": "http://127.0.0.1:9812/v1", "protocol": "chat",
        "model": "studio-model", "inference_location": "local", "max_inflight": 1
      },
      "pool": "gpu1", "account": "rack", "bracket": 2,
      "output_sizes": [512, 1024, 2048], "estimated_seconds": 8
    },
    "cloud": {"pool": "provider", "account": "plan", "billing": "subscription", "bracket": 2}
  },
  "accounts": {
    "rack": {"max_inflight": 2},
    "plan": {
      "max_inflight": 1,
      "windows": [
        {"seconds": 18000, "limit": 40, "reserve": 2},
        {"seconds": 604800, "limit": 200},
        {"calendar": "month", "anchor": "2026-01-31T12:00:00Z", "limit": 600}
      ]
    }
  },
  "background_budget": {"max_calls": 12, "max_retries": 2}
}
```

Name each additional local or cloud endpoint and declare its actual `inference_location`, physical `pool` and quota `account`. Register all aliases of one physical resource with a single capacity and all aliases of one credential with one account. Include authorized binding names in an explicit destination policy. Optional annotations restrict `roles`, `phases`, `tools`, `formats`, `modalities`, `sessions`, classification and context. Mislabeling a location or splitting one real account across names invalidates the guarantee. With plain settings, local aliases of the same declared URL share a physical pool. Declared capacities must agree. Billing classes are `local`, `subscription` and `metered`. Keep credential values out of the config.

* A per-row `binding` pins Simple. `preferences.model_selection` can use `{"mode":"auto"}`, `{"mode":"exact","model":"…"}` or `{"mode":"set","models":["…"]}`. Intersect this with `role_selections` and step choices. A specified `bracket` is mandatory. High or Top can prefer a higher eligible bracket when there is no explicit bracket. Models in a bracket are peers. Required model, input size, location and privacy restrictions never relax to meet a deadline.
* Auto projects completion and avoids crowding out constrained work. Local and prepaid are peers. Prefer expiring allowance when feasible. Wait for a known reset that can meet the target and sending cutoff. At the projected wake, recheck overlapping windows, protected scheduled starts and earlier requests constrained to that account, including different bindings. A prepared request counts once, even while its scheduled forecast is visible. Placing that step on one account retires its provisional protection on the others. An independent sibling keeps its own reservation. For rolling allowances, a future debit can start only after a credible opening on its pool, account and worker. If settled usage rules out a larger scheduled request before its cutoff, a smaller binding may still use the remaining token allowance. Actual sends always require a fresh check. If an earlier request has only one timely prepaid account, include it even if a paid route could also take it. A live driver with a credible finish estimate may justify waiting for a busy device. An overdue driver or an unresolved handoff without an owner cannot promise a release. The planner counts each earlier step at most once, including when an alternative provider cannot recover in time. It can reuse a lower bound across prompt lengths only where a shorter call cannot fit an earlier gap. It projects one step at a time. Deeper queues, future workflow branches, remote delays and new arrivals can change the outcome. These projections never authorize a send. Metered service can win to protect a target within an authorized budget. A credible metered opening can beat a ready but late route. With a soft target, the scheduler can wait for a cheaper authorized metered opening that still meets the target. For the first 16 ready steps, it also compares later requests under the proposed wait and the immediate paid option. It preserves a peer’s only timely opening if the costlier option makes that deadline achievable. A single worker can rule out that improvement. When all options look late, compare their projected lateness first, then prefer an unmetered or cheaper option on a tie. A deliberate wait identifies the selected opening in the estimate. Recompute after any change in capacity. Set `budget.allow_metered` to false to forbid it. Repeated provider failures hold new work for a controlled recovery attempt.
* Before registering a V1 turn, the adapter measures the serialized local request for each eligible binding, including instructions, required tool excerpts, and native schemas. This conservative UTF-8 size is an input token bound. A preview without the constructed turn is an estimate. The OS checks a new receipt for every physical attempt, including additional recovery feedback. Size raw replies using the declared ascending `output_sizes`, limited by caller `output_tokens`, endpoint, input and context. Preferred sizes run from small for Low through large for High or Top. Native reasoning effort selects an existing supported profile. Set `effort` to require one. Native output caps are unsupported. The coordinator preserves the selected model on retries and suppresses alternate-model and remote input-count shortcuts.
* All windows apply concurrently. `seconds` alone rolls per attempt. Add `anchor` for fixed intervals or use `calendar` with `month` and a UTC anchor for monthly renewal. January 31 clamps in February and returns to March 31. `unit` defaults to requests. Initial usage needs `observed_at`. Only explicitly scheduled High and Top work can use a configured `reserve` for forecast demand. The forecast conservatively protects the first model step in dependency order on each qualifying account. Budgets and fixed per-attempt ceilings exclude impossible claims. It may protect more than one account for a flexible objective. A reservation survives release for up to one second of preparation, starting at the first due check even if the coordinator woke late. Preview cannot start this timer. A waiting first model step supplies its own input and constraints thereafter. The projection is reviewed at most 250 ms later. A provisional claim replaces that forecast, including when another account wins. Pauses and cancellations withdraw the forecast. Each handoff rechecks protected demand, authorization to draw it and pending cancellations. A future job's release time alone cannot promise a spare unit. A reset cannot release a physical claim.
* `max_calls`, `max_retries`, `max_tokens` and `max_microusd` constrain one objective across branches, retries and reopens. `background_budget` covers work admitted as Low, even after promotion. Route selection checks process and run limits, the control reserve, provisional usage and local context reservation before choosing a binding. The OS enforces the actual limits at submission. Token windows and hard token budgets need an enforceable whole-attempt `verified_total_tokens` with `verification_ref`. Estimated prices and completion times depend on deployment inputs. A scheduler charge cap cannot certify a provider invoice.
* An unverified account is ineligible. For stale observations use `known_until` and optionally an explicit conservative `unknown_allowance`. A trusted host can refresh usage in window order with `router.observe(name, observation, expected_revision=router.account_state(name)["revision"])`. Supply an `Observation` with `observed_at`, `known_until`, `used` and an opaque `evidence_ref`. The usage numbers are inclusive account totals as of the observation. A settled request on the same clock tick can count toward that total only if it used an earlier observation revision. Calls made under the new observation add usage. A provider that reports late or excludes usage needs a conservative allowance. Provider polling remains the operator's responsibility. No usage is inferred from a subscription name.

The workspace runs each document or MCP lookup under a registered OS role. Auto uses an approved role for that lookup and routes the next model step independently. A named local selection retains its own role. The sidebar counts completed model and MCP requests. Local document lookups appear as processes in Agent Monitoring and never use model quota.

## Extend a program

Use `open_managed_batch` inside the application's event loop. The following example needs an ordinary `RuntimeConfig` called `config`. It uses only deterministic local calculations. A model step can instead declare `prompt` with a `general`, `local` or `cloud` role.

```python
from polyinference.scheduler.batch import Workflow, WorkStep, open_managed_batch

async def total(task, documents, inputs):
    return str(sum(int(n) for n in documents.values()))

async def present(task, documents, inputs):
    return f"Received {inputs['count']} units."

async def report(config):
    program = Workflow("1", (
        WorkStep("count", compute=total),
        WorkStep("summary", after=("count",), compute=present),
    ), "summary", synchronous=True)
    rows = [{"id": "receipt", "design": "host", "program": "receipt",
             "task": "Count the units.", "documents": {"a": "4", "b": "7"}}]
    async with open_managed_batch(config, rows, programs={"receipt": program}) as batch:
        return (await batch.wait())[0]["answer"]
```

Version all trusted calculations and never put external effects in them. A `HostProgram` wraps a single calculation. Pure calculations use a permitted OS role, including compatible named routes. They spend no provider quota. A program with a calculation needs at least one valid role under the destination and location policy. Independent `WorkStep` branches can run concurrently within a single objective. Join inputs are committed artifacts and are checked on replay. Use `preview_managed_batch` for validation, `batch.submit` for live arrivals, `batch.control` for intervention and `batch.status` or `batch.result` for inspection. Program-declared synchronous work defaults to Top unless the submission overrides it.

A custom `policy` needs only `order(ready)` returning each eligible process ID once. The controller pins its identity and version. For conditional manual decisions, pass `ManualPolicy("name", version="1")` and access `batch.runtime.process_control` after opening. `snapshot()` gives the revision, lease, owner generation, process facts and private policy state. `watch(revision, monotonic_deadline)` signals a change, timer or gap. Resnapshot on a gap. Renew within the lease. `decide(pid, action, decision_id, **conditions)` accepts `run`, `wait` with an optional `not_before`, or `preempt` with a ready `contender`. Conditions are `expected_revision`, `owner_generation`, `lease_id`, `state` (bytes up to 64 KiB) and `state_revision`. Repeat the same decision ID and arguments for a lost acknowledgement. The receipt and policy state advance together. A blocked decision confers no permission. Timed waits persist across ownership changes until the specified time or a replacement decision. Losing the lease or failing to publish a decision stops new grants. The current host drains active work and leaves unsent steps queued under their original deadlines. Reopen with the pinned policy and check the new owner generation before granting more work.

## Recovery contract

A batch commits the claims and progress observations for one poll together. Each changed objective keeps its own journal event. The in-memory view advances after commit. Live controls, handoffs, checkpoints and terminal results each retain their own durability boundary. The SDK returns copies of nested receipt fields so edits to a displayed prerequisite cannot change accepted work. A completed result is available immediately. The batch wait includes final driver cleanup and reports any error there.

A storage error during a workspace command, admission or finalization stops new grants. A batch also stops when it cannot verify a live submission, edit or control. The affected record stays protected from stale cleanup. Other issued operations can still settle. Close the host, restore journal access, then reopen the same state with its original inputs. Inspect the original submission or control ID. Repeat the same control ID and arguments if necessary. An acknowledgement can be lost either side of a commit.

The OS reserves the worker before the host publishes the running state. Only after that write succeeds can the driver start. An interrupted answer or workflow join can recover from its committed graph or branch evidence. A pure calculation can repeat publication of the identical output once while it still holds the answer. Keep the original deadlines, grants and usage. An interrupted write alone cannot establish whether a destination received a call.

Cancelling during tool discovery or before transport blocks the unsent tool call at its next handoff check. A pause applies at a safe checkpoint. An already issued operation can settle. Lost replies retain their physical holds.

If another writer temporarily locks the separate ChatGPT Search account database, managed dispatch defers the availability check or first claim and checks again after a short delay. The original ticket, cancellation and send deadline still apply. No request leaves without a claim. A busy account cannot by itself invalidate the workspace journal. Errors releasing an actual claim or verifying a possible send still require settlement.

A grant lasts one step. Both managed hosts require a current activation at OS process start. The workspace installs this guard for its own lifetime so compatible direct state can still reopen. The OS checks actual authority, budget and availability before sending. A supervised singleton read can return its resident worker during the broker wait, retaining all peer permits. The same driver must reacquire residency before observing the answer. Detached calls, writes, callbacks, session-bound work and workspaces retain their worker. The returning reader has precedence for cleanup. Other operations finish or pause at explicit boundaries.

During queue review, the built-in coordinator tracks changes to effect and MCP call and control keys in a connection-local temporary table. The hints roll back with the corresponding journal writes. A missing state, unresolved operation, observed change to the temporary schema or change from another writer returns polling to the full checks. Host integrations must leave the coordinator’s SQLite schema intact. The fallback runs during a poll and cannot protect an intervening write against arbitrary schema edits. These hints never clear a hold or grant permission. The OS examines live records before dispatch.

On restart the scheduler can present a prepared action again when the journal proves it has not been submitted. It verifies the process, immutable request, ownership and absence of conflicting holds. A chat also checks the unconsumed action against its current graph head. A queued broker call keeps its original operation, ticket, deadlines and external write key. Both hosts verify the unsent broker ticket against the original owner, profile, account and intent before continuing. A mismatch prevents new dispatch. Restore the original evidence and reopen before resuming. A paused, cancelled or expired preparation can return a dead process’s worker without authorizing a new call. Only the OS can change residency. The original pending intent stays in the journal. Call count and token and spend reservations commit with the submission marker, so a crash during preparation cannot consume the allowance twice. Earlier journals can retain conservative charges.

A managed chat can resume after offline verification of a pending Search response. The unconsumed intent at the current graph checkpoint must match the successful operation, original tool, invocation, process, send window and deliverable observation. An earlier lookup cannot clear a failure on a different step. If the next model step is outside its sending window, the verified tool result remains evidence without a fresh model call. Confirming that an inference stopped provides no reply to reuse.

A raw model response may already be durable when the host stops before publishing its effect. For managed text calls, the scheduler checks the immutable request digest, scope, owner generation, endpoint pin, reservation, allocation, charged attempt, output allowance and response artifact. The OS settles the completed response, including when a second interruption leaves accounting or status work unfinished. If a process still lists a published result as pending, the scheduler can finish that status update for a managed text query or local document read. It checks the confirmed stop, result, artifact, owner and original request. A query requires the original binding and settled charge. A failure remains a failure. External tools use their own broker recovery path. This status repair leaves charges and results unchanged. No model or external status probe runs during this check. Over-limit responses fail. Missing evidence, native jobs, isolated generations and response-repair attempts never qualify for this path.

A verified result may satisfy its original process once. After a crash between retry settlement and completion, the scheduler follows the issued retry chain and the kernel replays the confirmed receipt, even if the last call consumed the entire allowance. A batch driver claimed without a model handoff can still expire while paused. A pure calculation uses no sending allowance. An uncertain operation keeps the conflicting resource fenced until verified. An inherited worker can be released only with no current driver, active control or unresolved ownership. Recovery preserves the original graph version, grants, deadlines and all usage. Read `docs/guides/recovery.md` before reconciliation. A lost response or expired request is insufficient evidence of remote termination.

## Source and verification

| Source | Responsibility |
| --- | --- |
| [__init__.py](../../src/polyinference/scheduler/__init__.py), [__main__.py](../../src/polyinference/scheduler/__main__.py) | Optional package and standalone workspace host. Import starts no workers. |
| [policy.py](../../src/polyinference/scheduler/policy.py), [dispatch.py](../../src/polyinference/scheduler/dispatch.py) | Pure feedback policy, ticket lifecycle, wait accounting, placement requests and worker gate. |
| [port.py](../../src/polyinference/scheduler/port.py) | Process-control observation, manual leases, state revisions and decision receipts. |
| [parking.py](../../src/polyinference/scheduler/parking.py), [recovery.py](../../src/polyinference/scheduler/recovery.py) | Supervised read waits, inherited worker review and narrowly scoped conflicts for verified independent MCP demand. |
| [replies.py](../../src/polyinference/scheduler/replies.py) | Validate complete raw text responses for OS settlement at host startup. |
| [managed.py](../../src/polyinference/scheduler/managed.py), [graphs.py](../../src/polyinference/scheduler/graphs.py) | OS adapter and separately pinned graph topology, intent, effect and checkpoint evidence. |
| [workspace.py](../../src/polyinference/scheduler/workspace.py), [admission.py](../../src/polyinference/scheduler/admission.py), [controls.py](../../src/polyinference/scheduler/controls.py), [timing.py](../../src/polyinference/scheduler/timing.py) | Chat head selection, revisions, scheduled templates, calendar rollover and startup catch-up. |
| [observations.py](../../src/polyinference/scheduler/observations.py), [web/scheduler.js](../../src/polyinference/scheduler/web/scheduler.js), [web/scheduler.css](../../src/polyinference/scheduler/web/scheduler.css) | Safe monitoring projection, preview, chat actions, scheduling form and responsive layout. |
| [routing/__init__.py](../../src/polyinference/scheduler/routing/__init__.py), [routing/config.py](../../src/polyinference/scheduler/routing/config.py), [routing/contracts.py](../../src/polyinference/scheduler/routing/contracts.py) | Configuration extension, declared endpoint inventory, route and observation types. |
| [routing/router.py](../../src/polyinference/scheduler/routing/router.py), [routing/selection.py](../../src/polyinference/scheduler/routing/selection.py) | Qualification, candidate ordering, reservation, forecast and actual transport guard. |
| [routing/history.py](../../src/polyinference/scheduler/routing/history.py), [routing/ledger.py](../../src/polyinference/scheduler/routing/ledger.py), [routing/observations.py](../../src/polyinference/scheduler/routing/observations.py) | Per-attempt accounting, renewal arithmetic, retained holds, health and trusted usage updates. |
| [batch/__init__.py](../../src/polyinference/scheduler/batch/__init__.py), [batch/host.py](../../src/polyinference/scheduler/batch/host.py), [batch/manifest.py](../../src/polyinference/scheduler/batch/manifest.py) | Managed SDK, durable owner, input validation, revision pins and bounded live additions. |
| [batch/workflow.py](../../src/polyinference/scheduler/batch/workflow.py) | Pure calculations, fork and join, model steps and parent artifact validation. |
| [batch/preparation.py](../../src/polyinference/scheduler/batch/preparation.py) | Prioritize driver setup in large batches while keeping independent and restricted routes visible. |
| [batch/cli.py](../../src/polyinference/scheduler/batch/cli.py), [batch/operator.py](../../src/polyinference/scheduler/batch/operator.py), [batch/inbox.py](../../src/polyinference/scheduler/batch/inbox.py) | Launch and compatibility handling, read-only snapshots, online controls and offline inbox. |

Run `python -m pytest -q tests/scheduler` for policy, route, restart, workflow, control, compatibility, calendar and browser regressions. Use an isolated test browser for the browser tests. Run `python -m pytest -q tests/workspace_qualification_edges.py` separately for workload and kill-point probes. Direct and managed comparisons need independent fresh directories, identical inputs and acceptance checks. Keep scripted peer, browser and live provider results separate.
