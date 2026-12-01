"""Credential-free, synchronous MCP search fixture for Simple."""

import json
import sys

PROTOCOL = "2025-11-25"
SCHEMA = {
    "type": "object", "required": ["query"],
    "properties": {"query": {"type": "string", "maxLength": 500}},
    "additionalProperties": False,
}


def dispatch(method, params):
    if method == "initialize":
        return {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                "serverInfo": {"name": "polyinference-search-fixture", "version": "1"}}
    if method == "tools/list":
        return {"tools": [{"name": "search", "inputSchema": SCHEMA}]}
    if method == "tools/call" and params["name"] == "search":
        query = params["arguments"]["query"]
        return {"structuredContent": {"query": query, "hits": [
            {"source": "fixture/field-guide", "text": "The example trailhead opens at 09:00."},
        ]}, "content": []}
    if method == "ping":
        return {}
    raise KeyError(method)


def serve():
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        reply = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            reply["result"] = dispatch(request["method"], request.get("params", {}))
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    serve()
