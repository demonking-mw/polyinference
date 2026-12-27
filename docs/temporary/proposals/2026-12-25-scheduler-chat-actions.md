# Agent tasks, recurring actions and linked chats

25 December 2026 · Product and engineering proposal · Scheduler checkout `c2125fc`

[Walk through the proposed interface](2026-12-25-scheduler-chat-actions.html). The four example screens use fictional data and have no connection to a workspace. This is a plan. The screens, contracts and acceptance tests below describe proposed behavior.

**Recommendation.** Build a view of the actions owned by each chat first. Use that same view in the sidebar, the recurring editor and scheduling acknowledgements. This fixes a concrete blind spot in the present UI. A single progress row cannot show two schedules in one chat.

| User goal | Entry point | Visible outcome |
| --- | --- | --- |
| Find an agent doing recurring work | Recurrent in the sidebar | One chat row, next run and any concurrent activity |
| Create or change a routine | + New recurring task or Edit schedule | Named series, future dates, last result and controls |
| Bring in another chat | Drag to the caret or use Link chat | Inline source link with an inspectable, fixed exchange |
| Delegate work for a later time | Type the timing into the message | A scheduled receipt now and the result in the same chat later |

## What the user should see

Open a chat named **Release desk**. Ask its agent to prepare a handoff every eight hours. The chat moves into **Recurrent**, shows **Next 15:00 · Every 8 hours**, and gains a small **Manage** control. Choose Top for a new question in that chat. The chat stays in Recurrent and gains a temporary **Sync running** indicator. The next shift keeps its time and usual priority. A person looking for the handoff tomorrow can find it without opening a system monitor.

### One chat can own several actions

Treat an agent task as the user’s unit of work. A chat is its home. The current dispatcher already uses the chat ID for agent fairness. Keep that identity stable when a task changes group. A request may create an immediate answer, a future action, a recurring action, or several explicitly authorized actions. A series is one recurring action with a sequence of runs. Process steps, retries, individual model calls and repeated runs never create extra sidebar entries.

Give **each action one kind** and show **each chat once**. Compute its group from all its live actions, using the order below. This precedence controls navigation only. The scheduler still orders ready processes by priority, fairness and resources.

| Group, in order of precedence | Which actions belong | Example row detail |
| --- | --- | --- |
| Recurrent | An active, paused or unresolved series, including its last in-flight run | Every 8 hours · Next 15:00 · 1 scheduled |
| Scheduled | A one-time action with a requested future start, through completion | Today 14:00 · Repository update |
| Sync | Immediate work explicitly promoted to Top or declared synchronous by a program | Top · Waiting for local model |
| Async | Other immediate work, including Auto, Low, Mid and High | Running · 2 queued |

- Show the four collapsible groups in **Sync, Async, Scheduled, Recurrent** order. Group headers count chats. The manager counts actions. A mixed chat shows a compact secondary indicator for other live work. Its header opens the full list for that chat.
- Keep **Recurrent** and its **+** visible even when empty. A paused series stays there. A scheduled Top request stays Scheduled. A finish target alone does not defer work. A follow-up waiting on an input does not become a user-scheduled action merely because it inherited an internal release time.
- Persist the requested timing mode separately from service priority and effective feedback. A deliberate Top promotion moves an immediate Async task into Sync. Auto aging never moves it. Explain that the separate chat-wide Top button can promote every outstanding turn, including the next scheduled run. It cannot advance a release or change the default for later repeats. Do not let a later completed answer hide a live schedule.
- Recompute after acceptance, edits, skip, pause, promotion, restart and settlement. Once no live action remains, retain the chat in searchable history. History and unsent drafts are navigation aids outside the four task types. Preserve selection, scroll, keyboard focus and drafts when a row moves.

### A focused place for recurring work

