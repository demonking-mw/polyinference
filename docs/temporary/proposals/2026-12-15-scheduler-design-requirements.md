# Scheduler design requirements

25 December 2026 · Product decisions for the combined scheduler release

This revision supersedes the 15 December pilot scope and the older scheduling
and routing policies on feature/sch (059c5ce plus its 16 December R5 clarification).
The earlier implementation, queue selection, MCP, OS and process policy notes
remain engineering references. The combined implementation is documented in
`docs/modules/scheduler.md`. This note records the requirements. See the
qualification log and `development-docs/FIXES.md` for evidence and limits.

## Decisions from the product review

* **1–5 · Scope and ownership.** Maximize useful throughput with responsive
  synchronous service. Ship fixed batches, live arrivals, scheduled work and
  browser controls together. Support general programs, independent of the coding
  application. Enable scheduling by default. Keep one low-profile debugging
  switch for direct execution and keep implementation in the scheduler package.
  Use narrow integration hooks only where a host owns an action. Make the
  algorithm replaceable without burdening normal users with plugin management.
* **6–10 · Feedback and fairness.** Programs declare time sensitivity and users
  may override it. Low, Mid and High are asynchronous. Top requests immediate
  preemption of competing asynchronous work at the next safe checkpoint. Show
  a distinctive Top indicator. Order eligible Top requests by arrival at Top,
  including promotions after Send. Preserve order through restart. Auto is the
  default. Use short service bursts followed by genuine blocking waits as the
  analogue of yielding for I/O, and sustained service to identify bulk work.
  Reserve Top for a user request or a program declaring synchronous work.
  Never promote a busy loop for polling. Give agents fair turns, then rotate
  their eligible threads. Every thread should progress when capacity returns.
  Continuous Top demand can delay asynchronous service indefinitely. Never
  kill a live effect to simulate preemption.
* **11–12 · Timing.** Keep capacity productive until scheduled work becomes
  ready. Anticipate future demand without reserving idle workers or devices.
  Aim to meet soft finish targets. Preserve existing hard limits, report misses
  and enforce explicit cutoffs. Never renew those limits after a restart.
* **13–18 · Placement.** Auto routing is deterministic. Support multiple cloud
  providers and accounts and multiple local nodes with different models.
  Model requirements and explicit pins constrain every choice. Models within
  a bracket are interchangeable. Fidelity is a bracket constraint, with no
  strength ranking within a bracket. Time sensitivity drives urgency. Treat local and
  prepaid monthly access equally. Minimize metered use subject to model
  requirements and soft deadlines. A deadline takes precedence over cost
  within authorized spending limits. Wait if all applicable five-hour, daily,
  weekly, monthly or other windows recover soon enough. Reserve quota only
  for high-importance scheduled work. Add reasoning effort and token sizing
  after the basic policy, respecting provider and caller constraints.
* **19–23 · Experience and recovery.** Keep chat controls small, including a
  one-click Top action for the chat's outstanding processes that works after
  Send. Put detailed decisions, waits, provider capacity and deterministic
  timing estimates in monitoring. Users can pause, resume, reprioritize and
  cancel through the UI, CLI and SDK. Recover across crashes and exercise
  restart at each transition, especially after dispatch and before receipt.
  Support both a persistent workspace server and a standalone background
  runner. Check for overdue scheduled work whenever either starts. Restore
  due work once without duplicating occurrences or ignoring expiry.
* **24–28 · Qualification.** Deliver without requiring a new percentage
  improvement gate. Compare against direct mode using the same inputs.
  Test ongoing assignments, scheduled routines and spontaneous interruptions
  for medicine, programming, finance, management, teaching and bilingual
  editing. Measure scheduling latency separately from provider time to first
  token and optimize if comparable. Baseline is local MCP 28b3f41. Keep MCP
  debugging separate. Check compatibility, budget integrity, recovery and
  realistic provider behavior. Report simulated and live evidence separately.

## Goal and scope

Finish more objectives on time with the same capacity and spending limits. An
objective counts once, when its result meets the application's acceptance
criteria for the submitted inputs. A model reply, a successful tool call or a
completed subtask can demonstrate progress without satisfying the objective.

One coordinator serves fixed batches and ongoing work through the CLI,
SDK and browser. Work may become ready
at different times. The requirements cover model calls, MCP tools and
ordinary program steps, including workflows that need no inference.

**Decision order.** Preserve permissions, execution integrity, mandatory quality
and resource limits in every case. Within those constraints, prioritize synchronous Top work, meet soft
finish targets and maximize useful throughput. Prefer lower cost when the
other requirements are met.

## Responsibilities

