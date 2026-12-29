# Implement MCP tool calls for PolyInference agents

Implementation target dated 2026-11-18, based on `feature/mcp` at `66a9bd33`.
This is the build specification and acceptance matrix for the opt-in runtime
feature `mcp-tools/1`. The standalone implementation is in the working tree.
See `docs/modules/mcp.md` for the current setup and API, and
`docs/temporary/investigations/2026-11-18-mcp-tester-handoff.md` for verification.

**Engineering handoff, 18 November.** The four design decisions are closed. The handoff fixtures below are required for implementation sign-off. The [handoff review](../../../docs/temporary/investigations/2026-11-18-mcp-handoff-review.md) records the original findings.

The November 19 built-in search profile uses the same broker. It registers
a query-only public schema, compares the bundled Draft 7 descriptor during
discovery, maps the validated arguments before dispatch, and retains both
raw evidence and a bounded normalized observation. Launch policy belongs
to the agent application or SDK host. Simple and Research select the profile
for public, document-free launches. Research binds each query to its completed
planning turn and resolves labelled receipts at extraction and reporting. See `docs/modules/mcp.md` for the shipped interface.

## What to ship

An agent running on PolyInference can ask for a granted tool by name and receive an observation. The kernel spends ordinary host compute on validation, I/O, waiting, recovery and wakeup. Only an explicit model operation enters inference admission. Implement the agent-facing call and the OS's outbound MCP client together. Present built-in tools through the same process-bound interface. The first deployment uses one active kernel owner and one journal for the participating agents, as in the batch CLI. An installation-wide daemon, arbitrary external clients attaching to the kernel and cross-kernel scheduling are outside this version.

Seven feature families constitute the release. Grants remain independent.

| Family | Contract |
| --- | --- |
| Discover and call | List the caller's authorized descriptors and invoke local, application or configured external tools by stable name. |
| Operation lifecycle | Inspect, await and request cancellation of one's own operation. Return its retained receipt on replay. |
| Artifacts | Put bounded bytes and read owned result/argument artifacts by scoped reference. |
| File inspection | Project `files.list`, `files.read`, `files.search`. |
| File mutation | Project `files.write`, `files.patch`, `files.delete`. |
| Commands | Project `shell.run` and `checks.run` independently. |
| Delivery | Project `outputs.deliver` and `user.notify` with their existing receipt semantics. |

## Agent contract and examples

Add a scoped tool client to the SDK. Trusted bootstrap binds it to an invocation's process factory and grants. On an already registered process the client binds directly to its OS principal. The agent-facing methods are `await tools.list()`, `await tools.call(name, arguments, *, step)`, `await tools.status(step)`, `await tools.wait(step)` and `await tools.cancel(step)`. The host derives scope, authority, allowance and deadline. `step` is a stable application checkpoint key. A call submits once and awaits the retained outcome. Status and wait are read-only. Implement status/wait/cancel outside the single active effect gate so a process can observe or withdraw an outstanding call. Authorize them by bound invocation, process and step on every access. Persist cancellation intent idempotently.

Return `ToolObservation(operation_id, state, execution_termination, effects, structured, text, artifact_refs, classification, receipt_ref, error_code)`. For a successful result, prefer validated structured content. Otherwise expose the ordered text blocks. The SDK returns typed OS failure facts for the agent to handle. It never substitutes a successful empty search for a denied, failed or uncertain call. Use the same envelope for direct and MCP results. Keep existing direct APIs and stored result formats usable by projecting them at the SDK boundary.

**Simple with search.** Add an optional launch setting `simple_search_tool` to the general-agent adapter. Omission selects the existing corpus lookup. Pin the choice with the invocation input, including batch entries. In `general_agents/os_v1.py`, generalize `_effect(..., capability=True)` to accept the exact granted capability for that step. Reuse its role-pinned process and saved request. On replay compare the newly requested tool and argument digest with the retained request before using it. Give the tool step just the configured search grant. Leave graph code free of runtime imports. Add a lookup description to the graph context so the Simple prompt accurately advertises the configured source. Keep its three-lookup bound. An adapter configured for external search then implements its existing lookup method as follows (target API):

```python
async def lookup(self, query: str, step: str) -> ObservationRef:
    result = await self.tools.call(self.simple_search_tool, {"query": query}, step=step)
    result.raise_for_failure()
    return result.as_observation_ref(max_bytes=8192)
```

For MCP-enabled Simple, change the graph context protocol and checkpointed observation to a serializable ObservationRef containing operation ID, receipt reference, full result reference, excerpt reference and classification. Serialize structured JSON or join ordered text blocks and truncate at a UTF-8 boundary with the marker inside the limit. Persist the excerpt and full result with the maximum of the argument labels and configured result classification floor. Bind both references, their digests, the label and the producing operation to the scoped receipt. Extend the trusted artifact writer to accept an explicit classification while preserving the direct-call default.

Pass that reference separately to the next model node. On first use and checkpoint replay, resolve it against the retained receipt and the invocation's input grants. Reject missing evidence or a changed scope, digest or label before dispatch. Build a separate ContextPart with content=excerpt_ref, part_kind=tool_result, trust=external_tool, receipt as source_ref and full artifact ID in derived_from. Supply the paired tool-call part and matching call ID. Keep the user task and instructions separate through packing. Apply ProcessPolicy.data to the effective inputs for both raw and tool-free native turns before provider submission. A derived tool query inherits the maximum label of the producing turn's inputs, including observations, through the next egress check.

Pin a trusted task_classification field per launch and batch entry (default project). Write the task with that label. Give Simple's fixed public instructions and public search descriptor explicit public labels at bootstrap. Other contributing inputs retain their actual labels. Only a fully public turn can yield a public query. Retain the decide-N and lookup-N keys. A tool-free native turn must finish before an outbound lookup. Reject inline native callbacks for this transport.