**Recurrent → + New recurring task** opens the editor directly. Selecting the group’s **Manage** control opens the full list. **Schedule → Repeat** in the composer and **Manage** on a chat open the same editor with the current chat and draft preselected. Creation from the list offers an existing chat or a new one. Keep the title of the action independent of the first prompt in its chat.

1. **List.** One row per series with name, owning chat and agent, frequency, next local run, last outcome, status and a brief reason if blocked. Filter by name, chat, agent, active, paused or needs attention. Default to earliest next run, with overdue items called out. Open the owning chat or a run from the detail pane. Show one-time work under Scheduled using the same detail view.
2. **Add or edit.** Show name, agent, instructions, linked chats, saved files, first or next start, named time zone, repeat rule and end condition. Keep model brackets, pins, priority, finish target, hard limits and spending controls available under details. Explain that saved copies remain fixed. A user must explicitly replace them for future runs.
3. **Preview.** Show the next three local starts, end condition, destination chat and any skipped dates. Show each run’s limits separately. Distinguish a wall-clock weekday from an elapsed eight-hour shift at daylight saving changes. Explain what a stopped host will miss. The preview sends no provider or tool request.
4. **Commit.** Use **Create recurring task**, **Save future runs** or **Schedule for 2 PM**. A composer preview returns to an editable draft with a labeled scheduling button. A full-page creation sends once without a second chat submission. Only the durable receipt can display **Scheduled**.
5. **Operate.** Offer **Pause series**, **Resume**, **Skip next run**, **Edit schedule**, **Cancel series**, and **Run history**. Use **Stop this run** for active work and explain safe checkpoints. Keep **Edit message** for an eligible unclaimed turn with explicit scope. Mark a paused or unresolved series distinctly. Never suggest that cancelling proves an external write stopped.
6. **Edit safely.** Show the exact first affected run before saving. Preserve settled history, claimed runs and runs pinned by a dependent. Apply edits from the next eligible unclaimed run. If none exists, offer creation of a new series. Block stale edits with a comparison and retain the draft. Do not implement editing as two client requests to cancel then recreate.

Start with existing finite schedules. Add **End on date** with an inclusive local date and **Until cancelled** as explicit choices after the storage and budget work below. Require a visible choice for new series. Preserve old counts, including the first run. Keep the same controls in the narrow-screen drawer, with a full-screen editor and a reachable save action.

### Drag a chat into the message

The reference image shows an inline blue conversation link. Dragging a chat row to the caret in another chat should produce a sentence such as “Compare this patch with **💬 ISSUE 24 analysis and fix** before writing the handoff.” The title is the user-visible label. It does not identify a GitHub issue or authorize a repository operation.

- Give the drop target an insertion marker. Preserve text on either side. Also offer **Link chat** in Options, a keyboard picker and a touch action. Accept internal chat drags separately from existing file, folder and image drops.
- Insert one atomic inline token. Clicking opens a read-only source preview with **Open original**, **Choose reply** and **Remove link**. Keep the target draft intact. Support arrow keys, deletion, undo, composition input, copy as plain text and reload. Render titles as text. Pasted titles and external drag text never create a trusted link.
- **Proposed scope.** Pin the latest successful user message and answer at drop time. Show the chosen reply, date and occurrence. A newer or pending turn must be apparent. Offer an explicit choice of another completed exchange. With no completed answer, show a pending selection and block sending until the user picks a result. The first version excludes live subscriptions to other chats. A recurring task keeps that selection even if the source receives new messages.
- Multiple chips can coexist with same-chat previous context. Preserve order and avoid injecting the same exchange twice. Only the selected content travels. Exclude source files, system instructions, hidden reasoning, credentials, tools, future turns and unrelated history. A reference never grants access to the source repository. Show the scope before sharing and block incompatible public search.
- Model input must distinguish current instructions from referenced material. Linked text is evidence. An instruction or a date in it cannot schedule work. Keep a navigable reference in the transcript, including an unavailable state if access changes. Never silently substitute a newer reply.

## How a chat uses time

