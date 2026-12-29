# MCP bugs #23–#27 · Executive assessment

<!-- Paired reports. Every edit to this file requires a corresponding edit to 2026-12-24-mcp-engineering.md in the same change. Keep scope, evidence, priorities, proposed fixes, risks and status in sync. -->

**Version B · 24 December 2026 · PolyInference `mcp` at `f89f403`**

**All five bugs reproduced.** I recommend handling the possible disclosure of project files first, then the two failures that can interrupt everyday workspace use, followed by the two tool protocol failures. This investigation made no implementation changes.

The December 14 investigation in [d1f6023](https://github.com/demonking-mw/polyinference/commit/d1f60232c8e01d44ef38633be7aa4b37f89e99ad), expanded in [9efbb34](https://github.com/demonking-mw/polyinference/commit/9efbb34e08d6cd4e5cb730896d353712b12e085b), reported all five symptoms. The new tests isolate why each happens and which proposed changes could create a second problem. Version A, `2026-12-24-mcp-engineering.md`, records the methods and controls.

## First priority · Protect project files

**[#27 · A public-only tool received project text](https://github.com/demonking-mw/polyinference/issues/27)**

When a process has both file access and permission to contact a public tool, the system can apply the request’s public label to the project file it reads. Even after a test forced the result label to project, copying its text into another request still sent it under the original public permission. The receiver was an in-memory test tool and the file contained a synthetic marker. The bundled Search agent separates those permissions. The investigation found no evidence of an actual customer disclosure.

**Decision.** Require the system to account for project access when it labels both the read and the next outbound request. A conservative rule can block legitimate public queries in mixed workflows. Before release, demonstrate that a public-only receiver gets zero project text after restart and that a separate public-only search still works.

**Repair follow-up.** FIX-0273 protects the original file read and blocks public transmission after restart. FIX-0274 restores public search when the only workspace permissions are disabled commands. Browser tests confirmed that adding file access still blocks the file contents. Two gaps remain. Processes explicitly granted older copies of a file result could send them to a public receiver. A restricted check's output could also reach a project-only receiver through a separate grant.

## Second priority · Keep independent chats usable

**[#23 · Interrupting a turn can block the workspace after restart](https://github.com/demonking-mw/polyinference/issues/23)**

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


The five-second shutdown window can expire while a model is still working. The workspace then lacks proof that it stopped, and the recovery command expects a coding project. Interrupting either provider left a new chat on the other provider waiting for at least 20 seconds. With a 60-second window the same cloud task finished during shutdown in 16.66 seconds. Separately, once the local server had stopped, the existing recovery mechanism released the reservation and the queued cloud chat answered.

**Decision.** Allow active work to finish within its deadline and give operators a recovery path for this workspace. Longer shutdowns are the trade-off. Require proof of termination before releasing resources, or the system may run work twice.

**[#24 · A failed Search setup can lock the account](https://github.com/demonking-mw/polyinference/issues/24)**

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


A setup exception can leave the account reserved. The worker can also mark a conversation as possibly sent while still checking login. Chrome showed no conversation request when the session check returned HTML or lost its connection. In a workspace trial a broken test configuration left a separate local chat waiting for over 15 seconds. A recognized failure freed the account and the local chat answered.

**Decision.** Record known setup failures and move the send decision immediately before submission. Verify that other sessions can use the account after a proven setup failure. Releasing it after an ambiguous submission risks overlapping or duplicate conversations.

## Third priority · Contain failures from tool servers

**[#25 · A malformed reply blocks unrelated operations](https://github.com/demonking-mw/polyinference/issues/25)**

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


The transport matches a read reply to the request, then loses that information when it rejects the contents. A malformed reply prevented even a local write. A normal error allowed work to continue. In a separate HTTP test, the malformed reply still blocked new work after the kernel restarted.

**Decision.** Mark the read failed when its final reply establishes that work ended. Test wrong IDs, incomplete replies and writes separately. Treating those as finished could conceal active work or duplicate a change.

**[#26 · A rejected cancellation can outlive the completed read](https://github.com/demonking-mw/polyinference/issues/26)**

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

**Scope.** Chromium drove the workspace. The UI has no per-tool cancel button,
so the SDK requested cancellation. The test used a controlled HTTP server
with two slots and checked the default single slot separately. Only the live
400 run used real models. Production MCP behavior remains unverified.

**Original investigation before the fix**

The system tracks a cancellation separately from the read. A server rejection left the cancellation unresolved after the read ended. A second call was denied even after restart. A controlled test cleared only the cancellation and kept the original read protected until it finished.

**Decision.** Record definitive rejections separately from lost responses. Verify independent release in either order. Clearing the original operation when its cancellation is rejected would allow more work while the original request could still be running.

## Evidence and limits

The workspace used real Codex Sol and local Strata Qwen inference. Search failures used a synthetic account and intercepted Chrome traffic. Tool tests used controlled peers. The investigation's focused regression selection yielded **48 passes and two expected failures**. The failures covered the #26 rejection and a control for #24 that checks what happens after a Search submission. The repair follow-up used offline fixtures for #27. Production checks for #23–#26 remain open.
