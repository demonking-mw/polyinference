# Implement the built-in web search default

Proposed 2026-11-18 for `feature/mcp`. Ship Exa’s anonymous hosted search
behind the stable process-bound tool `web.search`. Use the existing
Python MCP extra in the documented standard installation so new users
can search with no API key, Node install or separately managed server.
Retain the base install for embedded and offline callers.

## Launch and authority

Add optional `RuntimeConfig.builtin_web_search`. Omit it from serialization
when unset. `true` registers the built-in profile for SDK hosts.
`false` disables automatic selection. Resolve the effective profile before
`KernelRuntime.open()` pins the configuration. Both CLI launch modes use the
same resolver for each invocation. Resolve the shared kernel catalog once
for a batch and keep grants per invocation.

1. An explicit `simple_search_tool` selection uses its existing grant path.
2. A new Simple invocation with an explicitly public task, no supplied
   corpus, and no caller-defined `web.search` alias uses the built-in unless
   disabled. Trusted bootstrap adds only the matching search grant. A user
   alias at that name requires explicit selection and its own egress grant.
3. Other launches retain corpus lookup. SDK programs choose their own tool
   list. Pin the resolved selection and grants in the invocation input.
   Historical invocations keep their original program and config pins.

Reuse the maximum trusted input classification of Simple’s producing turn.
The tool and egress grant both have a public ceiling. No model can grant
its own ability to send. Each search is a normal OS effect with the existing
deadline, step allowance, durable dispatch fence and observation provenance.

## Provider adapter

In `runtime/mcp.py`, add one trusted built-in adapter with a separate
presented schema and pinned wire schema. The public schema accepts only
`query`, a nonblank string of at most 500 characters. The wire profile
uses Streamable HTTP `2025-11-25`, `https://mcp.exa.ai/mcp`,
`web_search_exa`, and pool/principal `exa-public` with capacity one.
Capture the complete advertised input and output schema from `tools/list`
into a versioned bundled resource. The observed input uses Draft 7 and
requires `query` and `objective`. The observed output schema is absent.
Enable Draft 7 validation for this wire pin and preserve exact catalog
comparison. Other tool profiles keep their existing schema rules.

Map the validated query to `query`, `numResults=5` and the fixed
`objective` value “Find primary sources that directly answer the query.”
Validate those mapped arguments before the broker commits dispatch intent.
Pin the transformation version with the remote schema and validate replay
against the original public intent. Keep all traffic in the existing
broker and transport. [Exa’s hosted tools](https://github.com/exa-labs/exa-mcp-server#available-tools)

On a matching success reply, parse provider-ranked `Title:`, `URL:` and
`Highlights:` records. Require an adjacent title and absolute HTTP(S) URL
without embedded credentials to start a record. Deduplicate URLs after
removing fragments, preserve the first occurrence, and return at most
five `{title, url, snippet}` records in `structured.results`. Bound titles
to 200 characters and snippets to 700 characters. Preserve the raw reply
as scoped evidence and build the model excerpt from the normalized result.
An unrecognized response format fails with `search_result_invalid`.
Treat confirmed throttling as a tool failure. Preserve uncertainty and
holds for an unresolved send. The first version issues one search with no
automatic retry, second provider or page fetch.

## Acceptance

- From the standard install, run Simple with a public task and no search
  configuration against a scripted Exa peer. Verify one dispatch with
  the exact mapped arguments and a cited result. Replay sends zero requests.
- Preserve the corpus and explicit-alias routes. Deny project/restricted
  queries and queries derived from restricted observations before any send.
- Exercise schema drift, duplicate URLs, output bounds, throttling, a lost
  reply and a second agent’s model turn while search is held.
- Run a separate anonymous hosted smoke test and record the exact catalog
  and reply format. The earlier exploratory probes returned public results
  for three English queries and observed the title, URL and highlights
  fields. Those probes did not exercise the proposed adapter.

Update the standard installation, settings schema, MCP and general-agent
module guides, examples and launch help with the implementation.