**Travel application.** The reference project exposes flight and hotel search, weather, hosted booking links and payment-session creation. It also supports an optional Maps subprocess. Its hosted checkout URL and the customer's completed payment are distinct outcomes. [Reference implementation](https://github.com/Fieldy76/Agentic-Travel-Planner)

| Application addition | Work for the agent author | What the OS supplies |
| --- | --- | --- |
| Flight, hotel and weather lookup | Install a trusted server and declare its read tools, or register the app's typed Python handlers. Supply domain schemas and convert results into itinerary evidence. | Catalog, per-step grants, argument validation, queues, transport, result artifacts and replay. |
| Maps | Add one server profile for the installed Maps executable and map the required remote names to application aliases. | Child ownership, handshake, bounded streams and the same call API. |
| Booking link or payment session | A pure link builder may be a local read capability. Classify session creation or a stored booking intent as an external write. The app records user consent and implements provider-specific status lookup and webhook verification. | Original operation identity, a conflict key, retained uncertainty and deduplicated delivery. |

For example, call `tools.call("travel.weather", {"city": city}, step="weather-0")` after selecting the destination. Add `travel.hotels` by installing a second alias and granting it to the itinerary step. Neither addition changes the kernel or scheduler. A payment adapter uses the kernel-issued external write key below, binds consent to the exact amount/currency and itinerary revision, and records the provider reference. A successful session creation means that the checkout session exists. The application owns booking and payment conclusions.

## Trusted bootstrap, authority and configuration

Extend `RuntimeConfig` with an optional `mcp` block containing `servers` and `tools` keyed by trusted server ID and public capability alias. Reject duplicate names, including collisions with built-ins. An absent block starts no transport and preserves existing config serialization. Install local application tools with the existing typed `register_capability`. For remote tools add a registry descriptor with transport kind, server ID, remote name, exact input and optional output schemas, effect class, egress ceiling, pool ID and version. Reuse `digest(canonical(...))`. Pin the full descriptor and launch profile under immutable records. A process grant names the alias. Tool descriptions and server annotations cannot change the grant.

Example target configuration for a synchronous search server whose input schema matches the pin:

```json
{
  "mcp": {
    "servers": {
      "search": {
        "transport": "stdio", "argv": ["/opt/travel/bin/search-mcp"],
        "env_from": {"SEARCH_API_KEY": "TRAVEL_SEARCH_KEY"},
        "pool": "search-account", "capacity": 1, "principal": "travel-search"
      }
    },
    "tools": {
      "web.search": {
        "server": "search", "remote": "search", "version": 1,
        "effect_class": "read", "max_classification": "public",
        "input_schema": {"type": "object", "required": ["query"],
          "properties": {"query": {"type": "string", "maxLength": 500}},
          "additionalProperties": false}
      }
    }
  }
}
```

Profiles and executable installation are operator-owned. Pin resolved executable digest, argv, credential **references** and principal. For HTTP replace argv/env with `url` and optional `bearer_env`. Require HTTPS with certificate verification, a single fixed destination and no redirects. Allow HTTP loopback only in the fixture configuration. Reject model-supplied URLs, executable paths or credentials. For stdio use argv without a shell, an invocation-private working directory, explicit environment mapping and only the platform variables needed to start the executable. Treat the child as trusted installed code. Its upstream network destinations are part of the operator-approved service profile. Local stdio can send data to a cloud service.

Add a separately pinned tool-egress grant, keyed by process and alias, naming allowed server/principal and maximum data classification. At dispatch check it and the descriptor ceiling against the highest trusted classification of the arguments and contributing inputs. Unlabelled derived model arguments inherit the highest classification of that turn's input. Unknown provenance gets `restricted`. Use the existing order public < project < restricted. Label results at least as strictly as the arguments, with an optional higher configured result classification. Apply existing model-destination rules to any later context containing them. Isolate raw artifacts by scope, scrub credentials from diagnostics and expose only sizes, identities, state and timing in scheduler events.

The OS gives workspace results a `project` minimum and includes current
workspace capability grants and successful retained observations in the
process's effective outbound classification. Apply the same execution-mode
filter to discovery and to workspace grants across the process. Exclude
disabled shell and check commands while preserving the classification of
prior results after a grant is revoked. Apply the floor in both SDK
projections and at the final broker admission, including queued or restored
requests. Preserve more restrictive input and result labels. Project old
under-labelled workspace observations through their exact retained references
and preserve the original journal evidence. Independent public lookups can
use a separate process with public inputs and no workspace access.

For built-ins implement an in-process MCP tools/list and tools/call adapter bound by trusted bootstrap to the same client context. Use the ordinary capability path once per call. Its host-supplied step and workspace binding stay outside model-generated arguments. Local tools need no subprocess, remote permission or endpoint queue. Keep registry schema, effective process and workspace grants, relative paths, generation, expected content, byte limits, check-name grants, shell gate, private environment and delivery conflict checks on the existing code paths. File writes use the generation captured when the request was created. Expose artifacts as scoped `artifacts.put` (base64 bytes) and `artifacts.read` (reference, offset and length) capabilities with explicit grants and the bounds below. Restrict process registration, grant changes, workspace creation/commit/retain, named-command registration, publication, model submission, reconciliation and operator Resume to their existing trusted ports. Applications may still use them as before.

### Bootstrap and caller binding

Load the block in `KernelRuntime.open` under coordinator ownership. Put the
enabled catalog digest in the runtime pin before admitting the first MCP
effect. Register the executable or HTTP profile once per server and resolve
the secret reference only at transport launch. Cap aliases and server IDs at
64 ASCII letters, digits, dots, underscores or hyphens. Use the existing OS
scope as the namespace for record keys. Within that scope derive each new
operation ID as the hex digest of the canonical array of invocation ID,
process ID and step. Compare the separate intent fingerprint on every use.
For external writes, mint a cryptographically random UUIDv4 for each fresh journal.
Under coordinator ownership persist it once at `mcp/journal-namespace` before
admitting the first MCP effect. Concurrent openers use the stored winner. Reopen
restores the namespace. A copied backup represents the same run and may take over
only after fencing the original owner. Independent runs start with fresh state.
A missing namespace amid existing MCP effects is a recovery error.

