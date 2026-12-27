# Loopback UI and project selection

The local test runner hosts fresh runs, project selection and inspection without a frontend build.

| File | Responsibility |
| --- | --- |
| [src/polyinference/ui.py](../../src/polyinference/ui.py) | Loopback HTTP server, workspace routes, coding run manager, launch/steer/resume/export and terminal reporting. |
| [src/polyinference/ui.html](../../src/polyinference/ui.html) | Packaged UI shell, launch controls, saved-run selection, snapshot opening and frontend behavior. |
| [src/polyinference/ui_workspace.py](../../src/polyinference/ui_workspace.py) | Role-aware catalog, Send/Queue/Steer validation and shared or legacy journal inspection. |
| [src/polyinference/ui_workspace_host.py](../../src/polyinference/ui_workspace_host.py) | Workspace-owned coordinator, kernel, deadlines, queue promotion, settled-process cleanup and progress projection. |
| [src/polyinference/ui_workspace_store.py](../../src/polyinference/ui_workspace_store.py) | Durable root ID, immutable acknowledgements, waiting inputs, Steer reservations and deduplicated completion projection. |
| [ui-workspace.html](../../src/polyinference/ui-workspace.html), [ui-workspace.css](../../src/polyinference/ui-workspace.css), [ui-workspace.js](../../src/polyinference/ui-workspace.js) | Responsive chat, drafts, attachments, reply rendering, workspace-wide OS Monitoring, running agents and invocation details. |
| [src/polyinference/agent/endpoint_probe.py](../../src/polyinference/agent/endpoint_probe.py) | Application-owned artifact-only 64-token endpoint probe using ordinary OS grants/accounting, without coding services or Git. |
| [src/polyinference/ui_repository.py](../../src/polyinference/ui_repository.py) | Filesystem/project picker, new/nested project observations and suggested checks. |

## Interface and ownership

`polyinference workspace CONFIG` serves a separate local workspace using
generic `RuntimeConfig`. The peer `polyinference ui` command serves the coding
console. The workspace accepts a message ID, agent and compatible binding for
each model role, prompt, optional corpus, and explicit previous-exchange choice.
The loopback server commits acceptance before acknowledging. Each ordinary
turn uses its message ID as its invocation ID. Version 2 Sends carry a
state-root ID and observed chat admission revision. Queue behind an unstarted
turn also includes its observed identity and admission revision. The same
turn can start while its follow-up is in transit. A new admission or a
changed included input still requires review. The receipt-only
`POST /api/workspace/confirm` returns the original acknowledgement or
closes a definitively absent submission ID. The browser retains its pending
envelope on the originating tab and root. If the user requests Top during
Send, the scheduler records it beside the pending envelope. The message
and its fingerprint stay unchanged. The composer passes the accepted
receipt to the scheduler even if the user has switched chats. The receipt
identifies the chat for the separate control. A lost acknowledgement still
requires confirmation and a rejected message cannot promote a later draft.
Top remains available while an earlier control request is pending. A later
response from the earlier action cannot replace the latest feedback.

The composer saves unsent text, attachments, settings and the selected chat
in browser session storage keyed by workspace root. Pending receipts stay
separate from editable drafts. A storage failure warns the user to keep the
tab open. New chats inherit only agent and model choices. **Edit and retry**
copies the failed prompt into an empty draft with its current options.
Managed drafts retain the selected reply ID, input revision and applicable
occurrence across a reload. A missing or changed selection requires review
before preview or submission. After acceptance, the next managed prompt
requires a fresh choice to include context or permit public search.

The direct composer uses the retained chat history to explain managed work
before a user submits a new message. It keeps drafts editable and allows
receipt confirmation while withholding new sends until the observed tail
has loaded. It needs no scheduler assets for this check. The host still
enforces ownership on every submission.

The application retains immutable inputs and acknowledgements in
`STATE/workspace-v2.sqlite`. One coordinator multiplexes graph drivers
over the OS state in `STATE/shared-v2/state/`. The effective configuration
is written privately to `STATE/shared-v2/effective-config.json`.
Invocation IDs scope checkpoints, corpus, bindings and inspection. Older
`STATE/invocations/ID/` journals remain readable at their original paths.
The workspace catalog supplies the configured options for each role. The
native `#models select` fields preserve the role bindings. Managed mode adds **Auto**
for roles with eligible providers. A missing pin requires an explicit new
selection. The server checks each role against the catalog, including location,
protocol, credentials and data policy. The standard GPT‑6.1 Sol Cloud option uses the
Codex subscription. The agent runner and OS verify the native account
and model before a turn. See `docs/guides/cloud-codex-default.md`.
The `--sim-haiku` launch flag overlays the local binding with the Haiku
preset with two slots. The composer and pinned invocation identify it as a cloud
stand-in. The adapter preserves the other role and narrows the original data
policy to the authorized destination for each simulated step.

