# Concurrent agents, MCP queue decisions and ChatGPT Search evidence

Status: historical fixture and pre-migration evidence. The live
`qualification_required`, rendered-UI and citation-only observations below
describe the superseded provider. Current behavior is in `docs/modules/mcp.md`;
FIX-0249 records the CLI-workflow migration and successful live receipt.

20 November 2026 · Ubuntu 22.04 on WSL · `feature/mcp` working tree based on `85e1f30`.

The installed batch CLI completed five concurrent invocations on one kernel with three searches using the same synthetic ChatGPT account. The independent Research entry reported while all three ChatGPT lookups were still outstanding. A second run used three distinct coordinator processes and showed both serialization on one account and overlap across two accounts. A forced coordinator kill recovered the original ChatGPT operation from late terminal proof and completed the agent with one retained Search receipt. At that historical revision the live path stopped before enrollment. The browser fixture and scripted inference results below measure runtime behavior under known inputs; they do not describe the current browser transport or result schema.

## What the OS did

Elapsed CLI times start when the harness starts its loopback inference listener. Queue times below come from the operation's enqueue and claim timestamps in SQLite. Supervised SDK cases use real process admission and gated peers.

| Scenario | Observed result |
| --- | --- |
| Five entries on one kernel | Two Simple and one Research entry used one ChatGPT Search account. A fourth entry used a separate MCP profile for Research. The fifth was document-only Simple. All five completed. ChatGPT tickets 1, 2 and 3 took 0.667, 3.825 and 8.124 s to claim. At 2.823 s the three ChatGPT tool processes were resident with zero inference tokens. One held the tool slot and two were queued. Independent Research reached its report turn at 3.203 s during the first search. An identical batch replay exited successfully with zero additional inference requests, peer calls or ChatGPT receipts. |
| Three CLI processes and two accounts | Two journals shared one private account ledger. The first held Send intent from about 1.86 to 5.84 s. The second claimed the same account around 6.33 s and entered Send intent around 6.37 s. The independent account entered Send intent around 1.87 s and finished around 5.86 s. All three agents completed. Each account peaked at one active owner. |
| Busy discovery or busy session, capacity three | With first discovery gated, two independent sessions in its pool sent tools before the gate opened. With a tool holding session A, its queued sibling stayed behind the mutex while a different session sent. Eight supervised callers observed peaks of exactly one and three at configured capacities one and three. |
| Session retirement and driverless ticket | During a gated close, independent C reached the peer. Shared-session A and B made zero sends until retirement settled, then completed in order with one replacement session. When A's driver stopped just after enqueue, independent C passed the retained ticket. Reattaching A to its original intent completed it once. |
| Residency and global reconciliation | A running tool and a queued tool occupied both available resident workers with zero inference tokens. A third process was denied worker admission even with a free search pool. After an unresolved send on one pool, a later attempt on an otherwise empty pool received `reconciliation_required` and sent nothing. |
| Fixed-route token admission | Six supervised model steps ran through the real kernel with an injected 1,600-token aggregate ceiling and two slots. The first used 1,014 tokens. Three later 470-token calls bypassed the older 924-token request. The fourth small call waited despite fitting in the free 586 tokens. After the holder released, the 924-token request sent first, followed by the fourth small call. Both counters returned to zero. |
| Reservation and native settlement faults | A pre-commit reservation error withdrew the request, sent nothing and left zero counters. An exception after the reservation commit read back the committed grant, executed the provider body once and released to zero. A native reply recovered after failed reservation release with the original output, one charged call and no repeat submission. |
| Workspace API | A real workspace Send started a public Simple invocation, persisted `chatgpt` as its provider and returned a project-labelled cited answer. The live invocation monitor showed the tool operation in progress with no inference reservation. The process title still says “Document lookup 1” for this external search. |

The normal settings derive the aggregate ceiling from the per-call context size times the number of slots. For the supervised inference trace, the normal ceiling was 2,064 tokens. The test injected a tighter limit after kernel open to make token-fit blocking observable while keeping the admission and model paths real. The checked-in finishing-lane regression also passed. The proposed managed scheduler stays outside these results. The executor advertises suspension as unsupported.

## Search input, output and effects

The application submitted the public query `Python zip strict – PEP 618`. For each successful Search I read back the bound input artifact. I reconstructed the MCP frame with its saved request ID and private write key and matched its fingerprint to the broker journal. I also matched the exact UTF-8 bytes of the pinned prompt followed by that query to the peer ledger's message digest. The synthetic peer checked the expected composer text. The key, proof references and account-specific fields were absent from the model-facing output.

```json
{
  "results": [
    {
      "title": "PEP 618",
      "url": "https://peps.python.org/pep-0618/",
      "snippet": "zip(strict=True) raises ValueError for iterables of unequal length."
    }
  ]
}
```

The fixture supplied a duplicate fragment link, an unattributed link and a loopback URL. All three were excluded. The retained result and the final Search-backed artifact were `project`. When a scripted Simple continuation tried to generate another public lookup from this evidence, the OS labelled the new arguments `project`, denied egress and created no additional provider receipt. Separate SDK calls denied blank, 501-character and control-character input, a forged write key, protected input and an incorrect program pin. One valid Unicode lookup and its replay produced exactly one receipt.

