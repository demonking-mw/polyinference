# MCP tools for PolyInference processes

Enable `runtime/mcp-tools` version `1` by installing the optional `mcp` extra
and supplying a RuntimeConfig `mcp` block. An empty block enables the
process-bound interface for local capabilities. A populated block also allows
outbound MCP tools over stdio and Streamable HTTP `2025-11-25`.

| File | Responsibility |
| --- | --- |
| [mcp_contracts.py](../../src/polyinference/mcp_contracts.py) | Config, egress grants, evidence and observation types. |
| [tool_client.py](../../src/polyinference/runtime/tool_client.py) | Bound SDK, in-process MCP projection, artifact grants and labelled results. |
| [mcp.py](../../src/polyinference/runtime/mcp.py) | Catalog pin, FIFO capacity, durable dispatch, conflict permits and evidence recovery. |
| [mcp_transport.py](../../src/polyinference/runtime/mcp_transport.py) | Bounded stdio and HTTP, passive SDK codec, session I/O and expiration. |
| [Search server](../../examples/mcp_search_server.py), [config](../../examples/mcp-search.v1.json) and [batch](../../examples/mcp-search-batch.json) | Credential-free search tool for Simple and a batch launch example. |

## Invoke a granted tool

After `KernelRuntime.open()`, trusted bootstrap registers a process with the
needed capability and supplies its invocation ID and egress grant. The label
must reflect the source of the arguments. The client also checks the process's
input labels. Omitted provenance defaults to `restricted`.

```python
tools = runtime.bind_tools(
    process_id, invocation_id, classification="public",
    tool_egress={"web.search": {
        "server": "fixture", "principal": "fixture-search",
        "max_classification": "public",
    }},
)
observation = await tools.call("web.search", {"query": "trailhead"}, step="search-0")
observation.raise_for_failure()
reference = observation.as_observation_ref()
```

`list()` returns the caller's usable descriptors. `status(step)` and
`wait(step)` inspect the same step. `cancel(step)` withdraws unsent work or
fences delivery for a possible send. Stable step keys replay retained outcomes.
`bind_mcp_tools` exposes the same calls as in-process `list_tools` and `call_tool`
with a host-provided step. Local file, command, output and notification calls
reuse their existing process and workspace grants. Artifact chunks are scoped
by exact reference and bounded by the smaller of 32 KiB and the OS limit.

## Configure and recover external calls

Configure aliases with exact input and optional output schemas, effect class,
version, argument ceiling and optional `result_classification` floor. Server
profiles fix argv or URL, environment references, provider principal and pool.
Use a trusted installed child with an absolute executable path, or HTTPS with
certificate verification. `fixture_loopback` enables credential-free HTTP on
literal loopback addresses. The operator qualifies backend session isolation.
Each invocation owns its own child or HTTP client and cookie jar. Every session
against the same physical limit uses the same pool name and capacity.

For an external write, configure `idempotency_field` and install its pinned
completion verifier with `register_mcp_write` before opening the kernel.
The verifier accepts the retained owner record and normalized reply and
returns the provider reference established by that reply. Optional evidence
verifiers receive the exact owner record and provider proof. Tool verifiers
return `VerifiedToolEvidence` or `None`; control verifiers return a boolean.
`reconcile_mcp(owner_ref, evidence)` is a trusted bootstrap operation.

An explicit operator Resume may poll an installed `status` endpoint once.
The status profile has its own fixed URL, principal, credential reference and
physical pool. Its read-only POST receives the original owner, outbound
fingerprint, session/request identity, provider reference and stored write
key when present. The reply echoes `owner` and `probe` and supplies `evidence`.
A full pool sends zero probes. An unresolved tool or discovery exchange keeps
its capacity hold until verified terminal evidence arrives.

Tool waits use endpoint capacity without occupying an inference reservation.
Kernel progress includes redacted holds, eligibility, residency and result
readiness. Full scheduler-driven suspension and readmission remain proposed.
See the build specification and acceptance cases at
`design-docs/simplified-os/boundary/mcp.md`.
