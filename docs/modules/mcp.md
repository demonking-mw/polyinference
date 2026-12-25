# MCP tools for PolyInference processes

Matched request/response control stages retain an immutable completion
record under `mcp/completion/`. The chat host uses the owning process to
count setup, discovery and status replies on the right invocation. A
notification adds no completion record.

The standard installation includes the `mcp` extra. Enable `runtime/mcp-tools`
version `1` with built-in web search or a RuntimeConfig `mcp` block. An empty block enables the
process-bound interface for local capabilities. A populated block also allows
outbound MCP tools over stdio and Streamable HTTP `2025-11-25`.

| File | Responsibility |
| --- | --- |
| [Built-in web search](../../src/polyinference/builtin_web_search.py) and [Exa descriptor](../../src/polyinference/exa-search-v1.json) | Packaged endpoint, public grant, mapper and bounded result parser. |
| [Standalone SDK example](../../examples/builtin_web_search.py) | Register and run a general OS process that searches without model inference. |
| [mcp_contracts.py](../../src/polyinference/mcp_contracts.py) | Config, egress grants, evidence and observation types. |
| [tool_client.py](../../src/polyinference/runtime/tool_client.py) | Bound SDK, in-process MCP projection, artifact grants and labelled results. |
| [mcp.py](../../src/polyinference/runtime/mcp.py) | Catalog pin, FIFO capacity, durable dispatch, conflict permits and evidence recovery. |
| [mcp_deadline.py](../../src/polyinference/runtime/mcp_deadline.py) | Persisted monotonic deadline and absolute authority checks shared by the broker and Search worker. |
| [Search installation](../../src/polyinference/chatgpt_search/__init__.py) and [peer](../../src/polyinference/chatgpt_search/__main__.py) | Pinned ChatGPT Search program and stdio tools, including offline discovery. |
| [Browser](../../src/polyinference/chatgpt_search/browser.py) and [protocol](../../src/polyinference/chatgpt_search/protocol.py) | Saved-profile Chrome launcher, loopback CDP attachment, exact prompt and conversation read-back projection. |
| [Search ledger](../../src/polyinference/chatgpt_search/ledger.py) and [operator actions](../../src/polyinference/chatgpt_search/operator.py) | Shared account ownership, completion proof, enrollment status and reconciliation. |
| [mcp_transport.py](../../src/polyinference/runtime/mcp_transport.py) | Bounded stdio and HTTP, passive SDK codec, session I/O and expiration. |
| [Search server](../../examples/mcp_search_server.py), [config](../../examples/mcp-search.v1.json) and [batch](../../examples/mcp-search-batch.json) | Credential-free search tool for Simple and a batch launch example. |

## Search the public web

Direct workspace launches use Exa automatically. The v2 launcher defaults to
ChatGPT Search and preserves an explicit configured provider. The separately
pinned `web.search.chatgpt` profile can be exercised with an explicitly selected synthetic enrollment in
the SDK, CLI or workspace. Live enrollment reuses the signed-in browser
session in a dedicated Chrome profile.
Run `polyinference search setup CONFIG` from a graphical session. On Linux
or WSLg, setup opens `chatgpt.com` in regular
Google Chrome with its own `~/.local/share/polyinference/chatgpt-search/chrome`
profile. Sign in in Chrome, then choose **Exit** from Chrome's menu. Run setup
again to sign in with an existing enrollment. Searches launch that same
profile in headless Chrome with a loopback-only debugging endpoint, attach
Playwright over CDP and use the page's authenticated session. The driver
checks session access and confirms that GPT-6.2 Instant is available. It
performs the sentinel prepare/proof/finalize sequence, posts one new
conversation request with that model, then reads that conversation back
and matches the generated user-message ID. It returns the last nonempty
assistant text from the read-back. It does not operate the rendered Search
control or require a selector qualification registry.
Setup and `polyinference search status CONFIG` check session access in headless
Chrome before reporting a browser enrollment as ready. The probe stops after
the session request. An occupied account reports busy, and a disconnected
enrollment stays revoked.
The built-in Search peer receives the desktop session bus address so Chrome
can unlock its saved profile with the user's keyring. A missing access token
ends the tool call before submission and opens the dedicated login window
when a graphical session is available. The caller can submit a new query
after sign-in.