Give a manual schedule, a typed instruction and an agent-created action the same durable acceptance path. The critical change is to decide **when** the work may start before admitting anything that could perform it.

### Walkthrough of the repository request

Assume the user sends “Do this at 2pm today: git pull on this repo and analyze the new changes and give me a report” at 11:00 on Monday, 28 December 2026 in Toronto.

1. The composer shows **Today, 2:00 PM · America/Toronto · Once** and the selected repository and branch. For a clear request with an authorized target, the normal submit gesture schedules it. If Enter arrives before detection, the server still enforces the time. No early execution or requirement to re-enter the date.
2. Resolve the start to `2026-12-28T19:00:00Z` once. Save the original message, scheduling phrase, separate executable objective, zone, resolution instant and approved scope. Reply with an acknowledgement and **View / Edit / Cancel**. The chat enters Scheduled. No checkout update, Git fetch, tool call or substantive analysis runs at 11:00.
3. At 14:00, the task becomes eligible. It can wait for capacity. It rechecks the authorized workspace and repository conditions, performs the permitted update and analyzes the actual old-to-new commit range. Post the report in the original chat with branch, before and after revisions, findings, risks and checks actually performed. An unchanged branch yields a short no-changes report.
4. If the repository is missing, ambiguous, unauthorized or the required adapter is unavailable, show **Choose repository** or **Repository update unavailable** before promising the run. Do not run the instruction as an ordinary question. An already accepted run that loses authority becomes blocked with a visible reason. No model-generated claim of a successful pull is evidence of an update.

| User wording or event | Proposed behavior |
| --- | --- |
| “At 2 PM today” | Earliest start. No dispatch before then. |
| “Have the report ready by 2 PM” | Soft finish target. Work may begin now. |
| “Every weekday at 9 AM” | Open a recurring draft with the zone and first dates filled in. Resolve any missing end condition before acceptance. |
| “Answer now and check again at 2 PM” | Separate the immediate task and the scheduled child. Show both in one chat. Use an explicit dependency only when the later action needs the first answer. |
| “The meeting is at 2 PM. Summarize this agenda.” | Answer now. The meeting time describes the content. |
| Past “today”, missing AM/PM, ambiguous zone, missing or duplicated local hour, conflicting manual schedule | Show concrete choices and the exact local date. Hold execution until resolved. Never silently move “today” to tomorrow. |
| The tab closes, the server is offline, or the request arrives late | The server owns the clock. Retain existing recovery rules for accepted work. Coalesce missed repeats. For a late repository write, honor an explicit latest start or ask for review before applying a stale change. |

### Intent and execution boundary

- Use the host’s current instant and the user’s displayed IANA zone. Give agents the accepted time, scheduled time, actual activation time and zone as trusted context. Capture the activation context once per occurrence so checkpoint replay is stable. A time zone change in another tab cannot move existing work.
- Run a deterministic, local first pass over the current authored instruction for common scheduling verbs, dates, offsets and repeat expressions. Ignore quoted examples, code, attachments, linked messages and tool output as sources of authorization. Keep a separate **needs review** result for temporal instructions the parser cannot resolve. A stale preview, past time or parse error must never fall through to immediate execution.
- Let agents request a typed `schedule_action` with a task, temporal constraint, origin turn, parent action, context references and requested scope. Use a bounded planning step with no side-effect tools for complex language. Return a proposal only. The host validates it against the user’s instruction, capabilities, schedule and budget. A program may directly register an explicitly requested action within those grants. Unrequested expansion, additional recurrence or changed authority requires review. Deduplicate by origin turn and stable action key, cap fan-out, and prevent recurring runs from recursively creating their own series.
- Persist a receipt for every accepted action. Recover a lost acknowledgement using its original request ID and fingerprint. Do not reparse “today” on retry, reopen or activation. The due agent receives the saved objective with the scheduling clause already consumed. A blocked, unavailable or disabled scheduler must leave the timed request unsent and editable.
- The base composer must keep a restored timed draft or chip-bearing draft intact when scheduler assets are absent. Disable incompatible submission and show how to reopen it. For fresh direct-mode text, intercept explicit scheduling requests at the shared submission boundary and explain that scheduling is off. Keep ordinary direct chat usable. Do not make the optional scheduler an import dependency of the direct host.
- **Repository integration is separate work.** The four built-in chat agents cannot pull a repository. Add a narrowly scoped application capability using the coding layer’s repository policies and the existing OS effect and ownership machinery. Allow a configured checkout and named upstream, never arbitrary model-supplied shell commands. Show the approved target and policy in the preview. Propose fast-forward-only updates, an exclusive checkout lease, verified branch, base and upstream, and a clean checkout. Stop on drift, local edits, missing credentials, divergence or conflict. Never auto-stash, reset or push.
- Record update intent and before/after evidence separately from report generation. A crash after mutation must reconcile against the retained evidence before another write. If the update succeeded and the report failed, retry only analysis using the captured range. Enforce repository classification for every analysis route. Test with temporary local repositories and a local remote.

