# Compare the terminal ChatGPT test with the MCP Search path

20 November 2026. Updated after FIX-0249. The standalone CLI revision is
`9423fbff74a65ed329e5653bb6c6e9e9faa84ea8`; the MCP provider now reproduces
its tested new-conversation workflow. The maintained current guide is
`docs/modules/mcp.md`.

## Follow the two paths

| Step | Standalone CLI in Ubuntu | PolyInference `web.search.chatgpt` |
| --- | --- | --- |
| Prepare the account | The user signs into ordinary Google Chrome under WSLg. The saved profile is `chatgpt-search/chrome`. | `polyinference search setup CONFIG` opens that same dedicated ordinary-Chrome profile and records browser-session enrollment. |
| Start the browser | An external launcher opens the saved profile, restricts CDP to loopback and starts visible or headless Chrome. `cgs` attaches to the existing context and page. | The provider launcher opens the saved profile headlessly, restricts CDP to loopback and attaches Playwright to the existing context and ChatGPT page. It closes the process it started. |
| Authorize the message | The terminal invocation supplies the prompt directly. | The explicitly selected MCP tool validates the call and original grant, holds the shared account owner and supplies the exact outgoing query directly. No second approval hook, provider prefix or rendered Search selection is added. |
| Obtain session and model | The page obtains `/api/auth/session`, retries paced `429` responses and selects `default_model_slug` from `/backend-api/models`. Auth-file injection was disabled in the tested run. | The page uses the same session backoff, model request and default-model selection. Live enrollment uses the browser session; it does not inject an auth file. |
| Prepare the request | The CLI calls sentinel `chat-requirements/prepare`, solves the returned proof-of-work challenge when required and calls `chat-requirements/finalize`. | The driver uses the same sentinel configuration, probe encoding, bounded proof loop, prepare/finalize bodies and returned tokens. The ledger persists `send_intent` before this potentially effectful provider operation. |
| Send | The CLI posts one standard new-conversation payload with the sentinel and telemetry headers. | The driver posts the same standard new-conversation payload and headers. The broker-owned write key stays local and is not added to the ChatGPT message. |
| Verify | The CLI counts event-stream records, resolves the conversation ID, retrieves that conversation and matches its generated user-message ID. | The driver performs the same stream parsing and separate read-back. A successful POST without the exact message match is unresolved and retains conservative ownership. |
| Return | The CLI prints the last nonempty assistant text found in the returned mapping plus stage metadata. | The verified MCP envelope contains the same stage metadata and assistant text. The agent observation exposes `{"answer":"…"}` at project classification; private conversation references remain in the ledger. |

## Verification

The original headless CLI run returned session/models/POST/read-back HTTP 200,
79 stream records, an exact user-message match and nonempty assistant text.

After migration, one authorized MCP run through the same saved Ubuntu profile
returned HTTP 200 for session, models, sentinel prepare, sentinel finalize,
conversation POST and conversation read-back. It selected `gpt-6`, produced the
required proof and chat-requirements tokens, counted 81 stream records, found
the exact generated user-message ID and returned nonempty assistant text. The
private account owner settled to zero and the launched Chrome process exited.

These results establish the workflow for that profile and time. They do not
independently verify the forecast, guarantee recurring provider availability or
replace the broker's interruption and cross-kernel acceptance matrix. Earlier
fixture evidence remains useful for queueing, replay and crash-boundary tests,
but its citation-shaped payload belongs to the superseded provider design.
