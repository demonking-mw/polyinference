# Search recovery across workspaces

**Proposal only · 24 December 2026.** Issue #24 separates browser setup from
conversation submission for one Search operation. A broader design could
help operators understand and recover outstanding requests across workspaces.
This would build on `2026-12-24-request-lifecycle-recovery.md`.

## Reconstruct the history

Associate each account reservation with its journal, operation, owner generation
and physical attempt. Record setup, authorization, provider acknowledgement
and verified completion in the existing stores. Keep message and conversation
identifiers private. Do not record session headers, prompts or browser credentials
in monitoring. Differentiate the MCP worker receiving a call from the browser
submitting a conversation.

On restart, reconstruct the last confirmed stage from committed records and
receipts. An account owner may belong to another journal. Show only the
operator's authorized view. An absent receipt cannot prove that no request
reached the provider. Never submit another conversation to recover history.

## Verify outstanding requests

If a supported provider lookup becomes available, have the pinned adapter
match a durable identifier to the original message and account. Import only
verifiable outcomes. Preserve all holds on conflicts, partial evidence or
missing identifiers. Keep legacy journals on their original verifier until
an explicit compatibility plan has been tested. No automatic expiry.

First compare a read-only view with current operator diagnoses. Test concurrent
workspaces, crashes around each commit, delayed workers, duplicate responses,
revoked accounts, changed program pins and interrupted reconciliation. A future
change to let unrelated work proceed would need independent proof that grants,
capacity, ordering and other effects are isolated.
