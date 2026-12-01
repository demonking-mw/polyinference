# How the standalone ChatGPT CLI works

20 November 2026. This explanation is for a PolyInference developer reading
the standalone test results. It covers `paakjong/chatgpt-session-cli` version
`0.1.0` at commit `9423fbff74a65ed329e5653bb6c6e9e9faa84ea8` and the Ubuntu
WSL runs recorded in `development-docs/FIXES.md#fix-0242`. The test used a
manually signed-in Chrome profile and both visible and headless browser
launches. Both runs created a conversation and returned assistant text.

## Components and responsibilities

| Component | Responsibility |
| --- | --- |
| Terminal launcher | Chooses the Chrome executable, user-data directory and browser mode. In the WSL tests it starts and stops the dedicated browser process. |
| Chrome | Loads a persistent browser profile, retains the ChatGPT sign-in and supplies a page at `chatgpt.com`. A headless launch still runs Chrome and a page. |
| Playwright | Connects the CLI to the already running browser via the Chrome DevTools Protocol (CDP). It selects the browser context and page and evaluates the CLI's request logic there. |
| `chatgpt_session_cli.cli` | Parses commands and options, dispatches the chosen operation, formats the result and sets the shell exit code. |
| `chatgpt_session_cli.cdp_browser` | Manages the browser connection for `chat`, runs the conversation request and verifies the resulting message by reading the conversation back. |
| ChatGPT web service | Decides whether the browser session and requested model are accepted, creates or extends the conversation, and supplies the resulting messages. |

The package exposes `cgs`, `cgpts`, `cgpt-session` and
`chatgpt-session-cli` as aliases for one Python entry point. The WSL test ran
the module directly from the checked source. It used the environment's Python
and Playwright and did not require a global command installation. The package
metadata identifies Python 3.9 or newer and Playwright 1.50 or newer.
See `pyproject.toml` and `src/chatgpt_session_cli/cli.py` in the upstream source.

## From an existing sign-in to the first request

1. **The user signs in once in ordinary Chrome.** The dedicated Ubuntu profile
   had already been created during the PolyInference setup work. The user
   completed ChatGPT sign-in in the regular Chrome window and then closed it.
   The browser retained that session in the profile's own storage.
2. **The terminal launcher reopens that same profile.** The test selected the
   dedicated `chatgpt-search/chrome/` directory in the Ubuntu user's private
   PolyInference data. The launcher checked that the previous browser process
   had exited before reopening it. The first run opened a window. The repeat
   used headless Chrome and showed no window. Using a temporary empty profile
   would provide a different browser session.
3. **The CLI attaches to the browser.** The launcher exposed the debugging
   connection only on loopback for the duration of the test. Playwright then
   attached to the existing process, found the ChatGPT page and reused its
   browser context. `browser_launched: false` means the CLI attached to a
   process the launcher had already started.
4. **The CLI uses the page's authenticated session.** In the tested mode, auth
   file injection and fallback were disabled. The page obtained the session
   access it needed in the browser context. The successful summaries reported
   `access_token_source: session`. No token or cookie value appeared in the
   terminal output.
5. **The CLI validates model selection.** It checks the models available to the
   signed-in account and chooses a model compatible with the request. The WSL
   tests used the account default and the output identified it as `gpt-6`.
   Toronto timezone metadata accompanied the request. A new conversation was
   requested each time. The CLI also supports continuing a conversation by ID
   and optionally choosing a parent message for that continuation.

This sequence uses the ChatGPT web account and the provider's web service. The
terminal supplies the prompt and output channel while the browser supplies
the authenticated page. The package describes the web interface it depends on
as unofficial. See `docs/usage.md` and the functions `_run_in_browser` and
`run_cdp_chat` in `src/chatgpt_session_cli/cdp_browser.py` upstream.

## Send, response stream and conversation read-back

The WSL prompt asked ChatGPT to search for the current weather and the next
three days in Waterloo, Ontario, use Celsius and include sources. The utility
passed the text as a user message. The request asked for search in natural
language. It exercised no explicit selection of the Search control in the
rendered ChatGPT interface.

1. **Prepare the web conversation request.** The browser-side code checks
   authentication and model availability and goes through the service's
   request checks before sending. A failure at these stages can produce a
   structured error before any message submission.
2. **Submit one prompt and read the response.** The service returned an HTTP
   `200` event stream in both WSL tests. The utility buffered the stream,
   counted the data records and looked for the created conversation ID. The
   headless test counted 79 records. This is a count of stream events rather
   than a count of messages, tokens or citations.
3. **Look up the resulting conversation.** The CLI uses the conversation ID
   to retrieve the conversation separately after the stream. In the headless
   test, this read-back also returned HTTP `200`. A successful submission
   response and a successful read-back are distinct observations.
4. **Find the exact submitted message.** During read-back the CLI compares
   the generated user message ID with the IDs in the returned conversation
   mapping. It reports `after.posted_user_found: true` when it finds a match.
5. **Collect assistant text.** The code walks the returned mapping and keeps
   the last nonempty assistant text it encounters. It prints that text under
   `after.assistant_tail_text`. In the successful tests it contained the
   weather answer and rich widget markup. The code does not derive a
   source-by-source citation record or guarantee a causal pairing with the
   requested branch in a complex continued conversation.