The Options menu offers the configured public search provider for standalone
Simple and Research messages. The bundled launcher defaults to ChatGPT Search
MCP. Search and previous context are mutually exclusive. Documents pause
search. Selecting a workspace clears search for managed turns. The composer
shows the effective mode and the server validates and pins the choice to
the message ID. A hold can keep accepted work waiting for OS dispatch.
OS Monitoring identifies the pool, stage and owning process for each live
or retained MCP hold.

File and folder selection, drag and drop, and pasted images share attachment
validation and previews. A rejected batch preserves the previous selection
and blocks submission until the user reviews it. The browser converts raster
images to UTF-8 documents containing dimensions, sampled colors, a brightness
map and an encoded JPEG thumbnail. The ordinary document path accepts up to
64 documents totaling 128,000 bytes. It grants no filesystem access or native
vision capability. Reply formatting builds text nodes, tables, code blocks
and HTTP(S) links without interpreting raw HTML.

The workspace runs independent chats concurrently up to the OS bounds and
serializes turns within a chat. The managed application permits 64 immediately
waiting turns including Steer reservations, plus 4,096 live calendar turns.
A calendar turn retains its slot across activation, pause and rollover.
`WorkspaceStore.publish` commits a set of related turn changes and receipts
in one transaction. The host updates visible rows after the commit, so a
failed bulk expiry can be retried without orphaning a successor. A future
start does not block a subsequent independent turn. The OS retains its endpoint, pool,
worker and budget limits. Eligible queued entries restore in their original
order and within their original deadlines. Settled abandoned residents
release capacity through the OS. An uncertain effect retains its owner.
On shutdown, the coordinator stops promotion and drains active turns until
their individual cutoffs. A second interrupt requests cancellation. Uncertain
effects still block dispatch. The index reports that barrier and OS Monitoring
exposes the saved config and operation for offline recovery. Restore fails a
confirmed stopped turn without regenerating it once its holds have cleared.
The managed host may resume a verified pending Search reply through its
original checkpoint. It checks the operation, tool, process, send window
and result delivery before clearing the provisional uncertainty error.

`GET /api/workspace/os` reads the workspace-wide observation independently
of the selected reply or invocation. Each binding's `running_processes` joins
held inference slots with running processes and their live invocation owners
in the journal. A shared journal requires an explicit process owner. Waiters,
unconfirmed execution and retained holds stay out of this list. A binding
link opens the specific invocation and process without assuming its role.

Agent Monitoring uses the workspace index's active invocation per chat,
its waiting count and the compact `queued_invocations` preview. This works
beyond the paged history and avoids polling per-agent detail endpoints
for the whole list. Managed mode keeps all active drivers visible and
previews up to 64 queued turns across chats. Ordinary turns take precedence
in this list, then the nearest scheduled starts. The preview order has no
effect on priority or admission. The full calendar is paged separately.
The short invocation ID on a slot link refers to this same request. Selecting
a row joins the selected chat turn with its process and attempt records.
With scheduling off, the shared host uses reservation changes and the
process owner record to label held slots on active rows. It removes released
slots and rebuilds from the reservation journal if events have a gap.
It does not infer a slot from a model preference or a queued sibling.
The request summary and execution timeline distinguish the agent's outcome
from individual operation success. Missing records limit the diagnosis.
Expand **Automatic retries** to see which earlier attempt stopped, the
confirmed reason, the next attempt and its outcome. A shorter-response
retry keeps the same output cap. The view uses recorded operation IDs
within the selected invocation and never includes discarded reply text.
When Simple exhausts recovery at a confirmed output limit, the workspace
shows a fixed failure message with a suggestion to request a smaller section.
An invalid or repeated section that cannot be corrected has a separate message.
No partial answer or provider diagnostic is included in that message.
The scripted Chromium tests in `tests/test_ui_workspace_browser.py` exercise
both host modes, simultaneous slot owners, queueing, keyboard navigation,
history paging and live completion.

The workspace selects `ScheduledHost` when scheduling is enabled.
It supplies model Auto selection, per-step invocation, timing controls and
post-send Top. The host calls the same admission validation before a preview
or send. The authenticated loopback handlers delegate read-only decisions to
`POST /api/workspace/preview` and current status and actions to
`GET` and `POST /api/workspace/scheduler`. Operator controls require the observed
root and a turn revision. The scheduler annotates model choices with billing
class and disambiguates duplicate labels by binding. Expand a route in
preview or monitoring to inspect its quality bracket and any observed
Codex plan usage windows. The account panel includes the reader's time
zone and the effect of a missing or exhausted window on Auto and pins.
The model picker shows named quality tiers.
Repeats require a finite occurrence count or **Until cancelled**. A schedule
edit changes timing for an eligible future occurrence and later repeats.
The preview distinguishes the display zone from the series zone.
Controls name the occurrence when later repeats remain. Cancelling a
series also requires confirmation.
The scheduler validates the observed revision and protects claimed and
dependent work. Completed summaries
use the finish time. The full receipt keeps submission, scheduled start and
per-step projections separate. An Auto badge shows the current service level.
The calendar passes a custom elapsed interval in whole minutes. For an early
cancellation the transcript distinguishes a withdrawn occurrence from the
end of the series. Chat-wide Top serializes all outstanding turns under
the same workspace lock. Chat responses in either mode copy nested fields so
in-process view consumers cannot change accepted model choices or result
labels. A follow-up inherits both prior input and answer restrictions. The
monitor separates waiting for that reply from waiting for a ready step.
When linking a repeat, keep the observed occurrence number, ID and input
revision together. A change to the occurrence requires an explicit new choice.
The direct host leaves managed rows to their original owner, including links
that need a managed answer. See `docs/modules/scheduler.md` for the adapter and monitoring assets.
See `docs/guides/ui.md` for usage and
`docs/temporary/proposals/2026-11-16-chat-workspace-design.md` for the design.

