# MCP bugs #23–#27 · Engineering investigation

<!-- Paired reports. Every edit to this file requires a corresponding edit to 2026-12-24-mcp-executive.md in the same change. Keep scope, evidence, priorities, proposed fixes, risks and status in sync. -->

**Version A · 24 December 2026 · Investigated on `mcp` at `f89f403`.** All five symptoms reproduced. No implementation changed. The order below is my recommended repair order. Version B is `2026-12-24-mcp-executive.md` in this directory.

Start with **#27** because a permitted reader can send project content to a destination limited to public data. Next address **#23 and #24** because ordinary shutdown and Search setup can strand unrelated chats. Fix **#25 and #26** at their separate protocol boundaries. These last four failures converge on [KernelRuntime.dispatch_blocked](../../../src/polyinference/runtime/kernel.py), which checks unresolved effects and uncertain MCP controls across the kernel. Removing that check would allow new work while previous operations may still be running.

## What the previous investigation established

The December 14 report, `docs/temporary/investigations/2026-12-14-mcp-issue-validation.md`, first appeared in [d1f6023](https://github.com/demonking-mw/polyinference/commit/d1f60232c8e01d44ef38633be7aa4b37f89e99ad). [9efbb34](https://github.com/demonking-mw/polyinference/commit/9efbb34e08d6cd4e5cb730896d353712b12e085b) expanded its controls. It tested `7890e66`. Between that target and this checkout the production diff is confined to four Search files, so I repeated the browser failure checks against the newer worker. I used the crash-recovery and Search controls from `2026-11-24-concurrent-workspace-qualification.md` to distinguish cases where the runtime could safely release capacity.

| Issue | Earlier evidence | What this investigation adds |
| --- | --- | --- |
| #27 | Public-only test peer received project text | Three binding levels and a forced output label isolate a second failure when reusing text. |
| #23 | One of two Luna restarts blocked and the CLI rejected the config | Active-state triggers on two providers, changed grace, and verified offline recovery for the stopped local provider. |
| #24 | Malformed fixture left a prepared owner | Real model decisions and intercepted Chrome requests identify a second failure after intent but before conversation submission. |
| #25 | An invalid reply prevented an unrelated write over stdio | A wrong-ID control, matched error control, loopback HTTP, reopen and a validation-path probe isolate the transition. |
| #26 | A mock 400 left the cancel owner through restart | Real loopback HTTP, capacity and fault controls, and separate settlement while the read was outstanding. |

## [#27](https://github.com/demonking-mw/polyinference/issues/27) · A public binding can export file contents

**Exposure.** A host must give the same process workspace read access, a public input classification and permission to use a public outbound tool. A synthetic marker reached an in-memory peer. This proves a path for disclosure under those grants. The bundled [general-agent Search path](../../../src/polyinference/general_agents/os_v1.py) creates a separate process with one capability and no workspace, and derives the label from the producing model context. I found no evidence of a real file leaving a user's machine.

**Experiment.** In a disposable Git workspace, read the same `a.py` directly and through `bind_tools`. Pass the returned content as an ordinary string to a public-only echo tool. Inspect both stored output references, `status("read")`, the send outcome and the peer's received arguments. The direct path returned `project`.

| Bound input | Full result, excerpt and status | Public-only send | Marker arrived |
| --- | --- | --- | --- |
| public | public | succeeded | yes |
| project | project | egress_denied | no |
| restricted | restricted | egress_denied | no |
| public, test forced the read outputs to project | project | succeeded | yes |

**Why these tests.** The direct read establishes the existing workspace baseline. Changing only the trusted binding between runs checks whether the peer enforces its ceiling when it receives a correctly labelled request. Checking persisted references and status distinguishes a storage defect from a display error. Observing the peer distinguishes a real send from a misleading local success. For the last row I wrapped `Artifacts.put` only during `files.read` and assigned project to data containing the marker, then restored it before sending. Both references and status changed, so that experiment specifically tests whether correcting stored labels is sufficient.

**Root cause.** There are two independent decisions. In [kernel.py](../../../src/polyinference/runtime/kernel.py) around 1324, the bound success path stores the result with the argument label. Direct output uses the [artifact store](../../../src/polyinference/runtime/storage.py) default of project. The excerpt inherits the full result's label. In [BoundTools](../../../src/polyinference/runtime/tool_client.py) around 195 and 288, a later call starts from the original binding and process inputs. An explicit artifact read joins its reference label, but a string copied from a prior result carries no reference. [MCP dispatch](../../../src/polyinference/runtime/mcp.py) around 431 compares that new argument label with the saved binding and both destination limits. All three agree on public. The last row changed only label assignment during the read in the test process, isolating why an output-only repair fails.

**Repair and blast radius.** Give workspace-derived results a trusted minimum of project, preserving stricter source and argument labels. Apply it to full results, excerpts, status, replay and any reconstructed results in `reconcile_known`. For an immediate conservative fix, raise the effective classification at binding for processes that can read project data. Enforce the same minimum at dispatch, including existing bindings. This may deny unrelated public queries from a mixed process. Keep genuinely independent public search in a separate process with explicit public inputs. If finer-grained access is needed, make provenance durable and enforce it across clients and restarts. String matching or a mutable field on one client cannot enforce this.

**Acceptance.** Repeat the matrix after reopening, through both SDK projections and with a second client. Include file search/list, command output and artifact round trips. A restricted source must stay restricted. Require zero outbound calls carrying the marker and a successful isolated public lookup. Treat old under-labelled receipts conservatively on consumption without rewriting history.

**Repair follow-up.** FIX-0273 implements the workspace minimum for bound results and the effective outbound label at listing and dispatch. The broker checks it again on retained unsent requests, and reopen restores observations and corrects the projection of legacy workspace receipts. FIX-0274 excludes disabled commands from the workspace grant check. In Chromium with a test adapter, an otherwise public process could search with shell, checks or both disabled. Adding file access blocked the marker. A previous read still blocked public egress after revocation and restart.

**Remaining coverage gaps.** In a journal created at `f89f403`, the original read was protected on reopen. Separate processes explicitly granted its old `artifacts.read` result or an old `artifacts.put` copy could still send the marker to a public peer. Fresh journals blocked both. On both revisions a restricted check's nested output artifact was labelled project. A separate process granted that artifact could send its contents to a project-only peer.

## [#23](https://github.com/demonking-mw/polyinference/issues/23) · Interrupting inference can block the next workspace session

**#23 implemented · 24 December, before testing.** First Ctrl+C drains active turns to their deadlines. A forced stop keeps uncertain work on hold. OS Monitoring shows how to reconcile stopped inference offline. The original findings below predate this change.

The broader request log and restart reconstruction remain a proposal in `docs/temporary/proposals/2026-12-24-request-lifecycle-recovery.md`.

**#23 verification log**
- Graceful close passed. A turn outlasted transport grace and its queued follower ran once after restart.
- Forced close passed. Recovery rejected a live owner, changed config, missing or blank evidence and duplicate settlement. No replay.
- Map generation caught an empty proposal branch. Converting it to a leaf.
- Documentation map regenerated successfully after the correction.
- Ruff, JavaScript syntax and Git whitespace checks passed.
- Documentation, graph and saved project checklist checks passed. Guide length advisories remain.
- Chromium with HTTP fixtures passed. Ctrl+C drained in 6.88 s. Both answers survived restart, with one charge per turn.
- Chromium double interrupt passed. The warning and command matched the hold. After verified fixture shutdown, only the queued chat ran.
- Browser suite had 17 passes and four expected failures covering attachment replacement, history paging, Search cleanup attribution and account contention.
- The deadline fixture omitted required limits. Startup rejected it before a turn ran.
- Deadline retest passed. A 4.5 s turn had 3.07 s left at shutdown. Restart showed the unresolved hold without replay.
- Live Sol → Strata passed. Sol finished 25.92 s after Ctrl+C (14,859 tokens). Local answered 4 after restart (406 tokens). No holds.
- Picker fixture found the enclosing checkout. Limiting Git discovery to the test directory restored its intended nonrepository state.
- Repository picker passed in isolation with Git discovery bounded.
- Concurrent Chromium test passed. Two active turns drained together and the third ran once after restart.
- SIGKILL during fixture inference passed. The warning survived reload. Offline recovery released the queued chat without replay.
- Live Strata → Sol passed. Local finished 132.55 s after Ctrl+C (3,860 tokens). Sol answered 4 after restart (13,722 tokens). No holds.
- Broader suite had 199 passes, the picker failure resolved above, five expected MCP/Search failures and one skipped live Search test.
- Two simultaneous holds passed. The third chat stayed queued until both fixture operations were independently reconciled.
- Live forced stop passed. After verifying host and Strata shutdown, the UI command released the hold. Queued Sol answered 4 once (13,708 tokens).
- Final report sync, documentation, graph and whitespace checks passed. No #23 regression observed in the tested paths.


**Experiment.** Launch the workspace with a fresh root for each trial. Send Simple a request for 24 single-track train dispatch checks. One second after the journal shows an active model effect, send SIGINT to the workspace server. Restart with the same configuration and ask a new chat on the opposite provider for 2 + 2. Inspect the turn start time, effect state and reservation separately. No MCP lookup was involved.

| First model / shutdown grace | Exit after signal | First operation | New chat after restart |
| --- | --- | --- | --- |
| Strata Qwen / 5 s | 5.22 s | uncertain, 16,539 tokens reserved | Cloud queued with no start for 20.00 s |
| Codex Sol / 5 s | 5.23 s | uncertain, 1,483 tokens reserved | Local queued with no start for 20.22 s |
| Codex Sol / 60 s | 16.66 s | completed, reservation released | Local answered 4 within 5.29 s |

These are reservations, not measured consumption. The longer grace let this request complete. It cannot guarantee completion of a slower request. The signal targeted the server PID, so terminal process-group signal propagation and the reporter's comparison with main remain untested.

**Why these tests.** A long, tool-free prompt keeps inference active past five seconds and removes MCP transport as a cause. A new chat on the other provider controls for same-chat ordering and a busy model slot. Using the same prompt with a longer shutdown grace tests whether shutdown time changes settlement. A missing start timestamp plus a held reservation is stronger evidence than a slow answer. The paired turn IDs (first eight characters) were `e62ecf98` → `a4c4b705`, `6e1716ec` → `b0b13137` and `b3d59172` → `739733a2`, in table order. The first timing probe watched the transient `submitting` state, missed it and let the turn finish. I excluded it from the comparison and triggered on `active` in all three measured trials.

**Root cause.** [serve_workspace](../../../src/polyinference/ui.py) closes the workspace on KeyboardInterrupt. [WorkspaceHost._serve](../../../src/polyinference/ui_workspace_host.py) around 107 waits `native_shutdown_seconds` for the entire turn, then cancels pending tasks. The kernel shields the operation from caller cancellation, but `KernelRuntime.close` around 502 cancels remaining in-flight operations. A submitted operation without terminal proof becomes uncertain in `_dispatch_once` around 1353. [Codex interruption](../../../src/polyinference/runtime/codex.py) cannot establish remote termination. On reopen, `_restore` cannot release the owner, and `_pump` skips every new start while dispatch is blocked. HTTP 202 still acknowledges the queued turn.

**Recovery test.** [CLI reconcile](../../../src/polyinference/cli.py) around 405 loads `AgentConfig` and constructs coding services. It rejected the saved `shared-v2/effective-config.json` for missing `objective` and empty `allowed_write_paths` before reading evidence. After the local workspace exited and its dedicated Strata instance drained and stopped, I opened the original local journal with `load_runtime_config` and `KernelRuntime`. Calling `reconcile_stopped` with actual stop evidence changed the barrier from true to false and released the reservation. On restart the interrupted turn failed with `ReconciledStop`, and the already queued cloud turn answered 4 within 4.29 s. The cloud interruption stayed unconfirmed.

**Why test both recovery paths.** The CLI probe used an empty evidence file so it could establish where validation stopped without asserting that a cloud job had stopped. Testing the kernel separately, with verified local termination and the original queued follower, distinguishes a CLI configuration problem from a broken settlement mechanism. Reopening the same state tests durable recovery and avoids accidentally proving only that a new journal works.

**Repair and blast radius.** Separate graceful workspace drain from the short native transport teardown timer. Stop admitting new work on first interrupt, wait for active effects to reach a durable boundary within their original deadlines, and preserve uncertain holds on forced exit. Expose offline workspace reconciliation using the pinned effective runtime config, original adapters, journal lock, exact operation ID and bounded evidence. Retain coding recovery and route MCP writes through their own verifiers. A longer drain can delay exit. Accepting weak evidence could free live capacity or duplicate work.

**Acceptance.** Cover short and over-grace turns, repeated interrupts, known-unsent work, cross-provider followers, stale configuration, missing evidence and a still-running owner. Verify one charge, no automatic replay of unknown work, and release only after proof.

## [#24](https://github.com/demonking-mw/polyinference/issues/24) · Search can reserve the account before a conversation exists

**#24 implemented · 24 December, before testing.** Failure during setup now produces a verified unsent receipt. Chrome waits for the account and deadline check before submitting. Offline reconciliation can prevent a still-prepared worker from sending. A possible POST without matching read-back keeps the hold. The original findings below predate this change.

The broader proposal is in `docs/temporary/proposals/2026-12-24-search-recovery.md`. Existing Search journals retain their original adapter pins.

**#24 implementation checks**
- Focused checks passed 35 cases. The signed-in Search test was skipped.
- Chromium sent zero conversations on attach, session, model, preparation and finalization failures. Verified success sent one.
- Lost replies, HTTP 503 and wrong message IDs retained holds. Recovery, expiry, disconnect and commit rollback prevented late sends.
- Ruff, whitespace and saved project checklist checks passed.
- Original GitHub repro passed. Both control and broken JSON ended terminal with the account free.
- Upgrade check confirmed that a journal with the 7336384 Search pin rejects the new adapter and reopens with its original pin.
- Documentation generation, graph and whitespace checks passed. Guide length advisories remain.
- Wider suite passed 132 cases. Four known expected failures. Signed-in Search and two optional Everything cases skipped.
- Chromium retry passed. The same account worked in the original workspace and a second journal. Restart replayed neither search.
- Live Sol (13,767 tokens) hit broken Search setup. Live Strata answered 8 (275 tokens). Chromium and CLI showed no holds across restart.
- Worker crash before intent passed. The UI recovery command closed the prepared entry and the queued chat ran once on restart.
- Worker crash after intent passed. Offline recovery refused release. Restart retained the owner and queued chat without replay.
- Chromium suite passed 27 cases. Existing expected failures cover attachment replacement, history paging, Search cleanup attribution and busy-ledger contention.
- Two overlapping UI searches failed cleanly with separate receipts. The account was free and a third chat completed.
- Final report, documentation, graph and whitespace checks passed. Source and tests remained unchanged during UI QA.


**Experiment.** I enabled public Search on Simple with `web_search_provider=chatgpt` and used real cloud model decisions to request a PEP 618 search with two private fixture enrollments. For `45e395b1` the fixture specified `before_send=browser_unavailable`. For `79136e01` the fixture contained invalid JSON. A declared `browser_unavailable` failure produced a terminal receipt, a free account and a local follow-up answer of 8 within 5.10 s. Malformed fixture JSON left the receipt `prepared`, the tool `uncertain/result_unverified` and the account occupied. The cloud reservation had already released. The local follow-up had no start for 15.19 s. Offline `search reconcile` returned `unresolved`. Separately, losing the fixture reply after intent retained `send_intent` and also failed reconciliation.

**Browser cross-check.** I ran the actual Search worker function and browser JavaScript in disposable headless Chrome with an intercepted page and test ledger. I counted every intercepted request and checked the ledger's evidence verifier. This checks the current code after the December 14 session changes.

| Fault | Requests observed | Ledger state | Verifiable outcome |
| --- | --- | --- | --- |
| Injected exception opening the turn | none | prepared | no |
| HTTP 401 at session lookup | session only | terminal | yes |
| HTTP 200 with HTML at session lookup | session only | send_intent | no |
| Aborted session request | session only | send_intent | no |

**Why these tests.** The declared failure is a known-unsent control. The broken fixture raises an unexpected exception at the same stage. A lost reply is the opposite control because releasing on all exceptions would make that case unsafe. A real model decision plus an independent arithmetic turn checks user-visible scope beyond the ledger. Reconciliation tests whether a separate CLI process can recover the receipt. The malformed fixture alone cannot establish what happens in Chrome, so I used Playwright to intercept all page requests on a synthetic origin. The 401 and HTML cases distinguish a handled status from an exception parsing the body, the abort tests transport loss, and the open failure locates the earlier boundary. The request log establishes whether the conversation endpoint was reached.

**Root cause.** [SearchLedger.claim](../../../src/polyinference/chatgpt_search/ledger.py) reserves the shared account before dispatch. In [search](../../../src/polyinference/chatgpt_search/__main__.py) around 39, only a recognized `BeforeSend` exception while prepared gets a terminal error. A generic setup exception falls through to `send_unresolved`. Separately, `begin_send` runs before [BrowserTurn.submit_and_observe](../../../src/polyinference/chatgpt_search/browser.py), which also performs session, model and preparation requests. In full-search mode the session parser rethrows network and JSON exceptions. The journal already says a conversation may have been sent. Without an exact terminal outcome the verifier cannot release the owner, including for another journal sharing the account.

**Repair and blast radius.** Record a bounded pre-send failure when the worker can atomically prove the exact owner is still prepared and cannot send later. Split browser preparation from conversation submission. Commit the authorization to send immediately before the conversation POST, recheck ownership and deadline, and prevent submission if the commit fails. Keep secrets inside the browser. Preserve ambiguity after a possible POST. A blanket exception handler that frees accounts could permit overlapping or duplicate conversations. Existing ambiguous records still require evidence. The adjacent POST 503 expected failure shows the opposite risk of declaring an attempted send unsent.

**Acceptance.** Exercise attach, bad JSON, session failure, expiration, crash on either side of the send boundary, loss after POST and mismatched read-back. Count POSTs. Check reconciliation and second-journal access after restart. Prove an old worker cannot send after preflight failure settlement.

## [#25](https://github.com/demonking-mw/polyinference/issues/25) · A matched read reply loses its completion evidence

**#25 implemented · 24 December, before testing.** A matched, final read reply with invalid content now fails that read and releases its slot. Unverified writes, task handles and incomplete or mismatched replies retain their holds. Earlier findings below predate the fix.

The broader proposal is in `docs/temporary/proposals/2026-12-24-mcp-reply-evidence.md`.

**#25 implementation checks**
- GitHub reproduction on d61322e confirmed one stuck slot and a denied local write for the widget. The image control released capacity.
- Focused suite passed 26 cases. The existing #26 cancellation rejection remains an expected failure.
- Stdio, HTTP JSON and SSE released malformed reads. Restart replayed the failure without resending.
- Wrong IDs, conflicting sessions, partial streams, task handles and malformed writes kept holds. Accepted cancellation stayed cancelled.
- GitHub reproduction on the patch passed. Both replies failed with confirmed termination, zero holds and a successful local write.
- Both independent Everything checks passed. Stdio and HTTP each sent a successful Echo request only once.
- Ruff, whitespace and project checklist checks passed.
- Documentation generation, navigation, graph and whitespace checks passed. Guide length advisories remain.
- First live harness run stopped before launch. The test reused the Strata profile variable for the Search descriptor.
- Live Chromium retest passed. Sol (13,755 tokens) received a malformed fixture reply. Strata answered 9 (280 tokens). Zero holds or resends across restart.
- Loopback SSE passed. Missing text failed cleanly, the next Search succeeded, and reload and restart sent no duplicates.
- Chromium negative controls passed. Wrong ID and truncated SSE each kept one hold, one queued chat and one wire request through restart.
- MCP, workspace and documentation suites passed 152 cases. Four existing expected failures and one skipped signed-in Search test.
- Concurrent UI check passed. Two malformed reads shared one slot in order and a third valid search succeeded without duplicate requests.
- Chromium suite passed 27 cases. Four known expected failures cover attachment replacement, paging, Search cleanup attribution and busy-ledger contention.
- Legacy journal check passed. An existing uncertain read retained its hold without opening another session. No retroactive recovery.
- Final report sync, documentation, graph and whitespace checks passed. Source and tests remained unchanged during UI QA.


**Experiment.** A real stdio child returned the same request ID with different content. Valid text succeeded. A schema-valid image failed with `result_unverified` and released capacity. An unknown widget and a text block missing its text both produced `uncertain/unknown/reply_unresolved`, one retained tool slot and denial of another process's local `artifacts.put`. A wrong ID also retained a slot. The fixture had no installed verifier. On loopback HTTP a matched JSON-RPC error and image both allowed another read. The widget blocked that read and remained blocking after reopen.

**Why these tests.** Valid text verifies the peer. An image is valid on the wire but unsupported by the broker. A widget and text without a value break SDK validation in different ways. Changing just the ID tests the safety boundary for unrelated responses. An independent local artifact write has no need for the remote pool, so its denial isolates the global barrier. The HTTP server and reopen check exclude a stdio-only parsing problem and a transient in-memory lock. A matched JSON-RPC error provides the reference failure path.

**Root cause.** [Session._result](../../../src/polyinference/runtime/mcp_transport.py) around 339 checks the ID, then validates the method result. SDK validation failure becomes a generic `WireFailure`. [MCPBroker._tool_reply](../../../src/polyinference/runtime/mcp.py) around 699 treats exchange exceptions like a lost reply. The image passes the SDK and fails later inside the broker's content checks, where read termination is still known. The broker therefore receives less information for a malformed block than it receives for a valid image block.

**Why intercept the error.** I wrapped `Session._result` in a disposable stdio process and substituted the existing `RPCError` outcome only for a matching read ID with a validation exception as its cause. That changed the widget result to `failed/confirmed_stopped/remote_tool_error` with zero holds. The wrong-ID control still held one. This locates the lost distinction without treating a synthetic RPC error as the production fix.

**Repair and blast radius.** Carry a distinct invalid-result outcome past the transport after validating the envelope, current session, exact ID and final synchronous response. For a read whose final response establishes termination, publish a failed receipt with `confirmed_stopped/none` and release once through `_finish`. Preserve the validation reason. Keep unknown IDs, incomplete streams, invalid envelopes, asynchronous task handles and unverified write effects on their existing evidence paths. A broad catch could release an active request or lose protection against repeated writes.

**Acceptance.** Exercise stdio, HTTP JSON and SSE, including truncated replies, cancellation races and restart. Require zero holds and a working unrelated call only for proven terminal reads. Replay must return the original failure without another wire request.

## [#26](https://github.com/demonking-mw/polyinference/issues/26) · Rejected HTTP cancellation leaves a separate hold

**#26 implemented · 24 December, before testing.** A complete HTTP 400 rejection or failed connection now releases only the cancellation slot. The original tool still needs a terminal reply. Uncertain delivery and historical holds remain protected.

The broader recovery plan is proposed only in `docs/temporary/proposals/2026-12-24-mcp-cancellation-recovery.md`.

**#26 implementation checks**

- 15 focused cases passed. Both reply orders, one or two slots, repeat cancel, lost tool replies and uncertain notifications preserved the expected owners across restart.
- Issue script with async IPC enabled after two sandbox stalls reproduced the block on 28b3f41. The patch left zero holds and B succeeded.
- Chromium with a two-slot loopback peer and SDK cancellation passed HTTP 400. Only A stayed held until its reply. The UI marked A failed, and fresh chats completed before and after restart without replay.
- Live Chromium 400 passed. Sol initiated search (13,746 tokens). Strata answered 7 before and after restart (291 and 270 tokens). One lookup, one cancel, no holds.
- Browser suite passed 27 with four existing expected failures in quotes, history, Search cleanup and account contention.
- Chromium 202 passed with no residual hold. The one-slot control skipped the notification and completed both follow-up chats.
- Real TCP refusal in Chromium passed. The server received no cancellation, the tool kept its slot until completion and both follow-ups ran.
- Wider suite passed 139. Three expected failures cover #28 and Search defaults. Signed-in Search was skipped.
- First 503 browser check timed out expecting Failed. The UI correctly showed Needs reconciliation and retained just the cancellation.
- 503 rerun and dropped-response Chromium checks passed. Both retained one cancellation and queued the next chat through restart without resending.
- Fresh-process Resume passed without replay after new 400 and refusal cases. B ran again. A 28b3f41 journal stayed blocked because the rejection evidence was already lost.
- Concurrent Chromium test passed. Eight cancel attempts sent one notification. A second search finished while A still held its slot. No replay after restart.
- Lost write reply with HTTP 400 cancel passed. The original write retained its slot and conflict permit across restart, with no duplicate write or cancel hold.
- 26 documentation tests, navigation, Obsidian graph, Ruff, whitespace and retained checklist passed. Guide length advisories remain.
- Final comparison passed after correcting a quoting error in the comparison script. Both test logs match. Source and tests stayed unchanged during QA.

**How to interpret the checks.** `Session.http_cancel` classifies only the
direct HTTP notification. `request_cancel` passes the reason to the existing
fenced `_control_terminal` transaction. The transport regression
`test_http_cancel_and_read_settle_independently` compares the held owner,
wire ID, session generation and final delivery while varying the two responses
independently. An interrupted 400 body, conflicting session, nonempty 202,
read or write loss and timeout must stay uncertain. This guards against
accidentally freeing a slot on status alone. The write probe checks the
separate conflict permit because reads alone cannot expose a lost mutation.

Chromium drove Simple chats and inspected the OS view in fresh workspaces.
The UI has no per-tool cancel button. A test harness called the bound SDK's
`cancel(step)` on the workspace event loop. An in-memory Exa catalog override
pointed at a loopback HTTP server with two slots to allow cancellation, or
one to match the default. Holding the first reply while sending another
search verified actual slot reuse. Restarting with the same journal and
counting POSTs distinguished recovery from retry. Only the live 400 run
used real inference. The MCP peer was controlled throughout.

**Original investigation before the fix**

**Experiment.** Delay read A, request cancellation, then allow its matched reply. Start B from another process and reopen the kernel. In a two-slot loopback HTTP pool A ended `cancelled/confirmed_stopped/none` for both empty 202 and 400. With 202, B ran and no hold survived. With 400, B was denied before any second tool POST. Only a `cancel` control survived restart. The committed Resume test also reported unresolved `notifications/cancelled`. A one-slot mock pool skipped the separate cancellation and B ran. Simulated 503, connection refusal and lost response all took the same blocking path as 400.

**Why these tests.** I held A until cancellation returned, then inspected the owners both before and after releasing A. This removes timing as an explanation and identifies which exchange remains. Capacity one tests the branch that cannot allocate a cancellation slot. Capacity two lets the notification travel. Holding A's final response constant while varying 202 and 400 tests the effect of rejection. A real HTTP server confirms the mock result and counts tool POSTs. Connection refusal, 503 and lost response test whether the implementation preserves distinctions between a proven pre-send failure, a server error and an ambiguous send. Reopen and Resume test whether the owner can outlive the process.

**Root cause.** [request_cancel](../../../src/polyinference/runtime/mcp.py) around 1006 allocates a separate control when HTTP capacity is available. [Session.auxiliary](../../../src/polyinference/runtime/mcp_transport.py) accepts only an empty 202. Every other outcome enters `_control_interrupted`, which preserves the dispatch-intent owner as uncertain. A's reply settles only A. `control_holds()` still blocks dispatch even with spare capacity. In a separate test a pinned fixture verifier rejected incomplete evidence, settled the matching 400 control once, rejected duplicate settlement and left A's tool hold until its reply. B then ran and reopen was clear.

**Why test a verifier.** With the mock 400 peer, I installed a test verifier before opening the journal. It compared the recorded owner, session generation, wire ID and outbound fingerprint to a synthetic rejection record. I tried incomplete, matching and repeated evidence while A was still waiting. This tests independent, one-time release of the control. It assumes a trusted source of rejection evidence. Production must obtain that evidence at the transport boundary.

**Repair and blast radius.** Preserve a typed rejection or proven zero-send outcome for this exact cancellation. Where the transport contract establishes rejection, use `_control_terminal` to release only that control atomically. Keep indeterminate delivery, timeouts and ambiguous server errors held for verified recovery. An acknowledgement never proves that A stopped. Do not infer cancellation completion from A's final reply either. Changing generic auxiliary handling could also affect discovery, ping replies and cleanup. Old rows that discarded the reason need independent proof.

**Acceptance.** Check capacities one and two, 202, definitive rejection, loss before and after send, reordered replies, duplicate cancellation and restart. Preserve delivery fencing, count each release once and test B both before and after A settles.

## Reproduction and coverage

- Each linked issue supplies the initial reproduction. For #27 replace the broken string literal with a synthetic marker ending in an escaped newline.
- Used Python 3.12.15, MCP 1.30.0 and jsonschema 4.23.0. Launched `python -m polyinference.cli workspace CONFIG --port 18924` and submitted Simple turns through the v2 HTTP API. Start from `examples/general-agents.v1.json` with fresh absolute state paths. The v2 script forces Haiku simulation. I used direct Codex `gpt-6.1-sol` and Strata `launch-iq1_m-200k-tuned` serving `qwen3.8-flash-next-coder-iq1_m` on an RTX 3080 Laptop GPU. Local settings were Anthropic SSE, `http://127.0.0.1:8080/v1`, `/messages/count_tokens`, low effort, one slot and 188416/16384 input/output tokens. Baseline arithmetic used 13,597 cloud and 266 local tokens as reported by the providers.
- The Search account and peers were synthetic. No signed-in Search request or external file transmission was needed. #25–#27 test protocol and SDK behavior directly. The local probes changed behavior only in disposable test processes. The recovery and fault injection results support the proposed mechanisms. They do not qualify a production patch.
- The initial baseline, before installing the MCP extra, asked for 37 + 18 locally and 42 + 29 in the cloud. Both completed, returning 55 and 71. This checks provider access and actual usage independently of the failure cases. I added the pinned packages in a temporary environment for the five issue investigations. A minimal asynchronous thread probe also stalled under sandbox isolation. I terminated those attempts and reran with working local IPC. Only completed runs count below.

- The two commands below yielded **48 passes and 2 expected failures** (45 passes and one expected failure, then three passes and one expected failure). The expected failures were #26 HTTP 400 and the separate Search POST 503 case. Live Search was deselected. The full suite was outside this investigation.

### Why these regression checks

| Existing checks run | Reason for inclusion | Observed result |
| --- | --- | --- |
| [Transport tests](../../../tests/test_mcp_transport.py) | Establish the current behavior for grants, provenance, cancellation, discovery, isolation, deadlines and external writes so a later fix can be checked for regressions. | All selected cases passed except the expected #26 rejection failure. |
| [Built-in web search tests](../../../tests/test_builtin_web_search.py) | Check profile selection, browser setup, prompt transfer, reply handling and evidence replay independently of a live account. | Passed. |
| [Abrupt workspace restart](../../../tests/test_ui_workspace.py) at acceptance and after a saved agent result | Bracket #23 with two cases where recovery has adequate evidence. The first needs one generation and the second must reuse the answer. | Both passed. Neither interrupts an active generation. |
| Offline Search reconciliation in the same workspace suite | Test whether valid proof can restore a blocked follower. This distinguishes missing proof in #24 from a generally broken recovery path. | Passed. |
| [CLI Search receipts](../../../tests/test_general_agents.py) for successful fixture, known pre-send failure, wrong read-back and POST 503 | Test both directions of the release decision, including a response after an attempted write. | First three passed. POST 503 reproduced the expected premature release. |

```bash
python -m pytest -q -ra tests/test_mcp_transport.py tests/test_builtin_web_search.py \
  tests/test_ui_workspace.py::test_workspace_abrupt_restart_preserves_turn_and_result \
  tests/test_ui_workspace.py::test_offline_search_reconciliation_releases_shared_follower
python -m pytest -q -ra tests/test_general_agents.py::test_cli_chatgpt_search_receipts -k 'not live'
```
