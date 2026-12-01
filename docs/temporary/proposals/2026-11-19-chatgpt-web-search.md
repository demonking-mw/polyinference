# ChatGPT web Search MCP provider history

Status: superseded proposal, retained for design history. The implemented
behavior is owned by `docs/modules/mcp.md` and the source files under
`src/polyinference/chatgpt_search/`. FIX-0249 records the correction.

## Original decision that remains current

PolyInference exposes ChatGPT as the separately pinned
`web.search.chatgpt` MCP alias. Exa remains the automatic provider. ChatGPT
lookups are explicit account-side writes: the broker injects a write key,
holds one account owner, records send intent before the provider operation and
requires protected terminal proof before settlement. The original caller's
grant, classification and deadline remain in force.

The original proposal added a `queryuser(prompt)` decision, but FIX-0253 removed
it because the tested standalone CLI sends the explicitly invoked prompt
directly. Live mode uses the dedicated signed-in Chrome profile. Results remain
labelled at least `project` because they come from an account-backed assistant
response.

## Implemented provider workflow

The rendered-UI design below was not shipped. The implementation reproduces
the tested `paakjong/chatgpt-session-cli` `0.1.0` workflow at commit
`9423fbff74a65ed329e5653bb6c6e9e9faa84ea8`:

1. Setup opens ordinary Google Chrome with
   `~/.local/share/polyinference/chatgpt-search/chrome` for manual sign-in.
2. A lookup launches that saved profile with a loopback-only CDP endpoint and
   attaches Playwright to its existing browser context and ChatGPT page.
3. The page obtains `/api/auth/session`, with the CLI's paced `429` retries,
   and reads `/backend-api/models`. The account's `default_model_slug` is used.
4. The page performs sentinel `chat-requirements/prepare`, runs the same bounded
   proof-of-work solver when required and calls `chat-requirements/finalize`.
5. It posts one new conversation with the exact supplied query, the returned
   sentinel tokens and the CLI's standard headers and payload. It does not
   select the rendered Search control or add a provider prompt prefix.
6. It consumes the event stream, resolves the conversation ID and separately
   fetches that conversation. Success requires HTTP success and the exact
   generated user-message ID in the returned mapping. The result is the last
   nonempty assistant text encountered during that read-back.
7. The private ledger retains the conversation reference and match fact. The
   MCP observation exposes the assistant text, while stage statuses remain in
   the verified peer envelope. A successful POST without matching read-back is
   unresolved and cannot be sent again under the same owner.

The validated live run on 2026-11-20 returned HTTP 200 for session, models,
sentinel prepare, sentinel finalize, conversation POST and conversation
read-back. It selected `gpt-6`, counted 81 stream records, found the exact user
message and returned nonempty assistant text. This is evidence for that saved
profile and time, not a recurring availability guarantee or an independent
accuracy check.

## Superseded parts of the proposal

The earlier proposal required a qualified selector registry, account/workspace
DOM signals, a clean nonpersonalized chat, visible Search selection, composer
round-trip checks, a click on Send and citation-block extraction into at most
five `title`/`url`/`snippet` records. None of those behaviors is part of the
current provider. The old `qualification_required`, `ui_changed`,
`no_cited_sources` and citation-projection acceptance cases therefore describe
the abandoned design, not current setup or runtime results.

The still-relevant acceptance boundaries are no duplicate send after durable
intent, one account owner across kernels, original deadline,
private provider references, replay from verified proof, safe failure before a
POST and an unresolved hold after a potentially successful POST without exact
read-back. Fixture, browser and live evidence must remain distinguished.

## Remaining release work

- Verify Codex/ChatGPT account pairing if automatic pairing is ever introduced.
- Run the existing cross-kernel, interruption and long-search acceptance matrix
  against the implemented CLI transport.
- Compare ChatGPT and Exa on a frozen public corpus if provider promotion is
  reconsidered. Exa remains automatic until such a decision is made.
