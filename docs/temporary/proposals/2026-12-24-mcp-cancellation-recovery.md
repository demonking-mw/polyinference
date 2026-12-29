# MCP cancellation recovery across restarts

Proposed follow-up to #26. The patch only classifies live cancellation attempts.
Old uncertain controls have already lost their transport outcome. A completed
tool does not tell us what happened to its cancellation.

## Evidence and recovery

Record the start of each HTTP cancellation with the exact control owner,
tool owner, endpoint profile, principal, session generation, wire ID and
outbound fingerprint. Pair it with a durable outcome from the transport or a
pinned provider verifier. Store only a reason and evidence digest. Exclude
credentials, response bodies and tool arguments.

On restart, rebuild outstanding owners before admission. For an open record,
check for matching verified evidence. Settle just that control with the
existing fenced transaction. Keep the original tool's termination, effects
and delivery fence independent. Never resend an unknown request. Preserve
unresolved owners across replay and tell operators which evidence is missing.
Historical records without proof must stay held.

## Before enabling automatic recovery

Test crashes between send, receipt and journal publication. Reject a repeated
receipt, a stale generation and evidence from a different account. Check
concurrent recovery, legacy records, and an outstanding external write. Require
the same holds after two restarts as after one and no duplicate network calls.
Decide which additional HTTP statuses each provider guarantees are terminal
before widening the live rejection rule.
