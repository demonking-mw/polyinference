"""Installed stdio MCP peer. Discovery never reads enrollment or opens a browser."""

import json
import sys

from jsonschema import Draft202012Validator

from ..mcp_contracts import PROTOCOL_VERSION
from ..primitives import digest
from ..runtime.mcp_deadline import MCPDeadline
from ..runtime.mcp_transport import bounded_json
from .ledger import SearchLedger
from .protocol import INPUT_SCHEMA, OUTPUT_SCHEMA, prompt


def search(directory, arguments):
    Draft202012Validator(INPUT_SCHEMA).validate(arguments)
    ledger = SearchLedger(directory, worker=True)
    key = arguments["write_key"]
    entry = ledger.peer_entry(key, arguments)
    if entry.get("outcome"):
        return entry["outcome"]
    unresolved = {"receipt_id": digest(key.encode())[7:], **ledger._empty_result("send_unresolved")}
    if entry["state"] != "prepared":
        return unresolved
    deadline = MCPDeadline.load(entry)
    try:
        message = prompt(arguments["query"])
        if digest(message.encode()) != entry["message_digest"]:
            raise ValueError("invalid_query")
    except ValueError:
        return ledger.terminal(key, code="invalid_query")
    if not deadline.remaining():
        return ledger.terminal(key, code="deadline")
    if ledger.disconnected():
        return ledger.terminal(key, code="login_required")
    from .browser import BeforeSend, open_login_page, open_turn

    try:
        with open_turn(ledger, message, deadline) as driver:
            if not ledger.begin_send(key, deadline):
                return ledger.terminal(key, code="login_required" if ledger.disconnected() else "deadline")
            if not deadline.remaining():
                return unresolved
            proof = driver.submit_and_observe()
            outcome = ledger.terminal(key, proof=proof, code=proof.get("code"))
    except BeforeSend as exc:
        if ledger.peer_entry(key, arguments)["state"] == "prepared":
            return ledger.terminal(key, code=exc.code)
    except Exception:
        # DOM, transport and local storage failures after intent carry no settlement proof.
        pass
    else:
        # Headless Chrome has closed, so the interactive browser can take the profile.
        if (ledger.enrollment["mode"] == "browser" and outcome["code"] == "no_access_token"
                and outcome["post_status"] is None and not ledger.disconnected()):
            open_login_page(ledger.directory)
        return outcome
    return unresolved


def dispatch(directory, method, params):
    if method == "initialize":
        return {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}},
                "serverInfo": {"name": "polyinference-chatgpt-search", "version": "1"}}
    if method == "tools/list":
        return {"tools": [{"name": "search", "inputSchema": INPUT_SCHEMA, "outputSchema": OUTPUT_SCHEMA}]}
    if method == "ping":
        return {}
    if method == "tools/call" and params["name"] == "search":
        return {"content": [], "structuredContent": search(directory, params["arguments"])}
    raise KeyError(method)


def serve(directory):
    for line in sys.stdin.buffer:
        request = bounded_json(line)
        if "id" not in request:
            continue
        reply = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            reply["result"] = dispatch(directory, request["method"], request.get("params", {}))
        except Exception:
            reply["error"] = {"code": -32603, "message": "ChatGPT Search could not complete the request"}
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    serve(sys.argv[1])
