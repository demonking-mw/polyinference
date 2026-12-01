"""Packaged anonymous Exa read profile. Network I/O belongs to the MCP broker."""

import json
from importlib.resources import files
from urllib.parse import urlsplit

from .mcp_contracts import EXCERPT_BYTES, PROTOCOL_VERSION, MCPConfig, ToolEgress
from .primitives import canonical, digest

ALIAS = "web.search"
SERVER = "exa-public"
PUBLIC_SCHEMA = {
    "type": "object",
    "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 500, "pattern": r"\S"}},
    "required": ["query"],
    "additionalProperties": False,
}


def public_search_egress():
    return {ALIAS: ToolEgress(server=SERVER, principal=SERVER, max_classification="public")}


def with_search_catalog(catalog):
    """Build from operator input only. A matching name never conveys built-in authority."""
    entries = (catalog or MCPConfig()).model_dump(mode="json")
    if SERVER in entries["servers"] or ALIAS in entries["tools"]:
        raise ValueError("Built-in search conflicts with a configured MCP server or alias")
    descriptor = json.loads(files(__package__).joinpath("exa-search-v1.json").read_bytes())
    if descriptor["protocol"] != PROTOCOL_VERSION:
        raise ValueError("Built-in search requires its packaged MCP protocol version")
    entries["servers"][SERVER] = dict(transport="http", url="https://mcp.exa.ai/mcp",
                                      pool=SERVER, capacity=1, principal=SERVER)
    entries["tools"][ALIAS] = dict(server=SERVER, remote=descriptor["remote"], version=descriptor["version"],
        description="Search the public web for relevant sources. Returns ranked titles, URLs and short passages.",
        effect_class="read", max_classification="public", input_schema=descriptor["input_schema"],
        output_schema=descriptor["output_schema"])
    return MCPConfig.model_validate(entries)


def adapter_pin(tool, server):
    source = files(__package__).joinpath("builtin_web_search.py").read_bytes()
    return digest(canonical([PROTOCOL_VERSION, tool.model_dump(mode="json"),
                             server.model_dump(mode="json"), PUBLIC_SCHEMA, digest(source)]))


def wire_arguments(arguments):
    return {"query": arguments["query"], "numResults": 5,
            "objective": "Find primary sources that directly answer the query."}


def _url(value):
    if any(char.isspace() or ord(char) < 32 or ord(char) == 127 or char == "\\" for char in value):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.port == 0:
            return None
        if parts.username is not None or parts.password is not None:
            return None
    except ValueError:
        return None
    return value.partition("#")[0]


def _candidates(block):
    lines = [line.strip() for line in block.splitlines()]
    starts = [i for i in range(len(lines) - 1)
              if lines[i].startswith("Title:") and lines[i + 1].startswith("URL:")]
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        title = " ".join(lines[start][6:].split())[:200]
        url = _url(lines[start + 1][4:].strip())
        if title and url:
            snippet = ""
            for i in range(start + 2, end):
                if lines[i].startswith("Highlights:"):
                    snippet = " ".join((" ".join([lines[i][11:], *lines[i + 1:end]])).split())[:700]
                    break
            yield {"title": title, "url": url, "snippet": snippet}


def normalize(blocks):
    results = []
    seen = set()
    for block in blocks:
        for hit in _candidates(block):
            if hit["url"] in seen:
                continue
            seen.add(hit["url"])
            snippet = hit["snippet"]
            hit["snippet"] = ""
            remaining = EXCERPT_BYTES - len(canonical({"results": [*results, hit]}))
            if remaining < 0:
                continue
            # Escaped JSON strings can consume several bytes per code point.
            lo, hi = 0, len(snippet)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if len(canonical(snippet[:mid])) - 2 <= remaining:
                    lo = mid
                else:
                    hi = mid - 1
            hit["snippet"] = snippet[:lo]
            results.append(hit)
            if len(results) == 5:
                return {"results": results}
    if not results:
        raise ValueError("search_result_invalid")
    return {"results": results}
