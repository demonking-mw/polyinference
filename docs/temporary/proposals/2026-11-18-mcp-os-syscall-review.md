# PolyInference OS MCP first-release review

Reviewed 2026-11-18 on `feature/mcp` at `66a9bd33`. Design questions and
proposed launch scope for owner review.

Resolved on 18 November in `design-docs/simplified-os/boundary/mcp.md`.
The implementation target serves OS-resident agents and ships outbound tool
calls together with the common built-in interface. This supersedes the
inbound-first recommendation below. The questions remain as decision history.

## Questions to answer before implementation

1. **Which direction ships first?** Should v1 expose existing OS capabilities
   to MCP clients, let the OS call external MCP servers, or support both? Which
   agent or external client must demonstrate each direction at launch?
2. **What is the syscall identity?** How does a caller bind to an OS-issued
   principal and process, workspace, grant and deadline? Who may create that
   binding? How does a reconnect replay the same intent if its MCP request ID
   changes? Which parts may the caller supply and which must the OS derive?
3. **What exactly must an inference-free wait release?** Is zero OS inference
   reservation sufficient, or must the provider also attest that generation
   stopped and GPU memory became reclaimable? Is a completed model turn
   followed by an OS tool call acceptable for v1? Must in-turn native Codex
   callbacks provide the same guarantee at launch?
4. **What can the scheduler preempt?** Can a process yield only between
   settled effects, or should an MCP-blocked continuation park while the OS
   retains the remote hold? Can a late result make it ready while the
   scheduler has deferred it? Who triggers readmission, and what resource
   release evidence may the scheduler rely on?
5. **Who hosts and meters the broker?** Is one kernel per deployment
   sufficient, or must tool admission be shared across kernels or survive UI
   exit? What identifies a serial or concurrent endpoint pool, and which
   limits apply to waiting residency, in-flight requests, remote execution,
   rate and mutation conflicts?
6. **What proves completion or safe cancellation?** What durable states
   distinguish queued and known unsent, possibly sent, remotely stopped,
   effect settled and delivered? Which endpoint supplies status or
   idempotency evidence after a lost acknowledgement? Who may reconcile
   an unknown outcome, and what work stays blocked until then?
7. **How do existing file tools map to MCP?** Which read, write, patch and
   delete operations are independently grantable? Should a client see
   workspace-relative paths or opaque handles? How are reads paged, stale
   generations rejected, and attached user edits preserved?
8. **Which execution modes may MCP invoke?** Which clients can run an
   allowlisted argv command, a named check or a foreground script? Which
   workspace, sandbox, environment, timeout and output bounds apply? What
   separate grant, if any, permits network or secret access?
9. **Where does v1 end?** Which capabilities should stay host/operator-only
   at launch, including process creation, model submission, publication,
   workspace commit and Resume? Which target MCP clients, transports and
   protocol revisions need qualification? Do remote tasks or server-driven
   input requests belong in the first release?
10. **What may leave the OS?** Who configures trusted endpoints and
    credential identity, grants specific tool versions, approves argument
    egress and decides what results can be passed back into model context?
    How are changed schemas, revoked access and sensitive receipts handled?
11. **What is the launch proof?** Can a general agent run without a coding
    workspace, a scoped caller use files and shell through the same broker as
    today, process B infer while A awaits MCP with one inference slot and
    available residency, and a restart recover or retain an uncertain write
    without executing it twice?

## Facts from the checkout

- The public SDK already supplies a syscall-like boundary. A `CapabilityCall`
  enters the kernel with a stable operation identity. Its broker checks the
  process grant, descriptor and effect class, arguments and any workspace
  ownership or generation before executing the installed handler. Existing
  MCP-named fields in the wire model are vocabulary for a future transport.
  See `docs/modules/sdk.md`, `docs/modules/capabilities.md`,
  `design-docs/simplified-os/RUNTIME_BOUNDARY.md` and
  `development-docs/FIXES.md#fix-0032`.
