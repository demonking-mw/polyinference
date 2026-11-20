# Set up ChatGPT Search MCP

ChatGPT Search uses a dedicated Google Chrome profile outside the repository.
Each user signs in to their own ChatGPT account; cloning the repository does
not copy or grant access to another user's account.

Use the same PolyInference configuration file for setup and later runs. The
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
browser-session enrollment.

Do not add cookies, session tokens, or the Chrome profile to the repository.
Do not copy the profile to another user or machine. Another user who clones the
repository must run the setup command and sign in to their own account.

## Check the enrollment

Run:

```bash
polyinference search status examples/general-agents.v1.json
```

A usable enrollment reports JSON with `"state": "ready"` and
`"mode": "browser"`. `"state": "login_required"` means setup has not
completed. `"state": "disconnected"` means fresh sends have been revoked.
`"account_occupied": true` means an earlier operation still owns the shared
account slot and must settle or be reconciled before another send.

After enrollment is ready, explicitly selecting ChatGPT Search authorizes the
eligible invocation to pass its exact query to the saved-profile browser
request. There is no additional per-prompt approval hook, matching the tested
standalone CLI. An AI agent may run setup and status, but a human must complete
the Chrome sign-in.

## Select ChatGPT Search

ChatGPT Search is explicit; Exa remains the automatic provider. For an eligible
public Simple or Research task with no supplied documents, select it on the
command line:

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

Keep using the same OS account and default enrollment directory. The live
browser enrollment is pinned to that directory; `chatgpt_search_enrollment` is
primarily available for explicit fixture configurations and should not be used
to relocate a live signed-in profile.

## Disconnect or reconcile

To prevent fresh sends while retaining evidence for outstanding operations:

```bash
polyinference search disconnect examples/general-agents.v1.json
```

If a possibly sent operation later has terminal proof in the private ledger,
reconcile it against the original run configuration and operation ID:

```bash
polyinference search reconcile CONFIG OPERATION_ID
```

For command syntax, see `docs/guides/cli.md`. For the maintained provider and
recovery contract, see `docs/modules/mcp.md`. For the separate Codex cloud
inference account and model binding, return to
`docs/guides/cloud-codex-default.md`.