6. **Print the result and close the test browser.** JSON mode serializes the
   summary, including the read-back fields. The default output formats it as
   terminal text. The CLI disconnects Playwright when finished. The WSL
   launcher then closes the browser process it started, leaving the saved
   profile for a later session.

The request stream supplies delivery metadata. The fetched conversation
supplies the assistant text printed at the end. See `run_cdp_chat` and
`summarize` in `src/chatgpt_session_cli/cdp_browser.py` and `_print_chat_result`
in `src/chatgpt_session_cli/cli.py` upstream.

## How to read the observed result

The following excerpt preserves the observed headless test statuses. It
omits identifiers, paths to private data and the forecast body.

```json
{
  "ok": true,
  "session_status": 200,
  "access_token_source": "session",
  "models_status": 200,
  "model": "gpt-6",
  "post_status": 200,
  "stream_event_count": 79,
  "after_detail_status": 200,
  "after": {
    "posted_user_found": true,
    "assistant_tail_text": "[forecast and widget markup omitted]"
  },
  "auth_cookie_import": {"imported": false, "count": 0, "reason": "disabled"},
  "browser_launched": false
}
```

| Field | What it establishes |
| --- | --- |
| `session_status`, `access_token_source` | The page obtained an authenticated session in this run. The source name identifies the session mechanism without exposing the credential. |
| `models_status`, `model` | The model listing succeeded and the selected model was `gpt-6`. |
| `post_status`, `stream_event_count` | The submission returned a successful HTTP status and a conversation event stream. |
| `after_detail_status`, `posted_user_found` | A separate read retrieved the conversation and located the exact submitted message ID. |
| `assistant_tail_text` | The fetched conversation contained printable assistant text. A consumer that needs an answer should check this field separately. |
| `ok` | The code combines a successful submission response with a matched user message. The shell exits with code `0` for this state. A nonempty assistant reply is an additional observation. |

For example, a run could establish that the user message was stored while
returning an empty assistant text field. Conversely, `verification_request_failed`
occurs after a successful submission response. That outcome leaves delivery
unconfirmed locally even though a message may already exist in ChatGPT.
Preserve any available conversation reference when checking that outcome.

## Other commands and diagnostic boundaries

| Command | Role |
| --- | --- |
| `doctor` | Reports command aliases, auth metadata, the optional read probe and browser debugging connectivity. A successful connectivity check establishes attachment, with message submission verified separately by `chat`. |
| `list`, `show` | Read conversations and display a selected conversation. These commands have a different authentication path from the signed-in page used by the WSL `chat` tests. |
| `export` | Reads selected conversations into local archive files. It writes to disk while leaving the remote conversation history untouched. |
| `login` | Prepares local authentication for the CLI's configured login modes. The WSL smoke tests obtained their live session through the existing browser profile. |
| `chat` | Creates or continues a conversation and verifies the submitted turn. It is the account-side write tested here. |

The useful diagnostic order is browser attachment, authenticated session,
model selection, submission and read-back. The phases identify different
failure owners. For example, a connection error can stop the run before it
opens a ChatGPT page. A read-back error leaves a potentially completed write.
The module's one-shot protocol does not supply PolyInference's durable replay
and reconciliation guarantees for an uncertain send.

| Reported error | Stage and interpretation |
| --- | --- |
| `no_access_token` | The browser reached the session check and no usable access token was available. The conversation submission had yet to start. |
| `models_request_failed` | The account model lookup failed before the conversation submission. The authenticated session and model lookup are checked independently. |
| `prepare_request_failed` or `finalize_request_failed` | A service request check failed before the conversation submission. |
| `post_request_failed` | The conversation submission returned a failing HTTP response. |
| `conversation_id_missing` | A submission returned but the code could not resolve a conversation ID for read-back. |
| `verification_request_failed` | The post returned and the separate conversation retrieval failed. The CLI lacks read-back evidence for that submission. |

The output can contain private conversation identifiers, URLs and assistant
text even when authentication secrets are absent. The excerpt above omits
those fields so it can be kept with the repository evidence.

## MCP migration follow-up

| Boundary | Standalone WSL test | PolyInference Search MCP |
| --- | --- | --- |
| Browser | The terminal launcher starts Chrome and the CLI attaches to the existing page. | The driver now launches the same saved profile with loopback CDP and attaches Playwright to the existing page. |
| Eligibility | The CLI uses available session access and checks the account-default model. | The same page-session/model checks run inside the original MCP grant, account owner and deadline. |
| Send | The CLI uses sentinel prepare/proof/finalize and the web conversation request. | The provider reproduces that request flow with the exact approved MCP query. |
| Evidence | The CLI reads back the submitted message and prints assistant text. | The broker and private ledger verify the exact submitted-message match and expose the read-back assistant text. |

The earlier rendered-UI MCP preflight received HTTP `403` before a composer was
usable and produced zero sends. That implementation was superseded. FIX-0249
records the CLI-workflow migration. Its authorized live MCP run returned HTTP
200 through session, models, sentinel prepare/finalize, POST and read-back,
matched the exact generated user message and returned assistant text.

The tests establish the recorded behavior for one profile, account and
revision. Recurring availability and independent forecast accuracy remain
unverified. The live MCP receipt is recorded in FIX-0249.
