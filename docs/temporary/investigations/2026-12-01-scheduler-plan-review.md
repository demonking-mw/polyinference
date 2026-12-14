# Scheduler engineering review

1 December 2026 · Two independent reviews of the working-tree design on `feature/sch` at `7179b07`. Each reviewer received the engineering plan path and inspected the checkout. The second read the revision produced after the first review. Neither reviewer changed runtime code.

## First review

**Verdict: revise before implementation.** Direct-mode baseline measurement could proceed. Increment 2 needed a stronger checkpoint contract.

| Finding | Evidence and disposition in the plan |
| --- | --- |
| Two effects can occur inside one graph node | Simple decides then looks up. Research can plan then repair, or fetch evidence then extract, before the node returns. The managed topology gives each effect a node and commits its intermediate state. Test crashes between both actions for local corpus and MCP. |
| Two writers can advance from one checkpoint | The reviewer used two SQLite connections with the installed LangGraph saver. Both observed the same parent and committed distinct children. The plan requires a journal-owned head, fenced writes and a file-backed takeover fixture. |
| A configured HTTP token counter can receive the prompt before admission | Kernel context measurement calls the remote counter before model reservation and can repeat after trimming. The pilot uses local measurement and rejects a candidate when a required hard bound cannot be proved. Count POSTs and generation POSTs separately at the peer. |
| Binding-wide cooldown can silently substitute a different model | The existing fallback selector may choose the retry model for a sibling's first call. The plan identifies retry profiles by model and effort, and a preferred-only call bypasses alternate selection. |
| Restart can reset earned token-fit protection | Admission stores the lane cursor and bypass counts in memory. The managed plan persists per-pool tickets, cursor and counts with the physical grant. Crash immediately after the third bypass. |

## Second review

**Verdict: revise before implementation.** The reviewer exercised LangGraph 1.2.16 with delayed saves. The other findings below came from inspecting specific call paths.

| Finding | Evidence and disposition in the plan |
| --- | --- |
| A successor can start before its predecessor commits | In the probe, the next node started before the delayed save entered. Synchronous durability reversed the order. Managed invocation now requires synchronous durability and a committed-head check at registration and dispatch. Delay or reject the save and count successor sends. |
| Legitimate START writes can precede the initial durable head | The probe observed this even with synchronous durability. The plan scopes provisional START writes to one launch and epoch. Only a matching, verified input checkpoint may publish the first head. |
| Editing the direct graph or adapter changes saved program identity | `program_ref` hashes both source files. The workspace checks that digest before running a saved chat. The plan puts managed code in separate files and requires reopen tests from pre-change fixture state. |
| Invalid application output can keep a settled effect eligible for delivery | Writer rejects invalid evaluation fields before returning its node update. The managed app records a consumed rejection or its one authorized repair edge. Exercise two restarts and an independent sibling. |
| A mistyped timing override can leave the real tool unconstrained | Simple uses `lookup-0`; Research uses `evidence-0`. The plan defines the bounded keys per design, a timed manifest and launch-time validation before any send. |
| Local retry caps can shorten an account-wide provider hold | HTTP normalizes and caps retry delay. Native errors lose some structured distinctions. The plan preserves provider hold time separately and admits one account probe after expiry. |

## Verification boundary

The saver probes used in-memory databases and a delayed saver. They establish library behavior. The predicted application failures and the file-backed, process-kill and peer-count acceptance tests require a managed implementation. Nine existing offline residency, restart, physical reservation, MCP replay and labelled-evidence tests passed in the parent checkout. Both reviewers assessed the version they received. The final edits address the second report and await the owner's inspection.