### Coding console

Without machine preferences, the preset uses Haiku workers/Codex seniors with one worker/slot.
Machine defaults (`docs/guides/configuration.md`) replace local serving settings for plain UI launches. The launch footer displays the effective model, location/protocol, context, slots, workers
and sprint limit. Opt-in local_strata_profile preparation runs before saved-run
restoration and HTTP serving; startup failure prevents opening an unusable UI.
serve closes its owned provider on normal exit, Ctrl+C, SIGTERM/SIGHUP and later
startup errors, restoring prior signal handlers. Strata's process-death watcher
covers uncatchable termination. Reused runtimes are never adopted; see the
launch lifecycle and bounded drain (`docs/guides/launching.md`).
Every Start run creates fresh state. A custom config preserves its grants/providers.
Snapshot viewing makes no provider requests. Endpoint testing offers explicit
cloud/local/buffered timing profiles and an on-click warm-up using an ordinary
bounded query. Probes serialize with launches/resumes; unknown probe state remains
a blocker across UI restart. See endpoint testing (`docs/guides/endpoint-testing.md`). Picker observations are not acceptance.
Probe scheduling declares the endpoint protocol, not guessed physical placement;
the original run-wide data policy still blocks disallowed or unknown locations.
Paused/interrupted runs show Resume with inline optional instructions. One click
submits the run; no process selection or reconciliation form is required.
POST /api/resume {id, text?, request_id?, process_id?} accepts a durable request
and reopens that run in the background. process_id supports the older inspector
control. Reusing request_id with the same input returns the same acknowledgement;
changed input is rejected. Pending requests restore after server restart, including
the gap before metadata save and activation before execution. Progress is projected
as Resuming until the agent activates work. Unsupported recovery is a plain error.
Direct file:// previews have no loopback API; use the server's HTTP URL. Resume
reloads the saved config (or matching --config for attached --state), suppresses ambient capacity overlays, keeps the run
ID and serializes launches/resumes under one manager lock. Saved authority, budgets,
deadlines and cancellation apply; agent compatibility and OS effect preparation
run before continuation. Background rejections remain inspectable; history/Save retain requests, outcomes and steering.
UI --sim-batch N (1..16) applies only to this TestUI instance's new configurations.
CLI, project selection, Start, display and saved config share the validated overlay.
Missing/blank simulation credentials retain an ordinary exportable startup failure.
--sim-inference reveals three modes before Start with validated per-run TPS, batch,
bug rate, seed and timing controls. Normal omits simulation config/client changes;
ordinary launches hide the controls and send the original payload. An active mode's
batch overrides --sim-batch for that run. Progress/incidents are separate from real
provider costs; live/saved inspection retains the same facts. See the
simulator module (`docs/modules/inference-simulation.md`) and usage (`docs/guides/sim-inference.md`).

Activity paging/labels share the resolved OS tuning (`docs/guides/os-tuning.md`) in
live and saved views. Resume text bounds are enforced by the canonical server
definition; the client retains rejected drafts without an independent fixed cap.

## Principles to preserve

- Failed launches keep identity, exact inputs/errors and exportable evidence.
- Linux/WSL backend paths must not become Windows paths.
- Selecting a project must not overwrite unrelated existing source.
- Reporting observes durable state without controlling or replacing it.
- Memory / context is read-only, uses existing record/artifact endpoints, and works offline.
- Simulation never mutates environment/defaults/old state or bypasses Git/task policy.

## Verification and related reading

[UI](../../tests/test_ui.py), [frontend wrapper](../../tests/test_ui_frontend.py)
and [browser logic](../../tests/ui_start.test.cjs).
The [workspace integration](../../tests/test_ui_workspace.py) exercises role
selection, the loopback routes, live and finished inspection, deduplication and
restart using the real OS with scripted inference. The
[browser tests](../../tests/test_ui_workspace_browser.py) cover draft isolation,
receipt confirmation, attachments, queue transitions, reply formatting,
narrow screens and failure inspection with scripted providers.

UI guide (`docs/guides/ui.md`) · Project guide (`docs/guides/projects.md`) · Inspection (`docs/modules/inspection.md`).

After a fix/feature, update this guide and all affected docs/settings/navigation,
then record actual verification in `development-docs/FIXES.md`.
Follow documentation maintenance (`docs/maintenance.md`) in the same task.

Live and saved views project retry, diagnosis, resource and progress evidence
from the same records. See `docs/modules/inspection.md` for the projection contract.