- The 13 November proposal primarily describes the OS brokering outbound calls.
  An inbound MCP server would present the OS's granted operations to clients.
  Both directions can use the same OS effect contracts while having different
  caller-identity, transport and trust requirements. MCP defines tool discovery
  and invocation, and the OS must enforce its own grants on invocation. See
  `docs/temporary/proposals/2026-11-13-mcp-support-design.md` and
  the [MCP Python SDK protocol overview](https://py.sdk.modelcontextprotocol.io/get-started/first-steps/).
- The host can validate, dispatch and wake a continuation without inference.
  The current direct capability branch sits outside inference admission.
  Inside a native `AgentJob`, a broker callback is awaited inline and the
  parent retains its admission reservation. A completed raw or tool-free
  native turn followed by a separate capability call is the first path to
  qualify. Provider suspension and physical release require evidence from
  the provider. See `docs/modules/inference.md`,
  `docs/modules/general-agents.md` and `development-docs/FIXES.md#fix-0190`.
- The OS implements cooperative cancellation, fenced parking and settled
  hibernation. Parking requires settled effects and released permits.
  Hibernation releases residency after its checks, and `Processes.start`
  rejects paused processes. The standalone scheduler and its proposed
  `run`/`wait`/`preempt` interface are pending. It decides individual-process
  eligibility. The OS owns operation admission, dispatch and confirmed release.
  Share factual wait and settlement observations with the future scheduler so
  an MCP waiter can be inference-free while retaining other resources. See
  `docs/modules/processes.md`, the scheduler documents below and
  `development-docs/FIXES.md#fix-0189`.
- The existing capability branch marks submission before awaiting the handler,
  so an outbound queue inside a handler cannot cleanly establish known-unsent
  work. More than one kernel requires explicit shared admission where a real
  endpoint is shared. The concurrent CLI batch demonstrates a single-kernel
  hosting pattern. Uncertain tool effects retain their barriers and original
  accounts and deadlines. See `development-docs/FIXES.md#fix-0117`,
  `#fix-0141`, `#fix-0190` and `#fix-0207`–`#fix-0208`.

## Proposed common capability batch

Start by exposing the OS capabilities through an inbound MCP server. Qualify
one client against the existing broker, then add outbound transport for the
external tools the owner selects.

These seven families are the initial OS surface. Each invocation uses its
existing grant, and a general process can complete without a file or shell grant.

| Order | Capability family | Existing basis and decision to carry forward |
| --- | --- | --- |
| 1 | Discover granted tools and invoke a pinned schema | Project the capability registry through MCP discovery and calls. Enforce process/workspace authority at execution. |
| 2 | Observe and control owned operations | Provide durable operation identity, status, wait/result retrieval and authorized cancellation intent. Surface known-unsent, uncertain and terminal evidence. |
| 3 | Store and read bounded artifacts | Reuse content-addressed artifact ports with scope checks and bounded references for inputs and large results. |
| 4 | Inspect files | Map `files.list`, `files.read` and `files.search` to the existing scoped broker with existing paging and limits. |
| 5 | Modify files | Map `files.write`, `files.patch` and `files.delete` with separate grants and existing generation/content checks. |
| 6 | Execute shell and named commands | Map `shell.run` and `checks.run` through their existing policies. A named command can be generic while the calling agent owns any acceptance meaning. |
| 7 | Deliver outputs and notify users | Map `outputs.deliver` and `user.notify` with destination conflict protection and replay-safe receipt or delivery. |

The full compatibility inventory should also cover process and model ports,
workspace creation and retention, record publication and exclusive permits.
Classify each as client-callable, delegated or internal before mapping it.
The SDK, command, workspace, storage and delivery module guides describe the
current authority and limit contracts.

## Scheduler and fix reading route

- Start with `docs/temporary/proposals/2026-11-08-standalone-scheduler-design.md`.
  Read `2026-11-08-scheduler-os-support.md` §§1.3–1.6 for the control,
  dispatch and preemption gaps, and `2026-11-08-scheduler-process-policy.md`
  §§2.4–2.6 for observations, process policy and preemption receipts. The
  compatibility audit is
  `docs/temporary/investigations/2026-11-09-scheduler-os-impact.md`.
- In `development-docs/FIXES.md`, read FIX-0032 for the syscall boundary,
  FIX-0034 and FIX-0036 for file and harness authority, FIX-0117 and FIX-0141
  for execution certainty and inherited deadlines, FIX-0135 for residency
  with the current-state correction in FIX-0189, and FIX-0182–FIX-0183 for
  scheduler compatibility and authority. FIX-0190 is the previous MCP
  investigation. FIX-0207–FIX-0208 cover single-kernel concurrency.