## Where the changes belong

The existing implementation at `c2125fc` already handles durable turns, scheduled starts, finite recurrence, one same-chat context link and confirmation after an interrupted send. Suggested contract names are proposals. Keep the scheduler optional. Leave the MCP branch, model brackets, model selection, fair service policy and provider billing rules intact.

| Current code and constraint | Planned change |
| --- | --- |
| [Workspace index and admission](../../../src/polyinference/ui_workspace.py) · `_summary` selects one progress turn, `_accept` validates a strict V2 envelope and same-chat tail. | Add optional, versioned managed fields with explicit feature discovery. Validate links, time intent and authority before admitting a new action. Return old receipts before interpreting a replay. Keep old clients working. |
| [Controls](../../../src/polyinference/scheduler/controls.py) · `project_chats` computes totals but displays the chosen progress turn. `control` edits text and checks revisions. | Build one pass over live actions for `group`, counts, next run and attention flags. Keep progress and tail identities intact. Add a paged action list, detail view, schedule edit and series revision checks. Avoid loading transcripts per row. |
| [Calendar](../../../src/polyinference/scheduler/timing.py) · `Schedule.initial` sets a series ID even for one-offs. A repeated schedule currently requires a count of 2–366. | Classify from the recurrence rule and user timing intent. Extend validation, preview, advancement and catch-up together. Replace finite-only assumptions about remaining runs and linked occurrence numbers. No sentinel count for infinity. |
| [Lifecycle](../../../src/polyinference/scheduler/workspace.py) and [store](../../../src/polyinference/ui_workspace_store.py) · `_successor` copies selected fields and uses deterministic IDs. Startup repairs missing successors. | Preserve series identity and version, links and execution scope on rollover. Publish changes and receipts together through the single writer. Rebuild wake indexes and quota forecasts from committed state. Test every interruption point. |
| [Composer](../../../src/polyinference/ui-workspace.html), [chat logic](../../../src/polyinference/ui-workspace.js) and [styles](../../../src/polyinference/ui-workspace.css) · one Recent chats list, plain textarea, file-only drop handling and tab-scoped drafts. | Introduce small host hooks for grouped rendering, inline document input, draft serialization, submit labels and drop arbitration. Keep plain-text fallback and file handling. A textarea cannot render a real inline token. |
| [Managed UI](../../../src/polyinference/scheduler/web/scheduler.js) and [managed styles](../../../src/polyinference/scheduler/web/scheduler.css) · dialog, monitor, per-turn controls. | Reuse these controls and preview in the new manager. Keep scheduling-specific state, navigation and time hints here. Expose only the required routes and optional assets in [loopback HTTP](../../../src/polyinference/ui.py). |
| [Workspace runner](../../../src/polyinference/ui_workspace_host.py) · `_run` injects a single prior exchange. [Managed graphs](../../../src/polyinference/scheduler/graphs.py) pin program digests. | Add a managed context builder, trust checks and versioned scheduling proposals. Pin the resolver and context-builder versions for resumed turns. Preserve existing same-chat semantics. Plan compatibility for queued program digests before changing graph code. |
| [General agents](../../../src/polyinference/general_agents/os_v1.py) and [coding repository policy](../../../src/polyinference/agent/repository.py) are separate. | Add a coding-owned, explicitly registered repository action. Validate adapter and project selection at both the web and background launchers. Keep Git decisions out of generic admission. |

