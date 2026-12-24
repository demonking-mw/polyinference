# MCP reply evidence across restarts

**Proposal only · 24 December 2026.** Issue #25 fixes the handling of a
matched read response inside a live exchange. A separate design could retain
enough evidence to describe what happened if a worker dies between receipt
of a frame and publication of the operation result.

## What the journal could record

Extend the request history proposed in `2026-12-24-request-lifecycle-recovery.md`.
Associate a bounded receipt with the admitted operation, session generation,
wire ID, method, profile pin and request fingerprint. Record whether the
envelope matched, whether the reply was final and whether its contents passed
validation. Keep input data, rejected payloads, credentials and validator
messages out of this record. Store cancellation and cleanup exchanges separately.

## Recovery rules to evaluate

Reconstruct the view from committed records under the coordinator lock.
Prefer the existing terminal receipt and never replay the tool to infer an
outcome. If a separate receive record exists, verify the entire identity and
profile before considering a read settled. The broker would still publish
one receipt with the capacity change, accounting and delivery decision.
Writes require the pinned verifier to establish effects. Missing evidence,
ambiguous continuations and old journal entries stay unresolved.

Start by comparing a read-only reconstruction with the live broker. Test
crashes before and after both commits, reused IDs on different sessions,
late cancellation, duplicate events, retention gaps and partial writes.
Measure the cost of a second durable write before changing dispatch.