| Search peer behavior | Observed outcome |
| --- | --- |
| Superseded citation fixture: terminal response without attributable citations | Historical `failed / no_cited_sources`, confirmed stopped, one known write. This code no longer exists; current success returns read-back assistant text. |
| Composer changed before Send | `failed / ui_changed`, verified `never_sent`, zero account writes, account released. |
| Possible Send with no terminal proof | `uncertain / result_unverified`, unknown write, call and account holds kept. |
| Operator disconnect during one active and one queued Search | The admitted call finished once. The queued call was denied without a peer receipt. |
| Search peer delayed for 180 s | The independent Research entry reported at 1.37 s. The queued Search expired unsent after 60.001 s. The sent Search became uncertain with one account owner and one endpoint hold. The first journal recorded that transition 61.649 s after enqueue. The 180 s sleep belongs to the stdio fixture, which the broker retires after timeout. |
| Loopback HTTP provider continued for 180 s | The CLI exited at 61.246 s. The provider completed at 181.342 s and observed the disconnected client. This was a separate read-only MCP scenario. |
| Kill after Search Send intent | Killed the batch coordinator at 1.662 s. Same-state replay kept the account and slot held and reported uncertainty. The orphaned stdio peer durably recorded terminal proof. The operator CLI reconciled at 22.686 s, released the hold and accepted the original result. Replaying the batch completed at 23.749 s. Exactly one private receipt existed throughout. |
| Historical pre-migration live attempt | Setup stopped before enrollment and sent nothing. FIX-0249 supersedes this result: the migrated CLI workflow later completed session, models, sentinel prepare/finalize, POST and read-back with HTTP 200 and returned assistant text. |

## Findings and fixes to consider

**Native terminal failure with an unbrokered workspace mutation changed its caller contract.** The broad regression run produced one failure in `test_native_retries_only_before_any_brokered_effect[unbrokered]`. A fixture wrote into the snapshot and then supplied a terminal `NativeJobStopped`. Previously the expectation was a non-retryable failed result and a released inference reservation. The new finalizer raises `UncertainEffect` and retains the reservation. This keeps retry fenced, but the caller now requires reconciliation even though the fixture supplied terminal provider evidence. Decide separately whether provider termination is established and whether the workspace effect can be trusted. When the adapter attests terminal execution, keep the workspace fenced as needed and make the resource disposition explicit. Leave the hold in place for missing terminal evidence. The existing proof and recovery cases should cover both outcomes. No runtime fix was applied during this test.

FIX-0256 records the follow-up. A verified stop with a violation confined to
operation-owned scratch or a disposable native copy now settles as a
non-retryable failure and releases the inference reservation. Managed-root and
unverified cases retain their holds.

**The derived token ceiling limits where the fit policy matters today.** Each ordinary request that fits the per-call context also fits the configured aggregate headroom when a slot is available. The backfill and drain behavior succeeded under the injected tighter ceiling. An independently configurable aggregate budget would be a separate capability and needs its own policy and validation.

**The queued and sent paths use different clocks after dispatch.** Across three delayed stdio trials, the queued call expired at 60.001–60.002 s by the journal clock. The sent call recorded uncertainty at 61.649, 62.241 and 62.308 s. In the instrumented run, WSL wall time advanced by 2.305 s relative to monotonic time during the call. That accounts for the 2.308 s discrepancy. Queue polling recomputes the absolute cutoff against wall time. A sent exchange converts it once to an asyncio timeout, which runs on the monotonic clock. The result preserves the holds, but the two waiters can see different expiry on a clock step. Define one elapsed-time rule for queue plus reply while separately enforcing the process/account cutoff. Add a forward- and backward-clock-step regression and preserve the original cutoff on restart.

**The workspace process title misidentifies public search.** Its receipt, provider and wait state are correct. Use a source-neutral lookup title or derive the title from the recorded capability.

## Evidence and scope

The local evidence bundle is `testing/mcp-implementation-1120/` in the tested checkout. It contains fixture scripts, redacted JSONL observations, configuration, CLI output and run journals. Supporting artifacts are ignored by Git.

| Evidence | Local path or identifier |
| --- | --- |
| Five-agent batch and replay | `regular-aatzp5d6/trace.jsonl` and `batch/{first,replay}.json` |
| Shared and separate accounts | `cross-7kxazilr/trace.jsonl` |
| Unusual Search replies and egress | `edges-f3n9sj9f/trace.jsonl`, `taint-xbu1uffw/trace.jsonl`, `disconnect-qw4obeow/trace.jsonl` |
| Timeouts and late proof | `long-pzk3ismm/trace.jsonl`, `long-z3sdz85n/trace.jsonl`, `long-tkn9i483/trace.jsonl` with paired clock samples, `crash-80_8n12v/{trace.jsonl,reconcile.out}`, `../mcp-agent-qual-1119/mcp-cli-4xptge95/wire.jsonl` |
| OS queue and accounting | `os-pools.log`, `extra-os.log`, `inference-os.log` |
| Workspace and Search input policy | `workspace-wz84liq9/{live-monitor.json,trace.jsonl}`, `search-contract.log` |
| Regressions | `pytest.log` reports 192 passed and 1 failed. `everything.log` reports two additional passes using the locked peer over stdio and HTTP. |

The working-tree SHA-256 prefixes were `ddff40b26156` for the MCP broker, `22049890f2ce` for admission, `a1eee9943856` for the kernel, `f4583b2cc07a` for the Search peer, and `a44a52aea634a` for its private ledger. Hosted ChatGPT behavior, real Playwright selectors, quality comparison, automatic account pairing and provider-side inference utilization remain unmeasured.