| Owner | Decisions |
| --- | --- |
| Application | Defines objectives, dependencies, readiness, acceptable models, checkpoints, recovery choices and how to verify success. |
| Scheduler | Uses OS observations to decide which individual process should run, wait or yield. It can request a pause. |
| PolyInference OS | Chooses an authorized route, enforces limits and permissions, dispatches work, records outcomes and confirms which resources are free. |
| Inference provider | Controls generation, batching, device execution and any supported session or interruption features. |

## Must-haves

### R1. Use available resources productively

Track worker occupancy, local and cloud inference, MCP capacity and exclusive
access to shared tools or files separately. When a blocked process occupies a worker
that independent work could use, free that worker if the OS can do so safely.
Keep any resources still required by an in-flight operation. For example, a
native callback may still need the reservation for its parent model call.
Waiting for user input must consume no new inference.

### R2. Balance urgency and fairness

Rank ready processes by objective importance, time sensitivity and time spent
eligible but waiting. Preserve earned waiting time through suspension and
restart. Give competing agents fair turns even when one creates many
children. Protect work needed to finish or release resources. After a finite
burst, every still-eligible objective must make progress when capacity returns.

### R3. Respect time windows

Distinguish the earliest start, desired finish, cutoff for new requests and
hard expiry of the objective. A finish target guides priority. A send cutoff
stops fresh requests and retries. Keep collecting earlier replies and allow
their use under the original authority while the objective remains open.
Allow preparation before an action window without holding idle capacity.
Expire unsent work even behind a blocked predecessor. Report a missed window
without sending a replacement. A hard limit on when an external action takes
effect requires enforcement by the destination.

### R4. Preserve model choice and quality

Support a specific model, an approved model set and automatic selection (Auto).
For each new step, check the application's qualifications, user restrictions,
context size, required tools, modalities, output format and session compatibility.
Prefer a choice that leaves other ready work a viable route. If a required
model is busy on every permitted account, wait or expire. Retries, cooldowns
and restarts must preserve the permitted choices. The application decides
whether a poor result warrants an authorized escalation or an alternative
workflow. A deadline must never lower a mandatory acceptance threshold.

### R5. Account for quota, cost and budgets

Enforce shared account windows, request and token rates, concurrency limits
and local capacity independently. Multiple names for one account or device
must not multiply its allowance. Support a cumulative objective budget across
children, repairs, retries and recovery, alongside process and run limits.
Allow separate limits for background work. A quota reset cannot release a
resource still occupied by an earlier attempt.
Protect scarce quota only for high-importance scheduled work. Respect all
active windows and provider cooldowns. If availability is unknown, defer or
use an explicitly authorized conservative allowance. Show estimates separately
from enforceable limits. Waiting and restarting cannot renew a budget or deadline.

When feasible routes protect ready work equally, consider the opportunity
cost of using each subscription. Favor allowance likely to expire unused
over occupying local capacity or drawing on a scarcer subscription that
later work may need for its model coverage.

### R6. Follow workflow dependencies

Run independent steps concurrently when permitted. A dependent step must use
the required result and input revision. If a prerequisite fails or is cancelled,
report the blocked dependency and let the application decide which dependent
work to cancel or revise. Reconsider waiting work when an input, resource,
approval, quota or timer changes. Tool and host steps must be able to proceed
without an inference allowance when they require no model call.

### R7. Pause, resume and cancel safely

Acknowledge suspension only after the OS confirms a safe checkpoint and
identifies the resources released. Let non-interruptible work finish under its
original limits. Preserve completed results, queue position, session constraints
and outstanding obligations across resumption. Cancellation must stop new
work while allowing necessary cleanup and collection of outstanding results.

### R8. Bound overload and contain failures

Bound incoming work and queues. Distinguish temporary pressure from permanent
incompatibility. Give callers an explicit wait, rejection or expiry outcome.
Bound steps, calls, retries, tokens and elapsed time. Applications identify
unproductive loops. Restrict retries to safe, authorized attempts. When a
provider repeatedly fails, suspend new requests there until a controlled
check confirms recovery. A single invalid request must not block unrelated
work. Keep demonstrably independent work moving during recovery.

### R9. Recover without repeating external actions

Recognize repeated submissions by identity and reject changed inputs under
the same identity. After interruption, distinguish known-unsent work, recorded
results and operations that may have reached a provider. Reuse verified results
once per logical step. Retain conflicting claims until evidence resolves an
uncertain operation. A timeout, cancellation request or lost connection alone
cannot establish that an external action stopped.

### R10. Keep inputs and authority isolated

Preserve the accepted input revision, workspace, credentials, grants, data
classification and location restrictions throughout execution. Derived prompts,
summaries, tool arguments and results inherit their sources' restrictions.
Use only approved provider access methods. Check permissions before any
external transfer, including token counting.
Fail safely when the source or permitted destination cannot be established.

### R11. Explain decisions and support intervention

