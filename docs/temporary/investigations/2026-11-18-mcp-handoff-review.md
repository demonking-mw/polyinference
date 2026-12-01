# MCP implementation handoff review

**Approved for SWE implementation** on 2026-11-18 after independent review
of the FIX-0215 working-tree specification on `feature/mcp` at base `66a9bd33`.
The first review returned the design to its author. Its findings are retained below.

## Second review

| Earlier blocker | Why the revised contract is implementable |
| --- | --- |
| Independent checkout writes | A fresh journal gets its own namespace. The stored provider key survives reopen and reaches the reconciler even if the create reply was lost. The mock provider must count two creates across independent journals and zero extra creates on replay. |
| Simple observation labels | The graph checkpoints receipt-bound references for the full result and excerpt. The next model turn resolves the references and carries a paired external-tool context part. The fixture covers a forged label, a reload, zero submissions to a project-only model, and a derived query denied at public search. |
| Stateful sessions | Each invocation and authority partition owns its child or HTTP session. All partitions charge the same underlying provider pool. The fixture checks private state, independent cleanup and peak occupancy together. |
| Discovery and recovery at capacity one | Discovery journals its own owner before send. The waiting tool remains known-unsent. An unavailable probe slot produces an immediate unresolved result with zero probe traffic. Verified evidence or an independently admitted status exchange can settle the exact hold. |

Engineering comment: also exercise the profile qualification rule with two
isolated HTTP clients and a fixture that retains private state by shared
credential. That profile should fail qualification even when reply IDs and
cookie isolation are correct. Run the handoff fixtures for release sign-off.

## Reuse recommendation for the designer, 18 November

Disposition recorded in FIX-0218. The build guide selects the Python SDK's
typed messages and the Everything fixture. It defers the conformance runner
after inspecting its launch path and pinned dependency tree. The evidence
and engineering instructions are in the build guide's reuse section.

Keep the approved handoff and add one bounded dependency decision to the
transport work. These three upstreams cover different sources of rework.