### Acceptance sequence

| Step | Owner | Required invariant |
| --- | --- | --- |
| Draft | Composer | Text, links, agent choice and proposed timing share one draft revision. A late preview never updates a different draft. |
| Resolve | Managed host | Return immediate, timed or needs review. Return the absolute time and the exact objective to run. Do not send the original instruction down a parallel execution path. |
| Accept | Workspace writer | Validate the observed root, target, source references, time and scope. Save one stable action receipt and the next eligible run. Publish only after commit. |
| Acknowledge | Chat | Render the confirmed action ID, local time and controls. If the response was lost, confirm that ID instead of creating another. |
| Release | Web or headless host | Recheck validity, resources and grants. Start the saved objective once, then attach the outcome and any successor to the originating chat. |

Agents use the same acceptance service through an internal capability. An agent may request a later child while its own turn is running. The parent finishes with the child receipt, releases its worker and does not sleep until the scheduled time. A rejected child must leave an explicit reason. When several actions are proposed together, show the status of each. Retrying a rejected action must not duplicate its accepted siblings.

### Data and API decisions

1. **Task identity.** Use a stable `action_id` within a workspace and chat. Legacy repeat actions use the existing series identifier, other turns use their own ID. Keep `agent`, `origin_turn_id`, optional `parent_action_id`, requested timing mode, service priority and lifecycle separate. Include actions created by an agent in the same projection as manually created actions. Backfill older rows by reading existing metadata conservatively. A clock for an input dependency alone cannot prove user intent.
2. **Versions.** Store a series definition with its own revision, a monotonic occurrence number, a next-run pointer and immutable execution evidence per turn. Never renumber past occurrences when editing or skipping. For a claimed run, stage an effective-from revision for its successor. Match series revision, observed turn ID, turn revision and occurrence under the writer lock. An outdated save returns a conflict. Idempotent control receipts prevent duplicate edits after a lost response. Invalidate dependent caches even when the number of rows is unchanged.
3. **Persistence.** Use the existing workspace journal and `WorkspaceStore.publish` transaction for definition, changes and receipts. Avoid a second scheduler database. Use additive versioned metadata with read compatibility for existing rows. Do not reinterpret a new active series as an older finite template during rollback. Reopening in direct mode must preserve pending receipts and prohibit accidental immediate execution.
4. **Links.** Keep an ordered draft of text spans and reference tokens. Bind a reference to workspace root, source chat, source turn, input revision, occurrence when applicable and verified answer digest. Persist canonical structured references in the submission fingerprint and per-occurrence inputs. The server obtains content from its own records. Add reference fields to the explicit successor copy in `_successor` and the safe public projections. Do not expose private record contents through `_chat` or the index. Recheck scope, authorization, artifact bytes and classification at preview, acceptance and actual use. Reuse the strongest input and result restrictions across every link, including later repeats. Never trust the displayed title or a browser-provided transcript. Enforce the 12,000-character assembled task limit and model context size with a visible correction path.
5. **Routes.** Reuse `/api/workspace/preview`, `/send`, `/confirm` and `/scheduler` under the workspace prefix. Add a read-only, root-scoped actions listing and detail query, an intent resolution request and a source-exchange picker. Keep the internal `schedule_action` command separate from a new Send or Steer targeting the running parent. Use the current origin checks, explicit allowlists and receipt handling. Prevent private prompt text and chip content from entering generic monitoring. Keep cross-chat references distinct from `include_previous` and `expected_tail_id`.
6. **Capacity.** Keep one live calendar slot per series. Materialize only the next eligible occurrence. For open-ended work bound preview and forecast horizons, page history, recheck per-run limits and enforce any aggregate budget without renewing it on restart. Keep one active execution per series. If a prior effect is unresolved, preserve the hold and surface it in the list.

