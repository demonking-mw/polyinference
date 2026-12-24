# Set up ChatGPT Search MCP

ChatGPT Search uses a dedicated Google Chrome profile outside the repository.
Each user signs in to their own ChatGPT account; cloning the repository does
not copy or grant access to another user's account.

Install the MCP and ChatGPT Search extras in the workspace's Python
environment (`docs/guides/install.md`). Use the same PolyInference configuration
file for setup and later runs. The
examples below use `examples/general-agents.v1.json` as `CONFIG`.

## Enroll the browser session

From a graphical Linux or WSLg session, run:

```bash
polyinference search setup examples/general-agents.v1.json
```

PolyInference opens ordinary Google Chrome at `chatgpt.com` with this dedicated
profile:

```text
~/.local/share/polyinference/chatgpt-search/chrome
```

Sign in to the ChatGPT account that should perform searches. When sign-in is
complete, choose **Exit** from Chrome's menu. Do not merely close one tab or
window: setup waits for the Chrome process to exit before it records the
browser-session enrollment and checks the session in headless Chrome. Run
setup again to sign in when the existing enrollment needs a fresh session.

Do not add cookies, session tokens, or the Chrome profile to the repository.
Do not copy the profile to another user or machine. Another user who clones the
repository must run the setup command and sign in to their own account.

## Check the enrollment

Run:

```bash
polyinference search status examples/general-agents.v1.json
```

A usable browser session reports JSON with `"state": "ready"` and
`"mode": "browser"`. Setup and status check that the saved profile can obtain
session access without submitting a chat. `"state": "login_required"` means
you need to sign in through setup. If the response also includes
`"code": "no_access_token"`, Chrome reached the session endpoint and received
no usable token. When Search encounters that error on a graphical desktop, it
opens the dedicated Chrome login window. Sign in, choose **Exit** and submit
the query again. The failed lookup stays recorded and requires a new
submission. When a window cannot open, use `polyinference search setup CONFIG`
from a graphical session. `"state": "disconnected"` means fresh sends have been revoked.
`"state": "busy"` means an earlier operation still owns the shared account
slot. Wait for it to settle or reconcile it before rechecking the session.

After enrollment is ready, explicitly selecting ChatGPT Search authorizes the
eligible invocation to pass its exact query to the saved-profile browser
request. There is no additional per-prompt approval hook, matching the tested
standalone CLI. An AI agent may run setup and status, but a human must complete
the Chrome sign-in.

## Select ChatGPT Search

The bundled `./scripts/launch-v2.sh` selects ChatGPT Search unless its
configuration specifies a provider. Direct workspace launches use Exa automatically
unless a provider is selected. For an eligible public Simple or Research task
with no supplied documents, select ChatGPT Search on the command line:

```bash
polyinference run-agent examples/general-agents.v1.json simple \
  "Search for Python zip strict and cite a source" \
  --task-classification public \
  --web-search-provider chatgpt
```

For the workspace, use the same configuration and provider selection:

```bash
polyinference workspace examples/general-agents.v1.json \
  --web-search-provider chatgpt
```

In the workspace, select **Allow public web search** before sending a
standalone message. The reply header identifies which provider the run used.
ChatGPT Search sends the query in GPT-6.2 Instant mode. If the signed-in
account does not list that model, the lookup reports `models_unavailable`.

Keep using the same OS account and default enrollment directory. The live
browser enrollment is pinned to that directory; `chatgpt_search_enrollment` is
primarily available for explicit fixture configurations and should not be used
to relocate a live signed-in profile.

## Disconnect or reconcile

To prevent fresh sends while retaining evidence for outstanding operations:

```bash
polyinference search disconnect examples/general-agents.v1.json
```

An ordinary setup failure before conversation submission frees the account
after the broker verifies the failure. Check `polyinference search status CONFIG`
before retrying. For interrupted work, use the original build, configuration,
enrollment and operation ID. A changed Search adapter requires fresh run state.

```bash
polyinference search reconcile CONFIG OPERATION_ID
```

For a shared chat workspace, OS Monitoring names the retained operation and
its exact `STATE/shared-v2/effective-config.json`. Stop the workspace server
and wait for it to release the journal lock. Run the displayed command
using that effective config, original enrollment and environment. A settled
result releases only the verified operation. Restart the workspace with the
original launch arguments to project that result and admit eligible queued
turns. An unresolved result keeps the original hold.

Reconciliation can close a matching prepared request by preventing the
worker from sending it later. Once submission was authorized, only verified
terminal evidence can resolve the request. A network error or HTTP 503
after submission is inconclusive. Preserve the ledger and avoid resubmitting.

For command syntax, see `docs/guides/cli.md`. For the maintained provider and
recovery contract, see `docs/modules/mcp.md`. For the separate Codex cloud
inference account and model binding, return to
`docs/guides/cloud-codex-default.md`.