| Repository | Proposed use and justification |
| --- | --- |
| [MCP Python SDK v1.30.0](https://github.com/modelcontextprotocol/python-sdk/tree/v1.30.0) | Evaluate the typed protocol messages and client components as an optional dependency. This maintenance-line release targets the selected 2025-11-25 protocol. Its declared Python, httpx and Pydantic ranges accommodate the checkout's pins. Confirm a clean Python 3.10 resolution before selecting it. |
| [MCP conformance framework](https://github.com/modelcontextprotocol/conformance) | Run a pinned set of applicable client scenarios in CI. The harness starts a test server and captures the client's messages. Start with initialization, record which scenarios ran under 2025-11-25, and rerun the same set on dependency upgrades. This gives the team an external check on protocol behavior. |
| [Everything reference server](https://github.com/modelcontextprotocol/servers/tree/v2.5.0/src/everything) | Use the fixture from this tag for a credential-free `echo` smoke test through the production adapter over stdio and Streamable HTTP. Pin the echo descriptor and grant that alias alone. A separately implemented peer catches assumptions shared by two local mocks and avoids writing another happy-path server. |

The SDK can refresh its schema cache with an additional `tools/list` after
a successful call. Its HTTP transport can reconnect with a GET after a stream
ends with an event ID. Both matter to the journal's accounting of actual
traffic. [Client session](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/client/session.py#L353-L385)
and [HTTP transport](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/client/streamable_http.py#L409-L435).

Suggested engineering timebox: one day to resolve the optional dependency and
trace discovery, one successful call and one interrupted call. Verify the
pre-send journal record, enforced read bounds, one tool POST and zero resume GETs.
Use upstream components where supported public interfaces satisfy these checks.
For a failing transport, retain the typed messages and implement the narrow
bounded I/O path with the existing subprocess/httpx primitives. Keep grants,
classification, admission, settlement and the crash fixtures in PolyInference.
The review inspected published source. Dependency resolution and wire traces
remain engineering work.

## Decisions to keep

The original findings below describe the working tree before FIX-0215.

The outbound client gives the OS-resident agent the external search it needs.
The in-process projection preserves existing file, shell and delivery grants.
Simple selects a search tool at its existing lookup boundary. A completed
model turn followed by a direct tool effect can leave the inference slot
available to a second resident. Native callbacks execute inside the parent
reservation, which justifies excluding outbound calls there. Inspect
`runtime/kernel.py` under `src/polyinference/` and FIX-0190 and FIX-0208.

Keep the single-kernel admission scope, durable claim before send, distinct
termination and effect certainty, and delivery fence after cancellation.
The scheduler can defer a process while the kernel records a late receipt.
Its release can be independent of MCP because ordinary dispatch already has
an OS owner. The two-resident, one-inference-slot fixture measures the
specific concurrency property the design promises.

## Decisions required before engineering handoff

1. **Give external writes a durable identity across fresh journals.** The
   local key hashes invocation ID, process ID and step. Batch invocation
   names are unique within one manifest. A later batch can reuse all three
   names against the same payment principal after the first journal drains.
   A provider key derived solely from that local ID then repeats. Depending
   on provider behavior, the second checkout could receive the first session
   or a duplicate-key error. Choose an identity namespace persisted before
   first dispatch, unique for independent runs and restored on reopen.
   Specify how the adapter and reconciler receive it. With one mock provider,
   two fresh journals using identical step names should create two distinct
   sessions. Reopening either should recover its original key and receipt.
   See the identity formula and travel example in the specification,
   `general_agents/os_v1.py` (`run_v1_batch`) and the default run ID in
   `runtime/kernel.py` (`KernelRuntime.__init__`).

2. **Carry classification and provenance through Simple's checkpoint.**
   The proposed lookup returns a string. Today's graph stores that string as
   its observation and interpolates it into the next prompt. The adapter
   wraps that whole prompt as user data, and `Artifacts.put` assigns
   `project`. A restricted tool result could consequently reach a model
   authorized for project data. In the other direction, the public search
   example needs a trusted source for the public input label. Specify the
   launch input, retained observation reference, classification and tool-data
   provenance the adapter passes to the next model or derived tool call,
   including after truncation and checkpoint replay. A restricted result
   followed by a project-only model must produce zero provider submissions.
   An explicitly public task and public query should reach the public search
   fixture. Trace `build_simple`, `V1AgentIO.model`, `Artifacts.put` and
   `ProcessPolicy.data`.

3. **Choose who owns a stateful server session.** One stdio child per
   configured server per kernel has one working directory. Two concurrent
   invocations cannot each have the promised private directory in that child.
   HTTP sessions may also retain server-side data. Correct reply routing
   and artifact grants protect local delivery, but cannot isolate a server's
   session memory. Specify which invocations may share a session, the
   state-isolation guarantees required of a shared service and who owns
   cleanup. One option is an invocation-owned session and working directory
   with capacity still shared by provider pool. Use a fixture that remembers
   the previous call in its session or working directory. B must be unable
   to obtain A's value, and both must still respect capacity one.

4. **Define admission and recovery for discovery and reconciliation.**
   The design retains the sole pool slot after an ambiguous
   `initialize` or `tools/list`. Its documented operation journal and
   per-alias reconciler describe a tool dispatch. A crash during discovery
   can precede any tool send or remote tool reference. The design also
   permits a maintenance status request while an uncertain write holds the
   sole slot. Routing status through the same full pool can block recovery.
   Bypassing it could exceed actual service capacity. Specify durable
   ownership and release evidence for discovery, plus which capacity and
   endpoint a status probe uses. A deployment can explicitly stay unresolved
   if it has no independently admissible source of evidence. Kill the owner
   during discovery and lose a checkout reply in separate capacity-one
   fixtures. On reopen, assert the exact holds, zero tool resubmissions,
   and either authorized settlement or an observable unresolved state.

## Additional engineering comments

- The fixed 2025-11-25 tools profile is a reasonable bounded target. Add
  HTTP cases for an expired session ID (404 and a fresh initialize) and a
  server that intentionally closes an SSE stream before its final response.
  Specify whether to resume the stream under the original deadline or to
  require continuously delivered streams for qualification. Reading a
  resumable stream uses GET and does not require repeating the tool POST.
  [MCP Streamable HTTP transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- Define what the direct-only compatibility test compares. `V1AgentIO`
  hashes the adapter source bytes into its program pin. Editing that module
  changes the pin even when MCP is disabled. Qualify omitted settings and
  direct operation IDs separately from reopening historical programs under
  their original source or an explicitly supported compatibility rule.

The designer can close the review by putting the chosen rules and expected
fixture outcomes in the build specification. Engineering owns implementation
and running those fixtures. A local check with the repository's digest and
canonical serialization produced the same key for identical triples in two
journal scenarios. A temporary artifact store assigned `project` to freshly
wrapped text. The remaining findings come from source and protocol review.
No live MCP server, payment provider or scheduler was exercised.
