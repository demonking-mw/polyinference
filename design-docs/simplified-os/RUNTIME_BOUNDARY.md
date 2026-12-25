# Runtime and agent boundary

Read this before changing the coding agent or OS. These rules apply through the
public runtime ports; general programs can use them without the coding application.

## Responsibilities

| Function | OS responsibility | Calling agent responsibility |
| --- | --- | --- |
| Process lifecycle | Register identity, enforce uniform limits/resident admission/deadlines, start/wait/cancel/finish, release settled residency through hibernation and retain outputs/unfinished effects | Supply the program/continuation and decide what work to do; explicitly identify control processes |
| Inference | Admission, context/output bounds, provider transport, usage, durable results and uncertainty | Supply context, role binding and response grammar; interpret the result |
| Brokered tools | Check capability grants, input schema, effect class, identity and workspace preconditions; invoke the installed handler | Choose which existing capabilities to grant; supply application-specific handlers/instructions where needed |
| Workspaces and commands | Optional private file views, scoped edits, shell exclusion, source evidence and temporary tool environments | Select paths, read/build closure and checks; request authorized scope changes |
| Records and publication | Atomic compare-and-swap, immutable objects, ownership and receipt replay | Validate application objects and install any program-specific publication policy |
| Artifacts and delivery | Store/read artifacts; deliver explicit files with baseline conflict protection | Decide which artifacts constitute the result and when it is acceptable to deliver them |
| User messages | Persist and display plain text in the UI and terminal with operation replay protection | Grant `user.notify`, decide when to speak, and supply the message content |

The optional MCP tools port binds an invocation to an existing process and
its grants. The OS owns outbound exchanges, egress, capacity, receipts and
recovery. A process can await a tool alongside other agents' inference.
Application code owns tool choice and domain-specific evidence.

The OS does not require a TaskSpec, coding verdict, source edit, test or commit for
a general process to complete. A process may return artifacts or no output. The
bundled agent still requires its reconciliation, assessment and acceptance flow.

The runtime schedules bounded model operations. Token/GPU scheduling remains in
the inference server; agent continuation does not expose hidden reasoning state.

### Scheduler boundary

The managed workspace and batch hosts use process-level eligibility, waiting
and requests to yield. A policy has read-only observations. The host's routing
adapter presents a qualified candidate to the kernel within the original
permissions. The OS checks actual authority, capacity, quota and resource
ownership before handoff. A policy decision cannot dispatch a request, settle
an attempt, free a worker or broaden any grant or deadline. A preemption
request remains pending until the OS reaches a safe boundary. Scoped
`runtime/process-control` version 1 is optional and available only with an
attached controller. See `docs/modules/scheduler.md`, the original authority
correction in `development-docs/FIXES.md#fix-0183` and the current product
requirements in `docs/temporary/proposals/2026-12-15-scheduler-design-requirements.md`.

The OS resolves the declared local token pair and enforces it alongside generic
resource, authority and effect guarantees. Cloud per-call token limits belong to
the provider. The coding agent owns one-file local edit contracts, required cloud
placement, semantic recovery and source-backed acceptance. Private passing or
failing check receipts can inform review without granting permission to publish.

- [Repository integration and retained source](boundary/repository.md)
- [Capability registration and model calls](boundary/capabilities.md)
- [Implement MCP tool calls for PolyInference agents](boundary/mcp.md)
- [Workspace authority and publication](boundary/workspaces.md)
- [Operator Resume, replay and compatibility](boundary/continuation.md)
- [Context preparation and output recovery](boundary/inference.md)
- [Inference retry and model fallback](boundary/retries.md)
