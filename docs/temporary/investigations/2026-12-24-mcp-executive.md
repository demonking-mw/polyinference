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

The five-second shutdown window can expire while a model is still working. The workspace then lacks proof that it stopped, and the recovery command expects a coding project. Interrupting either provider left a new chat on the other provider waiting for at least 20 seconds. With a 60-second window the same cloud task finished during shutdown in 16.66 seconds. Separately, once the local server had stopped, the existing recovery mechanism released the reservation and the queued cloud chat answered.

**Decision.** Allow active work to finish within its deadline and give operators a recovery path for this workspace. Longer shutdowns are the trade-off. Require proof of termination before releasing resources, or the system may run work twice.

**[#24 · A failed Search setup can lock the account](https://github.com/demonking-mw/polyinference/issues/24)**

A setup exception can leave the account reserved. The worker can also mark a conversation as possibly sent while still checking login. Chrome showed no conversation request when the session check returned HTML or lost its connection. In a workspace trial a broken test configuration left a separate local chat waiting for over 15 seconds. A recognized failure freed the account and the local chat answered.

**Decision.** Record known setup failures and move the send decision immediately before submission. Verify that other sessions can use the account after a proven setup failure. Releasing it after an ambiguous submission risks overlapping or duplicate conversations.

## Third priority · Contain failures from tool servers

**[#25 · A malformed reply blocks unrelated operations](https://github.com/demonking-mw/polyinference/issues/25)**

The transport matches a read reply to the request, then loses that information when it rejects the contents. A malformed reply prevented even a local write. A normal error allowed work to continue. In a separate HTTP test, the malformed reply still blocked new work after the kernel restarted.

**Decision.** Mark the read failed when its final reply establishes that work ended. Test wrong IDs, incomplete replies and writes separately. Treating those as finished could conceal active work or duplicate a change.

**[#26 · A rejected cancellation can outlive the completed read](https://github.com/demonking-mw/polyinference/issues/26)**

The system tracks a cancellation separately from the read. A server rejection left the cancellation unresolved after the read ended. A second call was denied even after restart. A controlled test cleared only the cancellation and kept the original read protected until it finished.

**Decision.** Record definitive rejections separately from lost responses. Verify independent release in either order. Clearing the original operation when its cancellation is rejected would allow more work while the original request could still be running.

## Evidence and limits

The workspace used real Codex Sol and local Strata Qwen inference. Search failures used a synthetic account and intercepted Chrome traffic. Tool tests used controlled peers. The investigation's focused regression selection yielded **48 passes and two expected failures**. The failures covered the #26 rejection and a control for #24 that checks what happens after a Search submission. The repair follow-up used offline fixtures for #27. Production checks for #23–#26 remain open.