The private account receipt stays `prepared` during Chrome attachment,
session and model checks, and request preparation. The browser returns a
handle to a function that can submit the conversation. The worker checks the
exact prepared entry, owner, disconnect flag and original deadline before
committing `send_intent` and invoking it. An unsent failure and that commit
compete under the same ledger write lock. Only verified settlement releases
the owner. After intent, even a POST 503 can represent an accepted message.
Missing or mismatched read-back keeps the hold.

For an interrupted worker, explicit Search reconciliation can atomically
close a matching, still-prepared entry and prevent a late submission. It
cannot convert a send intent into evidence of failure. Search source is
pinned per journal. Use the original build for prior state and fresh state
for a changed adapter. The boundary tests in `tests/test_ui_workspace_browser.py`
count conversation requests and inspect the receipt at each browser stage.

After the caller explicitly selects ChatGPT Search, the peer passes the exact
query to the saved-profile browser request. It does not add a second
per-prompt approval hook, matching the standalone CLI workflow. Enrollment,
the caller's original account grant and the tool deadline still apply.

For a credential-free SDK smoke test, create an owned mode-0700 enrollment
directory outside run state. Give both files mode 0600. Use
`{"version":1,"mode":"fixture","identity":"synthetic-account"}` in
`enrollment.json` and a `fixture.json` with a `result` object matching the
session, model, post, stream, conversation read-back and assistant-text fields
of the peer output.
Run the standalone example with `--chatgpt-enrollment DIRECTORY`. To
exercise a CLI or workspace invocation, set `chatgpt_search_enrollment`
to that absolute path and select `--web-search-provider chatgpt` on an
eligible public Simple or Research task.

The broker visits the oldest dispatchable ticket per pool. Busy sessions,
retirement, discovery holds and a busy shared account can defer their own
tickets while independent calls proceed. The ChatGPT actor holds one account
owner across kernels sharing its enrollment ledger. Its output contains
the read-back assistant text labelled at least `project`. A
possible browser Send retains the owner and the broker hold until verified
settlement. Search uses the original caller's deadline through queueing,
discovery, setup, Send and reply. Use
`polyinference search reconcile CONFIG OPERATION_ID` with the effective
run configuration to close a matching prepared request or import its terminal receipt.

From the standard install run `python examples/builtin_web_search.py "Python zip strict documentation"`.
This sends a public query to hosted Exa using MCP and prints up to five
ranked results with a title, URL and snippet. It needs internet access.
The example prints the location of its temporary journal.

To embed search, set `builtin_web_search=True` in the host's RuntimeConfig,
register a process with the `web.search` capability and bind its tools with
a trusted classification and `tool_egress=public_search_egress()` from
`polyinference.builtin_web_search`. Call
`await tools.call("web.search", {"query": query}, step="lookup-0")`.
Use `raise_for_failure()` and read `structured["results"]`. The alias
accepts one nonblank query of at most 500 characters. Only public input
can leave the process through this profile. Reuse a step to replay its
receipt. The broker pins the Exa schema, retains the original reply and
gives models a bounded normalized excerpt. A changed schema prevents a
search send. A matched quota error returns a failed observation. An
unresolved exchange retains the endpoint slot for reconciliation.

## Invoke a granted tool

After `KernelRuntime.open()`, trusted bootstrap registers a process with the
needed capability and supplies its invocation ID and egress grant. The label
must reflect the source of the arguments. Omitted provenance defaults to
`restricted`. The runtime raises the effective label to include the process's
input labels, successful retained tool observations and a `project` minimum
for enabled workspace capabilities granted to the process. When
`shell_execution` or `check_execution` is `disabled`, the runtime ignores
the corresponding command grant when determining workspace access.
File access or a previous project read still requires a destination that
accepts project data. Run independent public lookups in a separate process
with public inputs and no workspace access.

