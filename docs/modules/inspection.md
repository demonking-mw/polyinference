# Inspection, snapshots, history and costs

Projections expose OS facts and coding history, sharing one diagnostic snapshot format.
The run toolbar exposes Resume and an optional instructions field for paused or
interrupted execution. Clicking submits a run-level request immediately; internal
process choice stays in the agent. Drafts and stable request IDs survive a lost
acknowledgement and page restart. Progress shows Resuming during preparation and
plain failures when recovery is unavailable. The advanced process drawer retains
its explicit process control. Duplicate sends and stale replies are guarded;
refresh preserves typed text. Offline snapshots cannot submit operator signals.

| File | Responsibility |
| --- | --- |
| [src/polyinference/snapshots.py](../../src/polyinference/snapshots.py) | Shared live/saved readers, process/node detail and version-2 snapshot serialization. |
| [src/polyinference/history.py](../../src/polyinference/history.py) | Completion/failure/resume archives and 30-day managed archive pruning. |
| [src/polyinference/ui_os.py](../../src/polyinference/ui_os.py) | Generic OS projection from a durable journal snapshot. |
| [src/polyinference/ui_agents.py](../../src/polyinference/ui_agents.py) | Coding task/verdict/review/acceptance projection. |
| [src/polyinference/ui-monitor.js](../../src/polyinference/ui-monitor.js) | OS/Agents monitors, record/artifact drawers and live/saved rendering. |
| [src/polyinference/costs.py](../../src/polyinference/costs.py) | Approximate provider/API-equivalent cost estimates and aggregation. |

## Interface and ownership

The general-agent workspace's OS Monitoring view combines records from all
invocations in its state root. It shows the launch configuration's capacity
once, active reservations and waiters, and retained holds separately. Usage
comes from provider token reports in retained effects. Native cumulative
reports use the highest retained total per invocation, binding and provider
session. Unreported submissions and unreadable journals are shown separately.
External workloads, account quotas and hardware utilization require their own
authoritative source. Workspace monitor reads skip event history. Agent
Monitoring keeps the per-invocation process inspector for pinned bindings and
observed attempts. A generic paused process does not establish preemption.

In V2 the request outcome comes from the selected turn and invocation.
Successful operations alone cannot establish a completed answer. The chat
link pins the request. The monitor joins the matching chat turn to show
the submitted text, document names, context reference and model choices.
The process model shows the selected primary. Physical attempts retain
the revision reported by the provider, including any fallback model.
It labels missing inspection or chat data and distinguishes recorded errors
from unknown causes. The timeline, request details and resource records
start folded and retain their open state during refresh. OS Monitoring
links recent issues to individual requests. Recent outcomes cover only
the loaded index, while OS totals cover the observed workspace journals.
See `docs/modules/ui.md`.

UI Save and automatic archives use the same serializer. Records/events share
a read transaction; checkpoints/artifacts are separate reads. Costs are diagnostic
estimates, not provider billing or subscription allowance.
Repository UI facts separate ancestry, private/dirty source, recorded publication
and accepted contributions. Legacy merged fields prove no contribution; saved
snapshots retain their original evidence and use the same cautious rendering.
Schema-v2 snapshots also retain physical inference attempts, response-repair
windows, worker exceptions/recovery lineage and progress observations. The UI
shows the last worker progress observation; its novelty heuristic does not
certify correctness. See progress policy (`design-docs/implementation/PROGRESS_MONITORING.md`).
The agent projection includes bounded worker-state views and the same canonical
physical-attempt/kept-source quality metrics in live and saved data. Native jobs,
raw generations and full product acceptance remain separate quantities; see
qualification (`docs/guides/qualification.md`).
Direct effectful native jobs count once even without response-retry attempt rows;
per-task summaries retain bounded lineage, resource and identical-query metrics.

Journal retention and activity pages use resolved OS tuning (`docs/guides/os-tuning.md`)
instead of independent constants. Live/offline activity paging shares the resolved
page size; old snapshots derive it from their retained visible event sequences.
Saved old events are not reconstructed; unbounded
retention affects future events only.

## Principles to preserve

- Separate process completion, verdict, senior acceptance and project completion.
- Distinguish live, historical, missing and pruned evidence.
- Snapshots contain artifact bytes, not private Git stores or a restorable backup.
- Observer/archive failures never replace primary outcomes.
- Memory / context reads original/prepared views and receipts by exact operation identity.
- Show serialized bytes/ceiling, input tokens/provenance and output reserve separately; label native hidden context as unmeasured.
- Retry roots/outcomes group attempts; compaction helpers never replace caller input.
- Node prompts label their origin, retain originals and separate native transport observations.
- Load artifact text on demand; discard stale reads/errors after navigation or close.

## Verification and related reading

[OS monitor](../../tests/test_ui_os.py), [agent monitor](../../tests/test_ui_agents.py),
[history](../../tests/test_history.py), [costs](../../tests/test_costs.py) and [frontend](../../tests/ui_start.test.cjs).

Archives (`docs/guides/archives.md`) · Memory inspector design and coverage (`docs/temporary/incidents/2026-10-20-context-inspector-design.md#os-memory-context-inspector`).

After a fix/feature, update this guide and all affected docs/settings/navigation,
then record actual verification in `development-docs/FIXES.md`.
Follow documentation maintenance (`docs/maintenance.md`) in the same task.

Cloud lane token capacity is labeled provider-managed; its visible-input reservation is not shown as a token ceiling. Native cloud harnesses retain that policy even on the local worker binding.