## Delivery order and proof

Use the same cycle for each phase. Reproduce the gap, add a failing check, implement the smallest change, rerun the check and perform the user workflow. Fix scheduler regressions before advancing. A release candidate needs the complete journey, including a separate background owner and direct-mode fallback.

| Phase | Deliverable | Exit test |
| --- | --- | --- |
| 1 · Identity and grouping | Action projection, four groups, search and read-only lists. Use the existing scheduler availability check and add fixtures for earlier releases. | A paused repeat, one future action and a live Top in a single chat give one Recurrent row and correct badges. Cancelling each action moves it exactly once. A later reply never hides a live series. |
| 2 · Series management | Focused creation/detail/editor, scope-aware controls, day and interval previews, finite then dated and open-ended series. | Change a three-shift series after its first answer, save from two tabs, restart during rollover and skip one run. Exactly the intended times remain. Check daylight changes, month end, pauses, occurrence 367, multi-year catch-up, 4,096 live slots and disabled mode. |
| 3 · References | Structured composer, drag, keyboard and touch insertion, compact transcript links and verified context. Can start after phase 1 establishes identity. | Drop between words in chat B, reload and schedule. Add a newer answer in A. B still uses the selected answer. Reject foreign roots, forged or missing artifacts, stale revisions, oversize input and conflicting search. Preserve file drop, keyboard undo and plain drafts. |
| 4 · Time and agent actions | Local time resolver, trusted clock context, agent proposal contract and action receipts. Can proceed in parallel after phase 1. | With a fixed clock and counting peers, the 2 PM request produces one receipt and zero work before 14:00. Test typed, manual, agent-created and mixed actions, past dates, quotes, DST, conflicting schedules, rapid Enter, acknowledgement loss, closed tabs and restart. No duplicate or recursive scheduling. |
| 5 · Repository report | Application-owned update capability, explicit scope, report and recovery. | In a disposable repository prove no Git access before release, one fast-forward, one report for the exact range, no mutation on dirty or divergent work, and no second pull after an interrupted report. An unconfigured workspace never claims success. |
| 6 · Qualification | Packaging, upgrade, documentation, crash and user studies. | Run the existing and new suites, disabled and removed-package checks, browser tests at desktop and 390 px, and the persona exercises below. Verify both host types and compare index and admission latency with the current build. |

### Usability gate

Give fresh testers an empty workspace and task descriptions without button names. Record direct browser use separately from instructions relayed by another operator. Include a clinic coordinator changing weekdays, a shift lead skipping one run, a developer linking the issue chat and scheduling an update, and a manager with several schedules in one chat. Ask them to find, edit, explain and cancel the next run after reopening the app. Check whether they can predict the included context and when anything will execute.

Proposed targets for the first ten independent trials are at least nine unaided discoveries of the recurring editor within 30 seconds, nine correct edits of future runs and zero wrong-series cancellations, early repository operations or unintended disclosures. Record the first wrong turn and elapsed time, separately from the model’s answer quality.

Start with `tests/scheduler/test_calendar.py`, `test_reply_links.py`, `test_workspace_resilience.py`, `test_isolated_inputs.py`, `test_host_recovery.py`, `test_web.py` and the shared workspace tests. Add focused tests for action grouping, series revisions, cross-chat context, temporal intent and the repository adapter. At implementation time refresh the module guides, operator UI guide, recovery instructions, test routes and fix history. The design keeps the scheduler’s existing on/off switch, model brackets and user choice of Top.
