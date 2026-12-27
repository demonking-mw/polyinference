# Endpoint admission and provider adapters

- [Optional context preparation](context.md)
- [Bounded OS model retries](retries.md)
- [Optional application inference simulator](inference-simulation.md)

Raw inference and native tool-using jobs have different wire/effect behavior and share bounded admission.

| File | Responsibility |
| --- | --- |
| [src/polyinference/runtime/inference.py](../../src/polyinference/runtime/inference.py) | Size-aware admission and durable reservations, prepared HTTP payloads, provider normalization, input counting and completion/usage/error facts. |
| [src/polyinference/runtime/inference_stream.py](../../src/polyinference/runtime/inference_stream.py) | Incremental UTF-8/SSE framing, provider terminal assembly and meaningful-progress facts without delivering partial output. |
| [src/polyinference/runtime/codex.py](../../src/polyinference/runtime/codex.py) | Native app-server stdio jobs, broker callbacks, read-only input verification, bounded telemetry and optional query proxy. |

## Interface and ownership

HTTPInference supports chat/Responses/Anthropic/Gemini protocols. CodexAppServer
uses registered application schemas/instructions and explicit brokered tools;
CodexProxy forwards query-only work to a separately installed service.
A subscription-only app-server job checks the ChatGPT account and confirms the
configured model and native OpenAI provider before the turn. The child does
not receive inherited OpenAI or Codex API keys. The ordinary native path
retains its existing authentication behavior.
HTTPInference.count_input optionally posts the exact prepared raw body to an explicitly declared
same-provider counting route. Response size/type/deadline are bounded, redirects remain disabled,
and failures retain conservative measurement provenance. No generation is issued or charged. See
context measurement (`docs/guides/context-measurement.md`).
HTTPInference.recover_operation retrieves a Responses result only with a retained
response ID, verifies its identity and terminal state, and applies normal output
validation. Lookup failures and unknown status preserve uncertainty. Resume bounds
polling to the original deadline and at most 30 seconds per operation. Synchronous
chat/Anthropic/Gemini requests without recoverable handles, and unknown native jobs,
do not gain automatic termination proof. No new generation is submitted by lookup.
The same reply limit check applies after a lookup and when reopening a
saved response. A completed, over-budget reply is a known failure. Resume
can release its slot without delivering text or making another model call.
Managed recovery checks the selected route's original output allowance.
terminal_call is the cancellation-safe invocation helper for opt-in operation-aware
HTTP adapters: retrieve terminal evidence even when cancellation handling raises.
Default HTTP/native invocations retain their original path. The application-owned
simulator (`docs/modules/inference-simulation.md`) supplies pacing/fault policy; generic Admission
has no simulated TPS, Haiku scheduling or coding semantics.

Optional endpoint.lifecycle explicitly selects SSE or buffered transport. SSE is
implemented for Anthropic/chat/Responses with bounded UTF-8 event assembly,
first-output and output-idle watchdogs; pings do not extend them. Complete terminal
metadata remains mandatory. Missing terminals retain unknown physical execution;
transport class and lifecycle stage survive in diagnostics. Buffered mode makes no
incremental progress claim. Absent lifecycle keeps legacy timeout semantics.
See profiles, retry policy and testing (`docs/guides/endpoint-testing.md`).

Telemetry buffers, adapter error/body caps, shutdown/status polling, API version
and progress precision use central OS tuning (`docs/guides/os-tuning.md`). Standalone
helpers and kernel-created primary/fallback clients share the canonical defaults.

## Principles to preserve

- Known-unsubmitted, confirmed stopped and unknown execution are distinct facts.
- A rate limit or temporary outage can use bounded retries. An explicit
  `insufficient_quota` or `billing_hard_limit_reached` code stops the request
  on HTTP 429, a structured provider error in HTTP 200 or a stream error.
  A failed response with reported usage retains those counts. Recognized
  structured refusals and policy stops also end the request.
- A later success marker cannot erase a streamed cutoff or refusal. The
  chat and Responses adapters preserve refusal evidence without copying
  the refusal text. A closing event must still establish termination.
  A malformed choice, delta or message block ends the local read with
  termination unknown. Partial output stays private and the reservation
  stays held across restart. Check the type of chat text and completion
  reasons before treating empty values as absent. Chat accepts empty or
  null text, a null closing delta and a separate usage-only frame.
  In Responses, a completed wrapper cannot override incomplete details or
  an unfinished message in the output list. The same check applies on
  retrieval. A provider may omit an individual message status.
  A reply mixed with an unsupported client function request must be
  rejected before any text can become an agent decision.
- Incomplete/unusable output retains diagnostics/usage; native invalid output is distinct from provider/RPC rejection, without application recovery policy.
- Native permissions and observed source views matter more than prompt promises.
- Cloud AgentJob timeout behavior follows cloud_agent_timeout_interrupt: default false disables native stdio/proxy endpoint interruption; the kernel warns once and retains the same live task. True enforces the endpoint timeout. Original deadlines/cancellation remain hard.
- Bound streaming telemetry without losing terminal/tool evidence.
- Cloud inference has no OS per-call token cap; native provider completion is distinct from cumulative usage.
- Local completed overages retain complete output as CompletedBudgetExceeded, without smaller-response replay.
- Local raw adapters submit the canonical output cap; strict native enforcement requirements reject.
- Provider token/GPU scheduling is outside the OS.

Fixed-route admission scans both ordinary and finishing lanes for fitting
requests. After three younger token-fit bypasses, protect the oldest
qualified waiter while existing owners drain. Kernel-owned native jobs retain
the reservation until the result and release commit together. A durable
terminal reply lets startup finish accounting and publication without
resubmitting. A stopped job with a verified violation confined to its disposable
input directory follows that receipt path as a non-retryable failure. Reported
usage is retained and generated text is suppressed. Acceptance cases and the
remaining managed scheduling proposal
are in `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md`.

## Verification and related reading

[Endpoints](../../tests/test_endpoints.py), [Anthropic](../../tests/test_anthropic.py),
[native events](../../tests/test_native_events.py) and [output limits](../../tests/test_output_limits.py).

Provider setup (`docs/guides/providers.md`) · Runtime boundary (`design-docs/simplified-os/RUNTIME_BOUNDARY.md`).

After a fix/feature, update this guide and all affected docs/settings/navigation,
then record actual verification in `development-docs/FIXES.md`.
Follow documentation maintenance (`docs/maintenance.md`) in the same task.

## Local reasoning budgets

With an explicit local Chat Completions endpoint, an operator can opt in to
`reasoning_budget_tokens`. The request includes the smaller of the configured
value and half its selected output allowance, rounded down with a one-token
minimum. A provider can use that budget to leave space for the response.
The overall output cap and per-attempt reservation remain unchanged. Managed
request sizing counts the additional numeric field before granting a lane.
This extension is omitted by default. Native cloud effort settings are separate.

## Integrated reliability branch (2026-10-26)

Raw prepared payloads forward an explicitly requested temperature, including SSE
and operation-aware adapter paths. Endpoint.supports_temperature rejects unsupported
requests. A `ModelQuery.temperature` of `null` leaves the field out of the provider
body. Results retain requested/sent settings; provider-effective values may
remain unknown. Native turns use Endpoint.reasoning_effort and readable task inputs;
application instructions enter developerInstructions while native safety/broker
restrictions, immutable views and rolling event retention remain enforced.
