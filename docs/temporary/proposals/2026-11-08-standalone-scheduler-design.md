# Standalone scheduler for PolyInference

Research and design report · 8 November 2026 · authority corrected 9 November 2026
· **Standalone scheduler proposed**

The 18 November MCP integration uses process eligibility at two boundaries,
tool dispatch and continuation delivery. The kernel collects a reply even
while a process is deferred. The scheduler observes queue, reply, settlement
and checkpoint state and may subsequently admit that same process. Part 1
defines the OS transitions and Part 2 defines the scheduler response.
The implementation contract is `design-docs/simplified-os/boundary/mcp.md`.

**V1 authority rule:** the standalone scheduler controls only whether an individual
OS process may run, must wait, or must be preempted from the running set. **The OS
distributes resources.** It selects authorized execution destinations, allocates
capacity, enforces account/quota limits, dispatches operations and establishes safe
resource release. A scheduler admission decision grants no resource entitlement.

This clarification supersedes the earlier draft's operation-level scheduling,
endpoint-selection and resource-claim powers, and the same ambiguity in the first
OS impact audit. Earlier investigation/verification receipts remain historical in
`development-docs/FIXES.md#fix-0180` and `development-docs/FIXES.md#fix-0182`; the correction is
recorded in `development-docs/FIXES.md#fix-0183`. The existing runtime is not changed here.

Implementation preparation: the [9 November OS impact audit](../investigations/2026-11-09-scheduler-os-impact.md)
traces Part 1 against current source and the fix history. Read its physical-attempt,
binding-fence, deferral/resume and provider-ownership requirements before implementing
OS support. It adds no scheduler or runtime behavior and preserves this proposal.

Source baseline: checkout `ae58af5b35f31a722d98a19837f1974a4feb8769`, branch
`fix/status-missing-db`, including the pre-existing uncommitted Haiku preset and
documentation changes. This report develops the supplied scheduler research and
the existing next-iteration proposal (`development-docs/next-iteration.md#quota-aware-task-scheduler`).
Source findings below describe this checkout; proposed interfaces and numeric
policy defaults describe work still to implement. No saved run is migrated.

The 13 November implementation audit in Part 1 identifies the OS mechanisms
already in code and the remaining scheduler integration work.

**Recommendation:** build one replaceable process-admission/preemption service
above the OS. It ranks already-submitted individual processes using importance,
time sensitivity and aging, then issues process eligibility decisions. The OS
independently manages a shared resource broker across all managed runs and all
their operations. Start with cooperative process preemption at safe boundaries.
Only the OS may use an adapter's verified interruption/checkpoint capability.

**14 December pilot decision.** Each program selects a specific model, a
supplied or custom model set, or Auto (default). The application qualifies
models for each phase. The OS chooses a permitted route for a fresh step
using current capacity. The scheduler continues to rank processes only.
Keep `DistributionPolicy.fidelity` for declared execution distribution and
enforce placement, data and harness rules independently. The earlier queue
handoff’s model quality ranking is superseded. Training or invoking a learned
router is outside the pilot.


- [Scheduler design requirements](2026-12-15-scheduler-design-requirements.md) — Twelve must-haves, ownership boundaries and acceptance tests for the scheduler sprint.
- [Proposed OS support for process scheduling](2026-11-08-scheduler-os-support.md)
- [Proposed scheduler process policy](2026-11-08-scheduler-process-policy.md)
- [Scheduler kickoff questions](../investigations/2026-11-19-scheduler-kickoff.md)
- [Implement work-conserving queue selection and bounded waiting](2026-11-19-scheduler-queue-selection.md)

The [scheduler implementation guide](2026-11-19-scheduler-implementation.md) governs the post-MCP build. Its 15 December revision maps the requirements to the batch SDK, process controls, account gates, recovery and pilot tests. Use it over the earlier policy sketches. Prove the direct concurrent runner works with the policy package removed.
