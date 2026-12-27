# Bounded OS model retries

Generic safe inference retry and smaller-output adaptation filter eligible failures before application escalation.

| File | Responsibility |
| --- | --- |
| [src/polyinference/runtime/model_retries.py](../../src/polyinference/runtime/model_retries.py) | Durable retry chains, delayed attempts, authorization, output feedback and effective-outcome projection. |
| [src/polyinference/runtime/model_fallback.py](../../src/polyinference/runtime/model_fallback.py) | Binding-wide availability routing, alternate intents and trusted native continuation. |
| [src/polyinference/runtime/retry.py](../../src/polyinference/runtime/retry.py) | Registered response validation, physical attempt records and bounded caller replacement windows. |

## Interface and ownership

Every extra submission has a linked intent/reservation. Backoff and Retry-After
respect original deadlines/budgets; replay follows retained effective outcomes.
The OS-native allowance precedes InferencePolicy.additional_retries. Durable
source/counters distinguish native from caller permission. Both share the root
logical deadline and retry allowance across output adaptation. A new application
recovery still has its separate existing authorization; it cannot alter old intents.
One consenting generation-only unknown may be isolated with its physical holds;
replacement requires free capacity and another unknown stops the chain. See
profiles and limits (`docs/guides/endpoint-testing.md`).

Retry backoff/shrinking factors, error previews and status-recovery timeout use
central OS tuning (`docs/guides/os-tuning.md`). Original deadlines and no-blind-replay policy remain. Completed local overages are
CompletedBudgetExceeded, not output adaptation; cloud per-call token caps are provider-owned.

## Principles to preserve

- Never blindly retry uncertain execution or effectful native jobs; trusted terminal
  thread continuation preserves completed receipts.
- `NativeWorkspaceViolation` ends the attempt. Retry, fallback, response repair
  and linked model recovery require a recoverable outcome. A later independent
  authorized operation gets its own native input directory when it uses scratch.
- OS retry allowance is distinct from explicit application recovery allowance.
- Remeasure feedback; preserve routing, grants, trust, limits and finishing reserves.
- A crash can separate a committed shorter-response result from the retry
  outcome projection. Match the issued operation, previous result, scope,
  deadline and receipt before replay. A settled result consumes no more
  capacity. Every unfinished attempt still passes the ordinary send guards.
- Grammar repair/task decomposition remain caller policy. Generic smaller-output
  feedback limits visible response bytes while preserving the caller's declared protocol (FIX-0085).
- For a confirmed cutoff, the first suggested byte target is the smallest of
  `smaller_response_bytes`, `max_output_bytes` and one byte per token of any
  known attempt limit. Later targets shrink by `response_shrink_divisor`.
  This heuristic changes only the instruction. Every actual cap still applies.
  When the caller's protocol allows parts, the instruction asks for a single
  short part and gives a line target as well as a byte target. It assumes
  about 48 bytes per line and asks for at least one line. These are sizing
  hints for the model. The runtime never splits an incomplete reply itself.
  Feedback contains generic instructions and numeric limits only. Its public
  label keeps a public request usable. All original data labels and required
  parts survive, even if the caller already used the feedback part ID.
- In default managed execution a confirmed failed model query offers the
  scheduler a checkpoint before a retry. The OS can release the worker
  while the retry waits for its timer or other eligible work. It still
  enforces the original timer, time limit and cancellation on return.
  A second debit is required at transport. Unknown effects, active calls
  and native sessions keep their existing settlement requirements.

## Verification and related reading

[Retry regressions](../../tests/test_model_retries.py), [output limits](../../tests/test_output_limits.py)
[incident recovery](../../tests/test_incident_fixes.py) and
[managed crash recovery](../../tests/scheduler/test_scheduler_recovery.py).

## Registered response validation

`runtime/retry.py` adds caller-registered response validation, durable physical
attempts and an optional owning-agent replacement window. `inference_retry` is
coding-app configuration; bare RuntimeConfig processes retain their existing
transport retry flow. Confirmed malformed replies consume this response allowance;
exhaustion does not restart it through ModelRetries. Transport/output recovery
retains its separate existing guards. Unknown effects are never blindly retried.
Physical attempts share model-call, token and inherited recovery accounts.

Physical-attempt indexes retain admission ownership across restart. Prepared
bookkeeping is not termination evidence. If a later response-repair attempt is
unknown, an older completed root response cannot settle it; explicit provider/host
reconciliation is required and releases only attested physical holds.

Interruption while waiting for a response replacement preserves the prior settled
physical receipt and any accepted replacement. Replay can continue that bounded
repair without resubmitting the completed attempt or charging it again.

Inspect `inference-attempt/<operation>/<index>` for physical outcomes and
`retry/<operation>` for the replacement window. `offer_retry` accepts only the
owning process, preserves required context pins, role/phase/schema/grants and
cannot expand context authority. Without an accepted replacement, the bounded
retry uses the original request. This response policy is distinct from transport
retry and worker grammar correction; see agent settings (`docs/guides/agent-reliability.md`).

`register_response_repair(schema_ref, callback)` optionally installs a synchronous
owning-application feedback builder. The waiting record is durable before it runs;
the existing deadline/window and `offer_retry` authority checks still apply.
Callback errors are separate diagnostics and cannot change an execution outcome.
The coding agent pins bounded validation feedback and the current phase, retaining
all required inputs. No extra model call or recursive repair allowance is added.

Optional endpoint `retry_model` adds one availability attempt charged to original
physical accounts. Its durable main-probe/seven-call policy and same-thread rules
are in the fallback guide (`docs/guides/model-fallback.md`) and
[regressions](../../tests/test_model_fallback.py). The OS chooses no model by default.