```python
tools = runtime.bind_tools(
    process_id, invocation_id, classification="public",
    tool_egress={"web.search": {
        "server": "fixture", "principal": "fixture-search",
        "max_classification": "public",
    }},
)
observation = await tools.call("web.search", {"query": "trailhead"}, step="search-0")
observation.raise_for_failure()
reference = observation.as_observation_ref()
```

`list()` returns the caller's usable descriptors. `status(step)` and
`wait(step)` inspect the same step. `cancel(step)` withdraws unsent work or
fences delivery for a possible send. Stable step keys replay retained outcomes.
With spare HTTP capacity, cancellation uses a separate slot. An empty 202,
a complete bounded 400 rejection or a connection establishment failure
releases only that slot. The tool still needs its own terminal evidence.
Ambiguous cancellation delivery (including a 503 or lost reply) blocks new
dispatch through restart pending verified recovery. A full pool skips the
notification and still fences delivery.

`bind_mcp_tools` exposes the same calls as in-process `list_tools` and `call_tool`
with a host-provided step. Local file, command, output and notification calls
reuse their existing process and workspace grants. Artifact chunks are scoped
by exact reference and bounded by the smaller of 32 KiB and the OS limit.
Workspace results and their excerpts carry at least `project`. Stricter labels
carry through artifact copies and reads. Both SDK surfaces apply the same
classification on status and replay. Reopening the kernel restores the process
classification from retained receipts. Older workspace observations are
presented with corrected labels and their exact original references remain
usable under the original authority. The journal preserves the original receipt.
The broker checks the current label before discovery and tool submission, so a
previously recorded unsent step can be denied after a workspace grant changes.

The standard local tool names available to a suitably granted process are
`files.list`, `files.read`, `files.search`, `files.write`, `files.patch`,
`files.delete`, `shell.run`, `checks.run`, `artifacts.put`, `artifacts.read`,
`outputs.deliver` and `user.notify`. The in-process MCP interface also lists
`operations.status`, `operations.wait` and `operations.cancel` for the
caller's own steps. Use `await tools.list()` on the bound SDK client to see
which local and external capabilities the caller can use.

The coding agent still uses its existing file, shell and check capabilities,
including native calls through `polyinference_tool`. Simple and Research can select an
outbound search tool. An uncertain MCP exchange can block new dispatch on the
shared kernel, including coding operations, until reconciliation.

## Configure and recover external calls

Configure aliases with exact input and optional output schemas, effect class,
version, argument ceiling and optional `result_classification` floor. Server
profiles fix argv or URL, environment references, provider principal and pool.
Use a trusted installed child with an absolute executable path, or HTTPS with
certificate verification. `fixture_loopback` enables credential-free HTTP on
literal loopback addresses. The operator qualifies backend session isolation.
Each invocation owns its own child or HTTP client and cookie jar. Every session
against the same physical limit uses the same pool name and capacity.

At startup the kernel creates one pool per distinct name in the active
server and optional status profiles. An empty catalog creates zero pools.
The fixture search example declares one pool, `fixture-search`. The
packaged Exa profile uses `exa-public` with capacity one. Adding tool
aliases to the same server keeps its pool count at one.

On one kernel, `mcp.servers.<server>.capacity` defaults to 1 and accepts
1–32. It limits simultaneous outbound exchanges across sessions sharing the
pool. Eligible calls queue in arrival order. Each session handles one call
at a time, so overlapping calls need separate sessions and free pool slots.
External writes to the same provider principal also run one at a time across
the kernel. Independent kernels sharing an endpoint must partition its
capacity externally.

For an external write, configure `idempotency_field` and install its pinned
completion verifier with `register_mcp_write` before opening the kernel.
The verifier accepts the retained owner record and normalized reply and
returns the provider reference established by that reply. Optional evidence
verifiers receive the exact owner record and provider proof. Tool verifiers
return `VerifiedToolEvidence` or `None`; control verifiers return a boolean.
`reconcile_mcp(owner_ref, evidence)` is a trusted bootstrap operation.