Before submission, offer a preview that contacts no provider or tool.
Show eligible models and destinations, unknown or unsupported limits,
priority, permission to use reserved quota, spending class and time windows.
Make clear what still needs verification at dispatch.

Show every submitted objective in one authorized view, including requests
that have no process yet. Explain the current blocker, whether anything
was sent, queue age, time spent eligible, last meaningful progress, next
known event and safe actions. Make each authorized result available as it
finishes. Current state must supersede old queue messages. Explain priority
and route decisions. Keep queue lengths, usage, cost and failure rates
available in details without exposing private inputs or credentials.

Authorized operators can adjust future priority, request a pause, cancel
queued work or reconcile an uncertain outcome. Distinguish requested actions
from confirmed results and show what remains in flight.

### R12. Keep scheduling optional and replaceable

Use the same process controls across agent types. Scheduling must require no
coding workflow or particular provider. Preserve existing direct execution
and saved work. If the scheduler becomes unavailable, prevent fresh managed
starts until ownership is restored and keep collecting evidence for work
already in flight.

## Definition of success

Compare the current runner and scheduled execution with identical inputs,
arrival times, deadlines, model choices, capacities, quota conditions, budgets
and acceptance checks. Use a fixed observation period and the same mix of
urgent and routine objectives. Define acceptance before each comparison
using the expected answer, a validator, a check or a verified tool receipt. Evaluate flexible model selection separately
so a model change cannot account for an apparent scheduling gain.

| Test | Required outcome |
| --- | --- |
| Contested workload · R1–R3 | At least one additional objective passes acceptance by its deadline, with no decrease in accepted routine objectives in the comparison workload. All mandatory checks pass. |
| Timed action · R3, R9 | Verify no early or expired submissions. When a reply arrives after expiry, distinguish a closed send window from an expired objective, preserve the original outcome and confirm the action occurred at most once at the destination. |
| Independent demand · R1, R6 | With two workers, one occupied local GPU and a second local request waiting, an independent cloud question returns an accepted answer before the GPU is released. Repeat with a blocked MCP tool and an available model. |
| Fairness and overload · R2, R3, R8 | A workflow with many children cannot monopolize service. Expired unsent requests free queue space even after restart. Once a finite burst drains, no eligible objective remains stranded. |
| Model and budget integrity · R4, R5 | A flexible request leaves the only eligible model available to a pinned request when another permitted route is free. No unauthorized substitution, duplicate charge or dispatch above an enforceable limit occurs, including across resets and retries. |
| Objective budget · R5, R8 | Split one objective into multiple steps and retry one step. Verify every attempt counts toward the same objective limit after restart and an independent objective can still use its remaining allowance. |
| Interruption and recovery · R7–R9 | Pause routine work, serve urgent work and resume after restart. Lose a tool reply after an external write. Verify one action at the tool, an accepted resumed result, independent progress and a visible recovery path for conflicting work. |
| Input integrity · R6, R10 | Concurrent workspaces using identically named files receive results for their own accepted revisions. Public-only destinations receive zero protected content, including derived text. |
| Control and compatibility · R11, R12 | Preview without external calls. Explain a blocked request and act on it before a process exists. Retrieve a completed answer while another objective waits. Show pending and confirmed actions distinctly. Existing direct execution and supported MCP behavior pass their regression checks. |

### Measures to report

Count distinct original objectives. Keep failed, expired and unfinished work
visible. Report urgent and routine results separately so gains in one group
cannot conceal losses in the other.

| Measure | Definition |
| --- | --- |
| Useful throughput | Accepted objectives divided by elapsed time. |
| On-time success | Objectives accepted by their deadline divided by all submitted objectives with deadlines. |
| Responsiveness | Time to first useful result, median, 95th percentile and maximum ready wait, and longest gap between verified milestones. |
| Efficiency | All attempts, tokens and attributable cost per accepted objective, including failed work. Report premium quota separately when measurable. Mark unknown costs as unknown. |
| Reliability | Accepted resumptions out of all interrupted objectives, failure and expiry counts, duplicate actions, unresolved operations and their remaining holds. |
| Utilization and overhead | Busy and avoidably idle time by resource, scheduling time and delay from resource availability to actual dispatch. |

## Interactive requirements

These ship alongside the fixed-batch path.

* Let an authorized user add a bounded request to a running batch, such as
  a quick question during a long review. Preserve existing commitments,
  limits and deadlines. Give an explicit receipt or rejection.
* Distinguish correcting unsent work, steering a running request, continuing
  from its answer and starting independently. Show which version ran. Keep
  an unapplied draft and require explicit consent before turning a correction
  into another request that could incur cost.

## Limits

Distributed coordination, learned routing, provider-level hardware management
and mid-generation migration are separate capabilities. No service-time
guarantee applies under sustained overload or permanent provider failure.