Compute `external_write_key` as the lowercase hex SHA-256 of the canonical JSON
array `["mcp-write/1", journal_namespace, tenant_id, project_id, run_id, invocation_id, process_id, step, principal, alias]`.
Persist the key with its intent fingerprint before a possible send. Supply
the exact stored key to the adapter, verifier and reconciler even when the remote
reference is missing. Reopen, session replacement and fenced takeover preserve
it. Replay rejects changed intent under the same step.
Preserve existing general-agent IDs for historical direct calls.
Keep a durable map from invocation/step to process and operation, and reject
reuse of a step for a different request. A reconnect rebinds through trusted
bootstrap to the original scope. A process ID supplied in tool arguments
confers no access.

Bind the in-process MCP endpoint to that context at construction. Put the
step key in host-controlled call metadata. Route list and call through the
same grant-filtered SDK service as direct Python clients. The local view
lists the intersection of installed tools, process grants, workspace grants
where applicable, and enabled execution modes. Enforce those checks again
at call time. For artifact reads, verify the retained reference's owner
scope or an explicit input grant before resolving bytes. The client cannot
mint a usable reference by supplying a known digest. Implement control
methods as scoped SDK operations and mirror them as reserved in-process
tools under `operations.status`, `operations.wait` and `operations.cancel`.
Resolve the target step through the durable map. Wait races a journal revision
against the caller's cutoff and rereads after subscribing to avoid lost wakeups.

For the search example, install alias `web.search` and select it in the
invocation. Derive each step's maximum tool grant from the trusted program
manifest's alias allowlist. Add an invocation-level `tool_egress` mapping
from alias to `{server, principal, max_classification}` to the trusted launch
inputs, default empty. Copy only permitted entries to the process grant.
A public example task and its query can use the public profile shown above.
A project-classified task requires both a deployment profile and an invocation
grant permitting project data. A model cannot lower the classification.

For installs with external writes, require a trusted application adapter to
declare how its synchronous success result identifies completion. Register
that verifier and optional reconciler with the tool version at bootstrap.
Supply the stored external write key to fill the declared provider-side
idempotency field before send. Pin the field name and reject caller attempts
to set it. Persist the final outbound fingerprint. Bind verifier/reconciler
code to the trusted program pin. Reject write registrations lacking a
completion verifier. Read-only search and weather require just the profile,
alias, schema and grant.

## Wire profile and limits