An explicit operator Resume may poll an installed `status` endpoint once.
The status profile has its own fixed URL, principal, credential reference and
physical pool. Its read-only POST receives the original owner, outbound
fingerprint, session/request identity, provider reference and stored write
key when present. The reply echoes `owner` and `probe` and supplies `evidence`.
A full pool sends zero probes. An unresolved tool or discovery exchange keeps
its capacity hold until verified terminal evidence arrives.
An explicit status probe uses the configured `tuning.response_recovery_seconds`.
Cancellation notifications and coordinator teardown use the host's configured
`tuning.native_shutdown_seconds` grace.

Tool waits use endpoint capacity without occupying an inference reservation.
A live supervised caller normally occupies a resident worker, including
while queued. The managed read handover below is an exception. A dead
coordinator’s worker can also be reclaimed before dispatch when the original
broker ticket is still queued and has no conflicting hold. Reopening that
step keeps its ticket identity, deadlines and external write key.
A pool accepts up to 64 waiting tickets. The original caller deadline
covers queueing, discovery, and reply. For a tool expected to take an hour,
configure `limits.max_wall_time_ms` to cover the whole workflow, including
the queue and setup. The broker and trusted Search worker use one elapsed
deadline and enforce the original absolute authority deadline independently.
A queued call can expire unsent. A sent call with unknown termination retains
its slot and blocks new kernel dispatch pending reconciliation.

For a synchronous read, a complete `tools/call` response can establish
termination even if the SDK rejects a content block. The transport requires
the exact integer ID, a recognized tool result with `content`, and a complete
frame. For HTTP this path requires HTTP 200 and no conflicting session ID.
The broker checks the owning session and journaled dispatch. It records
`failed/confirmed_stopped/none` with `result_unverified` or, for built-in Exa,
`search_result_invalid`. Cancellation still fences delivery. Replaying the
same step returns its receipt. Invalid SDK payloads produce no artifact.

Malformed writes, task handles, unrecognized result shapes, wrong IDs,
partial events and invalid envelopes lack this evidence. Preserve their
holds and use the usual reconciliation path. This change applies to newly
observed replies. It cannot reconstruct a dropped reply from an older journal.
The transport tests cover stdio, JSON, SSE, cancellation and replay across restart.

On restart, queued calls reuse their monotonic deadline when the saved clock
domain can be verified. A queued call with a mismatched domain expires
unsent. Queued journals written by earlier brokers retain their original UTC
cutoff. Possibly sent calls retain their evidence and reconciliation rules.

The proposed queue fix and acceptance cases are in `docs/temporary/proposals/2026-11-19-scheduler-queue-selection.md`.

The original discovery and session-lock head-of-line failures are recorded
in `docs/temporary/investigations/2026-11-19-mcp-pool-contention.md`. The current
selector admits the oldest runnable ticket within each pool.
The independent CLI, hosted search,
three-minute job and coordinator termination results are in
`docs/temporary/investigations/2026-11-19-agent-mcp-integration.md`.
Kernel progress includes redacted holds, eligibility, residency and result
readiness. Managed send cutoffs constrain new submissions independently of
the deadline for collecting previous replies. Cancellation of a managed
process is checked again after discovery and before a tool is sent. An
already issued call keeps its settlement obligations. A pause applies
at the next safe checkpoint. See `tests/scheduler/test_scheduler_recovery.py`.
A supervised, directly awaited
read may lend its worker and reacquire it before returning to the application.
This preserves the original pool permit and any unsettled resource ownership.
The broker still owns dispatch and release. See `docs/modules/scheduler.md`
and `tests/scheduler/test_parking.py` for scope, expiry and crash evidence.
See the build specification and acceptance cases at
`design-docs/simplified-os/boundary/mcp.md`.
