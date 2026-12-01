# Implement the built-in web search default

Engineering guide, revised 2026-11-19 against `feature/mcp` at `85e1f30`.
Implemented and qualified on 2026-11-19. **Purpose:** give any PolyInference application a passable
public-web lookup on its first standard installation, without search credentials
or operator configuration. A successful lookup gives the caller ranked source
URLs and short passages it can display or cite. Internet access is required.

Ship Exa’s anonymous hosted search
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

## Build order

Complete the following slices in order. Run each slice's tests through its
public entry point before starting the next. Paths beginning with
`runtime/` or `general_agents/` are relative to `src/polyinference/`.

### 1. Bundle the profile in the standard installation

In `pyproject.toml` keep the release pins in the existing `mcp` extra.
Make `python -m pip install -e '.[mcp,test]'` the ordinary contributor
command and `python -m pip install -e '.[mcp]'` the ordinary runtime
command. Keep the explicit minimal install (`-e .`) usable with MCP
disabled. Apply the same choice to the project's normal setup scripts
that provision application environments. Node belongs to the independent
Echo test fixture. A search must work with Node absent and all search-key
environment variables cleared. Model setup is a separate prerequisite for
the Simple demo. The SDK demo below needs no model turn.

Add `src/polyinference/builtin_web_search.py` for the trusted profile,
argument mapping and result parser. Add `exa-search-v1.json` alongside it
and name that file in setuptools package data. Read it through
`importlib.resources`. Store protocol, remote name, complete input schema,
nullable output schema and adapter version 1. Capture the descriptor using
the pinned MCP protocol's initialize, initialized and paginated tools/list
exchange. Select exactly one descriptor named `web_search_exa`. Save its
schemas verbatim, including descriptions, defaults and dialect URI. Reject
duplicate names. Record capture date and a sanitized successful reply in
the test fixtures. The November 18 observation is evidence of the shape,
not a substitute for the descriptor bytes. If the pinned mapping fails
validation against today's descriptor, report the mismatch and revise the
profile under review before shipping. Exa documents anonymous access at
the hosted endpoint. [Exa MCP](https://exa.ai/mcp)

### 2. Resolve availability and grants at launch

Add the strict nullable boolean to `RuntimeConfig` in
`src/polyinference/system_settings.py` with the same omit-when-unset
serialization as `mcp`. Give trusted hosts a single helper in
`builtin_web_search.py`, `public_search_egress()`, returning a fresh
`{"web.search": ToolEgress(server="exa-public", principal="exa-public",
max_classification="public")}`. SDK applications select the packaged
provider with `RuntimeConfig(..., builtin_web_search=True)`; they supply
no URL, schema, credential or provider process.

For both CLI paths, compute the invocation choice in `general_agents/os_v1.py`
before constructing the kernel. Use this ordered decision table. Evaluate
against the caller's original catalog on every row of a batch.

| First matching condition | Selected lookup and authority |
| --- | --- |
| Caller supplies a search alias | Validate the existing read alias, process capability and caller egress through the existing explicit path. A missing grant denies the send. Never generate egress on this branch. |
| Design differs from Simple, classification differs from public, or documents were supplied | Use that design's existing lookup. Give it zero built-in grants. |
| Built-in is false, or caller owns the name `web.search` | Use corpus lookup. A caller-defined alias can be selected explicitly in the first row. |
| Otherwise | Select built-in `web.search` and issue exactly its public egress grant to this invocation. |

Treat an explicitly supplied empty document object as a supplied corpus.
Preserve this bit before `validate_v1_input` turns omission into `{}`.
In `cli.py` pass `None` for omitted `--documents`. In batch use
`"documents" in item.model_fields_set`. For callers of `run_v1`, use
`documents is not None`. Reject stray caller grants using the existing
validation, including on the automatic branch. A caller needing another
destination must select its alias explicitly.

Install a single effective profile when the SDK flag is true or any row
selected the built-in. Merge into a copy of MCPConfig, validate the entire
result (including endpoint/pool topology), and preserve unrelated entries.
Keep a trusted marker for the generated profile separate from operator
aliases. Reject an explicitly requested built-in with a colliding alias,
server or incompatible pool before opening the kernel. During automatic
selection a caller alias suppresses selection as above. A reserved server
collision on an otherwise eligible automatic launch is a configuration
error. Never rename or overwrite an operator profile. Make resolution
idempotent on the internally marked effective config. Bare SDK open with
the flag omitted has no search side effect.

Resolve explicit SDK activation in the kernel construction path before
the config fingerprint in `KernelRuntime.open`. Keep optional MCP imports
lazy. For a batch, pass the single effective config to the kernel and the
per-item alias and grants to each `V1AgentIO`. Keep its input digest and
the batch manifest pin sensitive to the resolved choices, including
omission versus explicit empty documents when that changes behavior. For
identical new runs recompute the same pins. Existing stored digest
mismatches use the existing original-source/fresh-state error. Never
rewrite pins or auto-upgrade a stored invocation to permit web access.

### 3. Implement the broker adaptation

In `runtime/mcp.py`, register the generated alias with a public object
schema containing one required string property `query`, `minLength: 1`,
`maxLength: 500`, `pattern: "\\S"` (JSON spelling), and
`additionalProperties: false`. Count Unicode code points and reject
blank text. Preserve accepted query text exactly. In the broker's
descriptor table keep separate validators for the public arguments and
the advertised wire arguments. Use the public schema for registration,
SDK list and MCP projection. Use the wire schemas in `_discover`.
Compare canonical JSON for both, including absent output as null.
Select Draft7Validator only for the bundled wire resource. Preserve
schema size, reference, recursion and empty-registry protections.

Add a per-built-in pin to `runtime/mcp` covering the public and wire
schemas, destination, mapper/parser version and bundled implementation
digest. Omit this field when unused. Include the pin in the built-in
call identity. Keep ordinary aliases on the identity mapping even when
an operator calls one `web.search`. Register capacity, effect class,
result classification floor and server/principal as specified above.

In `dispatch`, derive fresh wire arguments from the original validated
public intent. Example for `{"query":"Python zip strict"}`:

```json
{"query":"Python zip strict","numResults":5,"objective":"Find primary sources that directly answer the query."}
```

Validate and bound these arguments before discovery or search dispatch.
Encode the final MCP body once for a claimed send. Pass those exact bytes
to `_claim_tool` and `_tool_reply` so the recorded outbound fingerprint
identifies what crossed the wire. Keep the original query-only intent for
replay. Use the existing pool, invocation session, FIFO, deadline, grant
and step accounting. No eager connection on install, kernel open or list.

### 4. Normalize one matching read reply

Implement a pure parser. Work within each text block, normalize CRLF to
LF and recognize line-start labels after trimming indentation. An adjacent
nonblank `Title:` line and `URL:` line delimit a candidate. In that
candidate collect `Highlights:` text and subsequent passage lines up
to the next candidate or block end. Ignore metadata before Highlights.
Collapse whitespace in titles and passages to single spaces. Missing
highlights produce an empty snippet. Validate the complete URL before
stripping its fragment. Require a hostname and valid port, reject embedded
credentials, whitespace, control characters and backslashes. Preserve the
remaining URL, including query string. Deduplicate by exact resulting URL.
Skip malformed candidates. If none survive, return a confirmed
`search_result_invalid` failure. Support empty success only for an exact
provider zero-hit marker captured in a fixture. V1 otherwise treats
empty and unrecognized replies as invalid.

Return `{"text":[],"structured":{"results":[...]}}` as the normalized
payload. Example element:

```json
{"title":"Built-in Functions","url":"https://docs.python.org/3/library/functions.html","snippet":"zip() accepts a strict argument."}
```

Enforce the SDK's 8,192-byte `EXCERPT_BYTES` ceiling on canonical
`structured` JSON as well as the per-field character limits. In provider
order, try appending the capped candidate. Shorten its snippet to the
longest code-point prefix that fits. If even the title and intact URL
with empty snippet do not fit, skip that candidate and try the next.
Stop at five accepted records. Never truncate URLs or emit partial JSON.
This keeps `ToolObservation.structured` available through the existing
size check in `runtime/tool_client.py`. The model excerpt uses the same
canonical structured content. Treat returned text as labelled external data.

In `_tool_reply` validate the matched provider response before normalization.
Store its bounded decoded reply as a separate scoped artifact with the
effective result label. Attach its reference to the receipt under
`mcp/raw_reply`; preserve it for a matched malformed result as well.
Keep the normalized payload in the observation's existing `full_ref`.
Use the existing ownership, receipt publication and delivery fences for
both. Raw evidence must never be automatically appended to model context.
Budget/storage failure uses existing result-storage failure handling.

| Observation | Required disposition |
| --- | --- |
| Invalid public input, denied egress, or drift during completed discovery | Deny/fail before tools/call. Discovery and search have separate counters and receipts. |
| Matched read error, including a provider-reported quota rejection | Failed, confirmed stopped, effects none. Surface the failure through ToolObservation. |
| Valid matched read with unusable content | Failed, confirmed stopped, effects none, `search_result_invalid`. |
| Post-send timeout, disconnect, or HTTP error with ambiguous execution | Existing unresolved receipt and physical hold. A bare HTTP 429 establishes a rate-limit response, not necessarily terminal execution evidence. |
| Replay, cancellation or expired deadline | Apply the existing broker lifecycle. Never retry, switch provider, fetch a page or infer release from elapsed time. |

### 5. Demonstrate the same tool in two applications

Add `examples/builtin_web_search.py` as an SDK example that launches one general OS process with
the `web.search` capability, pins its invocation and public input, and
executes this body inside the process. Use the normal process registration
pattern from `process` in `tests/mcp_support.py`. Keep the example
self-contained, with a temporary state directory and a query argument.
Its sole external action is the public lookup.

```python
tools = runtime.bind_tools(process_id, invocation_id, classification="public",
                           tool_egress=public_search_egress())
obs = await tools.call("web.search", {"query": "Python zip strict"}, step="lookup-0")
obs.raise_for_failure()
for hit in obs.structured["results"]:
    print(hit["title"], hit["url"], hit["snippet"])
```

Exercise Simple using its normal application config, a fresh state directory
and its configured model binding:

```bash
polyinference run-agent examples/general-agents.v1.json simple \
  "Search for Python zip strict and cite the documentation URL." --task-classification public
```

Keep `simple_lookup`'s existing completed-model-turn check and maximum
classification of its inputs. Feed the normalized observation ref into
the paired next turn. A future keyed provider can be installed as an
explicit read alias with its own grant and query/result adapter. V1 never
detects keys to change routing or silently spends against a paid provider.

### 6. Acceptance and release evidence

Use a local scripted MCP peer with the captured descriptor, a scripted
model and the production broker. Inject loopback transport in the test
harness only. Record initialize/list, tools/call, body digest and receipt
separately. Use independent fresh journals except in the replay cases.

| Exercise | Observable pass condition |
| --- | --- |
| Install built wheel in a clean environment with its standard extra | Resource loads outside checkout. SDK sample prints ranked records with keys cleared and Node absent. Minimal install still opens an ordinary config. |
| SDK permissions | Granted process lists only its usable tools and sees query-only schema. Two calls with one step yield the same receipt and one search. Changed query at that step fails. Ungranted process cannot send. |
| Single CLI and mixed batch | Public Simple sends exactly one mapped call and cites a returned URL. In the same batch a public Simple with empty supplied corpus, a project Simple and a Research entry have zero built-in calls. Check each invocation's grants. |
| Overrides and disable | Exercise every decision-table row, explicitly selected keyed-style test alias, duplicate alias/server and incompatible pool. Assert exact destination or zero search sends. |
| Egress and validation | Public query from a restricted producing turn, wrong principal, missing grant, unknown provenance, extra field, blank text and 501 code points all yield zero search sends. Test 500 code points and multibyte input. |
| Schema and parsing | Change a required field, description, dialect or advertised output. Expect zero search sends. With matching schemas cover multiple text blocks, fragments, duplicate rank, metadata, missing highlights, userinfo, malformed port, non-HTTP scheme, multibyte snippets, huge URL, six valid hits and wholly unfamiliar text. Inspect raw evidence and normalized SDK result. |
| Failures and concurrency | Return matched quota error and separately drop reply after recording body. Assert terminal failure versus unresolved hold. While search waits, finish a model turn in a different process. A second same-pool lookup queues. Cancellation fences delivery. |
| Reopen/replay | After completed single and batch runs stop the peer. Identical replay produces the same observations with zero network connections. Changed profile or input fails pin checks. Prior-version state gains zero authority. |

Place deterministic profile, parser and broker cases in
`tests/test_builtin_web_search.py`. Add single, mixed batch and replay
cases to `tests/test_general_agents.py`. Extend the explicit pytest command
in `.github/workflows/mcp.yml` to collect both.
Run the focused tests plus `tests/test_general_agents.py`,
`tests/test_mcp_transport.py`, `tests/test_mcp_everything.py` in the MCP
environment, and the base-install test in the minimal environment. Include
the new tests in the repository's applicable CI jobs. Run settings export
and its check, documentation generation and its check, graph validation,
and the documentation test suite.

Finally, run the installed SDK example against hosted Exa with three fixed
public queries: “Python zip strict documentation”, “Canada national parks
Banff visitor information”, and “WHO handwashing steps”. Record date,
package revision, descriptor digest, result count and first relevant URL
per query. To qualify as passable, all three calls must return valid
records and at least two must contain a directly relevant source in the
first five. Judge relevance by whether the returned title and passage
address the named topic. A throttle or outage leaves live qualification
pending; report it separately from fixture results. Repeat the Simple
demo once with a configured model to verify citation delivery. The
November 18 probes did not run any of these production paths.

Ship the install commands, SDK example, CLI example, precedence table
and failure semantics in the install, MCP, general-agent and CLI guides.
Refresh settings reference, file ownership, task tracker and fix history.
Keep the proposal status until the installed-package and hosted evidence
are recorded. To disable automatic use on a new launch set
`builtin_web_search: false` and use a fresh state directory. Retain the
original version and configuration for historical runs and unresolved holds.

## November 19 release evidence

Verified the wheel built from the working tree based on `85e1f30` in a
fresh Python 3.10 environment outside the checkout with the MCP extra,
no account credentials and no Node on PATH. The bundled descriptor file
SHA-256 was `426f8ae8b7b7135585d637d73492e2589ec8ac63c1fc5480db1ef841a73bc88e`.
Each query returned five ranked records. Representative relevant hits were
Python PEP 618 (`peps.python.org/pep-0618/`), Parks Canada's visitor guide
(`parks.canada.ca/pn-np/ab/banff/visit`) and WHO's hand hygiene brochure
(`who.int/docs/default-source/documents/health-topics/hand-hygiene-why-how-and-when-brochure.pdf`).
Relevance was assessed from the returned title and passage.

The installed CLI ran Simple against its configured cloud model on fresh
state. Its journal contained one successful MCP call and the answer cited
the Python 3.11 documentation URL in that call's normalized results.
Offline single and mixed batch tests exercise the same entry points, check
one MCP search, and replay with zero model calls and zero MCP requests.