Ship the 2025-11-25 MCP tools profile over stdio and Streamable HTTP. This fixed compatibility profile is a deliberate release decision. Use the official SDK's message types over bounded asyncio subprocess streams and the project's pinned httpx. Journal JSON-RPC 2.0 request IDs and support initialize, exact protocol-version match, tools capability check, notifications/initialized, paginated tools/list, tools/call, ping and best-effort notifications/cancelled. Advertise empty client capabilities. Reject unsupported server requests with method-not-found. Ignore unknown notifications. Treat catalog-change notifications as invalidation requiring revalidation before another send. Omit tasks, sampling, elicitation, roots, subscriptions and resource fetching. Servers must contractually finish all attributable work before their final tool response. Reject tools requiring task handles or further input. [Wire transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) · [Tool schemas and results](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

### Reuse decisions for engineering

Use two upstreams in v1. These choices were checked on 2026-11-18. Repository-wide star counts are a supporting adoption signal. The decisions depend on the inspected versions, their dependency trees and the behavior on the wire.

| Upstream and pin | Decision and evidence |
| --- | --- |
| Python SDK, `mcp==1.30.0`, 24,896 stars | Add it to an optional `mcp` installation extra and import it only for MCP-enabled runs. Use public `mcp.types` for JSON-RPC envelopes, method parameters and typed results. The tag declares the selected protocol. The full project pins plus the SDK and jsonschema resolved as 60 Linux wheels on Python 3.10.12. An isolated installation passed `pip check` and a typed initialize, call-envelope and result probe. [Tagged types](https://github.com/modelcontextprotocol/python-sdk/blob/8c2fa6eabacde869d75568e33b9d466b58c2f512/src/mcp/types.py) · [Distribution](https://pypi.org/project/mcp/1.30.0/) |
| Everything, `@modelcontextprotocol/server-everything@2.3.1` from the servers repository's `v2.5.0` source release, 92,089 stars for the repository | Use the published fixture in test jobs with Node 24. In local probes the installed server negotiated 2025-11-25, listed `echo` and returned `Echo: probe` for both transports. The tag number and package version differ. [Manifest](https://github.com/modelcontextprotocol/servers/blob/c799c8552b0f27b7a33a7b9233773da144dddcf5/src/everything/package.json) · [Echo handler](https://github.com/modelcontextprotocol/servers/blob/c799c8552b0f27b7a33a7b9233773da144dddcf5/src/everything/tools/echo.ts) |
| Conformance, source `96a6f9478b7f2e125cf0360a213383cf57533893`, 148 stars | Defer the runner. Source confirms it hosts a server, invokes the client and evaluates the exchange. Its `initialize` scenario advertises empty server capabilities. The runner spawns a command through a shell with inherited environment, and its build lock includes advisory-matched dependency versions including `@modelcontextprotocol/sdk@1.29.0`. Its additional handshake coverage does not warrant maintaining a patched runner for this release. Reconsider for broader protocol coverage with a reviewed dependency lock. [Scenario](https://github.com/modelcontextprotocol/conformance/blob/96a6f9478b7f2e125cf0360a213383cf57533893/src/scenarios/client/initialize.ts) · [Runner](https://github.com/modelcontextprotocol/conformance/blob/96a6f9478b7f2e125cf0360a213383cf57533893/src/runner/client.ts) · [Lockfile](https://github.com/modelcontextprotocol/conformance/blob/96a6f9478b7f2e125cf0360a213383cf57533893/package-lock.json) |

**Runtime boundary.** Keep the bounded stdio/httpx transport below the kernel journal. Construct and parse public SDK types inside the adapter, serialize by alias and exclude absent fields. Before typed validation enforce the existing frame, depth, duplicate-key and nonfinite-number rules. After decoding, match the session generation, ID, expected result type and pinned schema. The kernel owns every send, environment grant, pool claim and receipt. Keep the existing dependency-free direct-only path with respect to MCP. The SDK's high-level session can issue a schema-refresh list after a tool call, the HTTP transport can issue a reconnect GET, and the stdio launcher merges its default environment. Using the passive types avoids hidden traffic and environment inheritance without forking the SDK. [Client session](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/client/session.py) · [HTTP transport](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/client/streamable_http.py) · [Stdio launcher](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/client/stdio/__init__.py)

**CI fixture.** Commit a test-only npm lock when implementing. Install with `npm ci --ignore-scripts`, then launch the local package entry point with `stdio` or `streamableHttp`. Use a disposable working directory, an explicit credential-free environment and loopback-only networking. Grant only `echo`. Pin its advertised input schema including the draft URI and property description, call it through the normal PolyInference adapter, and assert the exact text plus one journaled tool send. Run the pair on adapter changes and dependency upgrades. Keep local controllable fakes for lost acknowledgements, oversized frames, session isolation and crash recovery.

**Provenance and upgrades.** Pin wheel hashes for supported targets and npm tarball integrity for the fixture. The reviewed SDK wheel SHA-256 was `666edb5009503e1047c9d60346a756f94b261f05cc2625f23d41c728ffc484d0`. The fixture tarball integrity was `sha512-fOONra8VnAjlVp5xO+dWWoKGkZYg8sBEg52txVoLT0N43B3F5nX3UmsgHch79DM0L+nVCi/w5d/WV6UfhBH7kA==`. Preserve upstream license notices. The SDK release includes fixes for external schema-reference fetching and cross-origin redirect handling. Everything 2.3.1 fixes a fetch-tool SSRF advisory. The 60 resolved Python distributions and 82 resolved fixture entries had zero OSV matches at review time, and npm audit reported zero fixture vulnerabilities. Recheck the full locks and upstream advisories when refreshing either pin, then run the two Echo smokes and the kernel failure fixtures. [SDK advisories](https://github.com/modelcontextprotocol/python-sdk/security/advisories) · [Everything advisory](https://github.com/modelcontextprotocol/servers/security/advisories/GHSA-38j4-j742-j7r3)

Own a session by journal namespace, invocation ID, pinned server profile, principal and effective authority digest. Only steps matching the entire tuple may reuse it. Allocate a private stdio child, working directory and writable home/cache, or a private HTTP client, cookie jar and protocol session per tuple. Require the backend to isolate invocation-private state even with a shared credential or a headerless HTTP service. Reject profiles that expose private state across partitions. Charge all sessions using the same physical provider pool against one capacity record. The kernel tracks the owner through cleanup, closes only its HTTP session, reaps only its children and removes its directory after local I/O settles. Cleanup cannot establish downstream termination.

Serialize stdio writes, drain bounded stderr separately and match replies by session generation and request ID. Accept JSON and SSE POST replies and empty notification acknowledgements. Send the negotiated version and issued session ID. A 404 on a session-bound request retires that session and catalog. Before fresh work, start its replacement with an admitted initialize carrying no expired session ID. Preserve earlier uncertain calls and suppress original tool POST replay. V1 qualifies continuously delivered SSE responses only. EOF before the matching final response enters reconciliation even if the peer offers an event ID and retry hint. Disable automatic GET resumption and transport retries. On ordinary HTTP close send session DELETE when supported, tolerating method-not-allowed.

Load the trusted descriptors at startup and lazily initialize and list on the first authorized fresh call. Coalesce discovery within one session partition and generation. Follow catalog cursors with cycle detection. Compare the verified catalog generation at tool claim. Completed receipt replay never opens a transport.

Before a discovery send, atomically allocate a journal-wide sequence, persist `mcp/control/<sequence>` with dispatch-intent, and claim a slot for that control owner. Record kind, session owner/generation, coordinator generation, server/principal, pool, triggering call, cutoff, wire ID and stage. Initialize, initialized notification and each list page are ordered stages of one owner. Keep one slot through discovery. Fence each possible send and journal each matched reply. The first matched list reply is evidence that the peer advanced past the initialized notification. Commit terminal evidence and slot release together. On a crash between settled stages abandon the incomplete catalog and release the slot once the old owner is fenced. If any stage may still be executing, restore the control hold and report its owner and stage even without a tool receipt or remote reference. Its waiting tool is still known-unsent. Cancelling the waiter leaves the control hold intact.

For each control stage pin the request fingerprint and session generation before send. A matched HTTP 404 for an expired session settles that rejected catalog exchange and frees its discovery slot in the same transaction. It provides no evidence about earlier requests. Persist the new session generation before replacement discovery.

Verify exact canonical schema equality and retain the catalog digest. Use JSON Schema draft 2020-12 validation for remote schemas (pin `jsonschema==4.23.0` with a Python 3.10 install test). Allow local JSON pointers only, reject external references and recursive reference cycles at bootstrap. Reject invalid/unsupported dialects, duplicate JSON keys, nonfinite numbers, unknown configured fields and remote names lacking a pinned descriptor. A server advertising extra tools grants none of them. A changed descriptor needs a new version, config pin and fresh state.

| Limit | Initial setting and behavior |
| --- | --- |
| Admission | One FIFO queue per configured pool, shared across aliases and server profiles in the kernel. Capacity defaults to 1, allowed 1–32. Queue limit 64 per pool. Reject mismatched capacities for the same pool. Full queue gives a known-unsent `queue_full`. |
| Wall time | Queueing, discovery and reply share the original process/account deadline. Persist its monotonic projection and recheck its absolute authority boundary while waiting. Restart reuses the persisted projection in the same verifiable clock domain. Queued legacy rows keep their original UTC cutoff. |
| Payload and catalog | 64 KiB canonical arguments, 1 MiB decoded response or individual frame, 1 MiB total response stream per request, 64 text blocks, 32 catalog pages and 1,024 descriptors. Enforce while reading. Bound JSON nesting to 32. |
| Retention | Store accepted full content as a scoped immutable artifact, return up to 8 KiB of untrusted context by default. For artifact chunk I/O limit decoded bytes to 32 KiB per call and honor any smaller existing artifact/OS limit. Cap diagnostic stderr at 8 KiB per server without blocking protocol input. |
| Rates and costs | Count each accepted logical call against the existing step allowance once. Track tool attempts, elapsed time and bytes separately from inference tokens. V1 enforces capacity and queue size. Reject configurations requiring rate-window or monetary guarantees. |
| Contents | Accept text blocks and optional JSON object `structuredContent`. Validate declared output schema on success. Unsupported content, invalid JSON or an oversized result produces a bounded error and retains the actual execution certainty. Never fetch a URI embedded in a result. |

### Implement the selected dependencies

Implement these steps in order. The paths and snippets here describe the
target patch. The broker owns policy and durable records. The transport
adapter is the sole production module importing third-party MCP types.

**1. Package the optional SDK.** In `pyproject.toml`, add the following row
under the existing `[project.optional-dependencies]` table:

```toml
mcp = ["mcp==1.30.0", "jsonschema==4.23.0"]
```

Keep public port signatures in PolyInference types. In `KernelRuntime.open`,
load `polyinference.runtime.mcp_transport` only when MCP is enabled. That
module imports `from mcp import types as wire`. If the extra is missing,
fail at configuration time with the install command
`python -m pip install -e '.[mcp]'`, before opening a transport or claiming
a resource. Report a broken or incompatible installed dependency distinctly.
In a base-only clean environment test ordinary runtime startup, then enable
MCP and assert the missing-extra diagnostic and zero subprocess/network I/O.

**2. Implement a passive codec inside `runtime/mcp_transport.py`.** Keep
request construction and response decoding as pure functions. Use this
mapping from journaled method to SDK class. Save the expected method and
session generation with the request ID so decoding does not rely on payload
shape to identify an operation.

| Wire method | SDK request or notification | Successful response |
| --- | --- | --- |
| `initialize` | `InitializeRequest` with `InitializeRequestParams`, `ClientCapabilities()`, `Implementation` and literal `2025-11-25` | `InitializeResult`; require the exact version and tools capability |
| `notifications/initialized` | `InitializedNotification` | No JSON-RPC response |
| `tools/list` | `ListToolsRequest`; pass `PaginatedRequestParams(cursor=...)` for the next page | `ListToolsResult`; verify catalog pins and pagination limits |
| `tools/call` | `CallToolRequest` with `CallToolRequestParams` | `CallToolResult`; inspect `isError`, allowed content and the pinned output schema before constructing the OS observation |
| `ping` | `PingRequest` | `EmptyResult` |
| `notifications/cancelled`, `notifications/tools/list_changed` | `CancelledNotification` with the original request ID, or incoming `ToolListChangedNotification` | No JSON-RPC response; apply the existing cancellation or catalog rule |

For example, the broker supplies the pinned **remote** name, validated
arguments and reserved wire ID. The local grant alias stays in the journal.

```python
from mcp import types as wire

call = wire.CallToolRequest(
    params=wire.CallToolRequestParams(name=remote_name, arguments=arguments)
)
frame = wire.JSONRPCRequest(
    jsonrpc="2.0", id=wire_id,
    **call.model_dump(mode="json", by_alias=True, exclude_none=True),
)
body = frame.model_dump_json(by_alias=True, exclude_none=True).encode("utf-8")
```

Wrap notifications in `JSONRPCNotification` and omit the ID. Finish validation
and encoding before committing dispatch-intent. Only the winner of the durable
claim may write the prepared bytes. Stdio appends one newline. HTTP sends one
POST body. Count bytes while reading stdout, HTTP bodies and SSE events.
After bounded JSON parsing, reject ambiguous envelopes (for example both
`error` and `result`). Decode with `wire.JSONRPCMessage.model_validate(parsed).root`.
For a matched `JSONRPCResponse`, call the expected result class's
`model_validate(reply.result)`. Handle `JSONRPCError` separately from a
successful envelope containing `CallToolResult.isError`. In either case the
broker applies the durable settlement and external-write evidence rules below.
Distinguish a lost exchange from a rejected result. An exact, complete,
synchronous read response with a recognizable tool result and invalid content
establishes termination. Return a bounded invalid-result outcome to the broker
without the payload. The broker verifies the session generation and wire ID,
then settles the read and releases its slot in the same transaction. Preserve
uncertainty for malformed envelopes, partial streams, task handles, conflicting
session or request identities, and invalid external-write results.
Use plain asyncio subprocess pipes for stdio. For HTTP construct one
`httpx.AsyncClient(trust_env=False, follow_redirects=False)` per session
owner, using httpx's default zero transport retries. POST with
`Content-Type: application/json` and `Accept: application/json, text/event-stream`.
Apply the session/version headers and expiry rules above. Stream the response
under the journaled cutoff and byte limits. Close the client when its owner closes.
Do not instantiate an SDK client session or SDK transport.

**3. Pin and drive the independent fixture.** Create
`tests/fixtures/mcp-everything/package.json` with `"private": true` and one
dependency, `"@modelcontextprotocol/server-everything": "2.3.1"`. From that
directory generate and commit `package-lock.json` with
`npm install --package-lock-only --ignore-scripts`. Check its package entry
against the published integrity above. Commit the following exact descriptor
as `echo-input.json` beside it. Compare canonical JSON with discovery.

```json
{"$schema":"https://json-schema.org/draft/2020-12/schema","type":"object","properties":{"message":{"type":"string","description":"Message to echo"}},"required":["message"]}
```

In `tests/test_mcp_everything.py`, parameterize one test over both transports.
Resolve Node and the installed package's
`node_modules/@modelcontextprotocol/server-everything/dist/index.js` to
absolute paths. For stdio give the **production broker** the argv
`[node, entry, "stdio"]` so it owns the child. For HTTP the fixture owns
`[node, entry, "streamableHttp"]`, sets `HOST=127.0.0.1` and an available
test port in `PORT`, and gives the broker `http://127.0.0.1:<port>/mcp`.
Use a TCP readiness check under the test deadline. Close the kernel and
reap the fixture-owned HTTP child in teardown even on assertion failure.

Use fresh state, one process, a public synthetic argument and only the
`test.echo` grant mapped to remote `echo`. Call
`await tools.call("test.echo", {"message": "probe"}, step="echo-0")` twice.
Assert the two observations identify the same receipt and exact text
`Echo: probe`. At the actual transport write boundary count one
`tools/call` across both calls. Match it to the previously committed
dispatch-intent and assert zero remaining pool holds. The interrupted HTTP
case belongs to the controlled fixture and must count one POST for the tool,
zero resume GETs and an uncertain hold. A protocol-only review client
cannot satisfy these production-path checks.

**4. Wire the acceptance job.** Add `.github/workflows/mcp.yml` for pushes
and pull requests, using Linux, Python 3.10, Node 24 and read-only checkout
permissions. Use the same job on dependency updates. Commit a hashed Linux
Python 3.10 requirements lock under `tests/fixtures/mcp-everything/` for
the base project plus the `mcp` and `test` extras. Generate it in a clean
3.10 Linux environment from the three dependency lists in `pyproject.toml`:
resolve binary wheels, then record each distribution's exact name, version
and wheel SHA-256. Treat lock generation as an update-time step. From the
repository root the CI job runs:

```sh
python -m pip install --only-binary=:all: --require-hashes -r tests/fixtures/mcp-everything/requirements-linux-py310.txt
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
npm ci --prefix tests/fixtures/mcp-everything --ignore-scripts
python -m pytest -q tests/test_mcp_everything.py tests/test_mcp_transport.py
```

Put the codec, extra-traffic and transport-fault cases in
`tests/test_mcp_transport.py`. In a separate CI job, install only
`.[test]` in a fresh virtual environment and run
`python -m pytest -q tests/test_mcp_base_install.py` for the startup
and missing-extra assertions from step 1. In the Echo job require both
parameterized cases to pass; a fixture lookup failure must fail the test.
A missing fixture, skipped transport or schema drift
fails the acceptance job. Upgrade either pin in a dedicated change with
refreshed locks, advisory results and passing acceptance tests. The
conformance runner has no dependency or job in this release.

## Durable dispatch and restart

Assign each managed deployment's pool to one kernel journal. Reopen that journal
under coordinator fencing after a crash. Preserve unresolved holds when moving
to a new program/configuration pin. A fresh journal can use a previously
managed pool only after the operator drains the old owner and verifies that
its persisted pool ledger is clear. Concurrent independent kernels sharing
one provider account need externally partitioned capacity for this release.

Extend the `CapabilityCall` branch in `runtime/kernel.py` **before** its existing submitting marker. A network queue inside the installed handler would record queued calls as possibly sent. Keep one top-level effect per process. Bind the OS operation ID to the full intent fingerprint (including step, arguments, descriptor/profile pin, principal and workspace preconditions). Reject changed intent on replay. Multiple waiters for the same operation subscribe to one execution. Transport request IDs only correlate replies within the owned session.

Store `mcp/call/<operation_id>` in the kernel's existing SQLite record store. Include process scope, intent and profile digests, original deadline/account, pool, FIFO sequence, owner generation, wire ID, dispatch state, delivery state and any result/evidence references. Allocate FIFO order with CAS on the pool sequence. Keep a versioned pool record for active typed owners (tool operation IDs or control record IDs). Compare call, pool, owner generation and current process-control revision together when claiming. On conflicting CAS reread and re-evaluate. Use OS conflict permits for mutations. Serialize external writes by server principal across the whole kernel in v1. Claim pool and mutation eligibility together, without holding either while waiting for the other.

| Durable boundary | Transition and crash rule |
| --- | --- |
| Validated → queued | Atomically record the intent, original charge and queue membership. No request can have been sent. After restart reconstruct FIFO from records. Recheck grants, fences, eligibility and deadline before claim. |
| Queued → withdrawn | Cancellation, expiry or revocation wins by CAS against dispatch. Return known-unsent, no remote hold. Scheduler deferral instead leaves the queued intent intact and ineligible. Skip ineligible entries, preserving order among eligible entries. |
| Queued → dispatch-intent | Atomically claim resources, allocate unique session/request identity and persist dispatch-intent **before** the first possible send. If the owner dies at any later instruction, preserve holds and mark uncertain unless durable evidence resolves the call. Never resend to fill the crash gap. |
| Dispatch-intent → terminal | Save content artifact first. In one record transaction publish its receipt, effect outcome and release of each justified hold. A crash before commit can leave an unreferenced artifact. Recovery still requires matching authenticated terminal evidence. |
| Receipt → delivery | Deliver only to the live authorized continuation under its current eligibility. A replay returns the same receipt. Cancellation fences future delivery even if terminal evidence arrives later. A stale owner cannot publish a result. |

Use the existing `OperationResult` fields. Pre-send denial/expiry maps to denied/failed or cancelled with `not_started/none`. A valid synchronous read reply establishes `confirmed_stopped/none`, including a reported tool error. A successful synchronous external write with contracted completion evidence maps to `confirmed_stopped/known`. A write error or malformed reply can leave partial effects. Record confirmed termination only with terminal evidence and keep `state=uncertain` while effects are unknown. On a lost response retain the physical endpoint hold, conflict protection and existing strict unknown-effect barrier. A cancellation acknowledgement, deadline or lease expiry cannot release these holds. A matched terminal response can release physical capacity while retaining an unresolved mutation conflict. Keep receipt, cancellation and delivery eligibility separate.

An HTTP cancellation owns a separate control when capacity permits. Settle that control alone on an empty 202, a complete bounded 400 rejection without a session mismatch, or a direct connection failure before send. Preserve the control on ambiguous delivery, including timeouts, interrupted bodies and 5xx responses. A tool receipt cannot settle the notification. Do not infer old control outcomes on restart.

On reopen fence the old owner and reconstruct all tool and control holds before admission. Resolve saved terminal receipts locally. Register a trusted reconciliation handler per tool alias and a control-evidence verifier per server profile. Give either the retained owner record, original principal, request fingerprint and any remote reference. For a write also supply its stored external key. Only evidence identifying that exact exchange and establishing the relevant termination or effects can settle its holds. A verified signed callback, a previously recorded matching terminal reply or an operator-imported provider receipt verified by the pinned adapter can settle offline. A timeout, expired session, missing remote record or operator assertion cannot.

For an active probe, v1 permits one read-only status exchange per explicit Resume, bounded by the configured `tuning.response_recovery_seconds`. Pin its evidence endpoint and principal in the trusted server profile and charge its actual configured physical pool. Permit a separate status pool only for independently provisioned capacity. Aliases sharing a backend limit use the same pool. Claim a free slot and persist a distinct control record linked to the original hold before sending. Permit only this evidence collection under the uncertainty barrier. A lost probe retains its own hold. If no authorized slot or evidence source is available, return unresolved immediately with the held owner, stage and pool. Submit zero probes, keep all applicable endpoint and conflict holds, and allow later matching evidence to settle them. Apply this rule to discovery and tool calls alike. Reinitialization and session cleanup also respect actual endpoint capacity.

On shutdown withdraw unsent tools, drain sent exchanges within the configured host grace in `tuning.native_shutdown_seconds`, and persist unresolved holds. Preserve original budgets, deadlines, immutable historical outcomes and cancellation fences.

### Recovery at the graph boundary

Keep the OS receipt available until the agent's continuation has consumed it.
Use the same operation ID as the observation key in the graph checkpoint.
If a driver exits after reading a receipt and before committing its next
checkpoint, return the retained observation again on restart. The graph
applies it once logically using that key. Never mark a receipt consumed simply
because a future woke up. An executor with a separate checkpoint store must
support idempotent consumption and compare the checkpoint revision before
advancing. Route any subsequent mutation through its own stable OS intent.

In `runtime/lifecycle.py` and `runtime/processes.py`, share one settlement
predicate for parking and hibernation. A terminal known-unsent operation has
no physical hold. An uncertain or possibly sent operation retains the relevant
holds. Keep queued intent resident in the first release. To implement managed
queued suspension later, move it by CAS into a durable unsent/suspended state,
release its queue ticket while preserving its original order and charge, and
record the executor checkpoint in the suspension acknowledgement. On readmission
reinsert the same operation under the new owner generation. Do not pass an
unfinished ordinary effect to today's settled-only hibernate method.

## Scheduler contract

The dispatch selector scans durable FIFO order for an eligible attached
driver. A busy canonical session, held discovery, session retirement or
occupied shared provider owner can block its own ticket. The broker still
compares the selected pool, process, eligibility and permit revisions
before any tool or discovery packet. Host-owned shared claims for the
account-backed search profile add a mutex across kernel journals. Only
the installed verifier can resolve its remote write disposition.

MCP ships independently of the standalone scheduler. Standalone mode treats a runnable process as eligible under current OS rules. Managed mode adds the scheduler's versioned eligibility gate to the same dispatch transaction. The scheduler may request only run, wait or preempt for one process. The kernel owns FIFO, scarce resources, conflict permits, credentials, dispatch and settlement.

| When the scheduler intervenes | OS response |
| --- | --- |
| Before remote send | A winning deferral CAS prevents dispatch. An unsent call stays durable and charged once. A preempt request can withdraw it from active admission into a resumable queued intent. Confirm suspension only after persisting an executor checkpoint and releasing its verified residency/permits. Otherwise report pending or unsupported. |
| While the tool executes | Mark preemption pending/draining. Keep residency and remote holds. Allow receipt collection/control I/O. Forbid new ordinary effects. No provider call or tool cancellation occurs merely because of preemption. |
| Result arrives while deferred | Persist settlement, release justified holds, set result available. Withhold continuation execution. Once the executor reaches its durable checkpoint it can acknowledge suspension. An authorized run on the same process rechecks grants, original deadline, checkpoint and owner generation, then delivers once. |
| Unknown or cancelled | Expose uncertainty or cancellation and retained holds independently. Observe late terminal evidence and fence cancelled delivery. A scheduler run cannot clear a barrier or revive a cancelled continuation. |

Publish redacted, revisioned observations containing process ID, eligibility, wait reason (`mcp_queue`, `mcp_reply`, `mcp_reconcile` or `result_ready`), resident flag, inference reservation, endpoint/conflict holds, checkpoint support and preemption acknowledgement. A cursor gap requires a fresh OS snapshot. The OS wakes on result arrival without inference. Readiness alone confers no scheduler authority. For the current executor, keep the resident while waiting and advertise suspension as unsupported until the same-process checkpoint/readmission port actually passes the tests below. Providers own token/GPU scheduling. The launch guarantee measures the process's **OS inference reservation**. It makes no claim about retained provider memory.

## Handoff acceptance fixtures

| Case | Setup and required observation |
| --- | --- |
| Independent external writes | Against one mock payment principal, run the same invocation, process, step and checkout arguments in two fresh journals. Observe two distinct persisted keys and checkout sessions. Reopen each journal and recover its original key and receipt with zero additional creates. Repeat with one lost reply and reconcile by its stored key. |
| Classification through Simple | An explicitly public task with public instructions and grant sends one query to public search. Return a restricted result longer than 8 KiB. Run both uninterrupted and with a checkpoint reload before the next decision. Verify full and excerpt digests, restricted labels, paired call ID and external-tool provenance. A project-only model receives zero submissions. A restricted-authorized model may consume the excerpt, but a query derived from it cannot reach public-only search. Reject a forged public checkpoint label. |
| Stateful session isolation | Run two batch invocations against a server that remembers a marker in session memory and a file in its working directory. A writes its marker. B sees empty state, A still sees its own value, and closing B leaves A usable. Repeat for HTTP session IDs and cookies. Block A mid-call and assert B queues and peak provider occupancy is one. |
| Last slot lost during discovery | At capacity one, kill the coordinator after initialize or tools/list reaches the server and before its final reply is recorded. On reopen assert one discovery control hold, zero tool sends, zero same-pool probes and an observable unresolved stage. Import authenticated terminal evidence for that exact stage and observe a single release. |
| Last slot lost during checkout | Drop the reply after the mock provider creates one session. Reopen with one tool slot and the write conflict held. Resume with only that pool returns unresolved, sends zero probes and creates zero additional sessions. With an independently provisioned status endpoint, one matched terminal receipt for the original key releases the justified holds once. Losing that probe leaves both pool owners visible. |
| HTTP session expiry and interrupted SSE | Return 404 on a catalog request with an expired session ID. Expect a fresh admitted initialize without the old ID and catalog revalidation. Separately close SSE after a priming event and before the checkout result. Expect one tool POST, zero resume GETs and the original uncertain hold until matching evidence arrives. |

## Build sequence and release tests

1. **SDK and registry.** Extend `ports.py`, capability registration, settings and public types. Implement the bound client and direct built-in projection first. Add optional feature negotiation and pin the new record format only in MCP-enabled fresh state. Compare omitted-MCP configuration serialization and direct operation IDs with baseline fixtures. Editing the adapter changes its source-based program digest. Reopen historical programs only under their original pins or an explicitly qualified compatibility rule. Test identical grants and outputs across existing Python calls and the in-process MCP adapter, including denied shell, stale writes, named checks, replayed notifications, no-workspace completion and cross-process artifact denial.
2. **Broker and transports.** Add `runtime/mcp.py` for the broker and `runtime/mcp_transport.py` for async wire I/O. Integrate dispatch, journal CAS, result translation and reconciliation into kernel open/execute/close and Resume. Run the pinned Everything Echo smoke over stdio and loopback Streamable HTTP, then run controlled fault fixtures. Verify handshake, catalog drift and pagination, streamed/JSON replies, ownership, bounds, revocation, malformed replies, disconnects and no hidden resubmission. With two agents sharing capacity one observe at most one remote call. Repeat with capacity three and eight calls, observing at most three.
3. **Failure injection.** Kill the owner after enqueue, after claiming but before send, after server-side mutation, after the receipt transaction and before delivery. Count actual fixture mutations. Queued calls can be withdrawn safely. Ambiguous sends remain held. Terminal receipts replay once. Race cancellation, eligibility changes, grant revocation and a late reply. Every outcome must agree with the winning journal transition and leave exactly the justified holds.
4. **Agent experience.** Ship a deterministic search fixture, an example configuration, and a scripted Simple run from the normal CLI. Assert decide → external search → final, stable evidence on replay, zero extra inference for tool waiting, corpus lookup still works, and two batch invocations cannot read each other's results. Add a travel fixture with weather, hotel search and an idempotent mock checkout. Introduce a new tool by configuration or typed registration alone. Run without API credentials or a real booking.
5. **Concurrency and scheduler.** On one kernel with two available residents and one inference slot, block A on a tool after its completed model turn. B must finish a model turn before A's reply. Check both admission records and ordering at the fixture. Drive the four scheduler cases above with a deterministic process-control stub. Require full same-process suspension/readmission only when shipping that scheduler capability. A queued deferred call must survive restart with its original account and deadline. Prove pending preemption cannot cancel a booking, release a pool slot early or trigger delivery.
6. **Integration.** Run the existing capability, runtime, OS, general-agent, inference-lifecycle, workspace and recovery suites plus the new transport/crash fixtures. Update the exported settings inventory, CLI examples, module ownership and runtime feature negotiation in the implementation change. Run the documentation and graph validators. Fixture evidence qualifies OS semantics and wire interoperability at the selected revision. Record live server or provider qualification separately per deployment.

The November MCP investigations and scheduler compatibility audit remain the evidence for these decisions. FIX-0032 covers generic tool authority, FIX-0117 and FIX-0141 cover uncertain execution and deadlines, FIX-0135 with FIX-0189 covers residency, FIX-0183 fixes the scheduler authority boundary, and FIX-0208 establishes single-kernel batch hosting. See `development-docs/FIXES.md`.
