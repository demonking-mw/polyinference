"""Install an explicitly enrolled, account-backed search tool."""

import os
import sys
from pathlib import Path

from ..contracts import ProgramRef
from ..mcp_contracts import MCPConfig, ToolEgress
from ..primitives import canonical, digest
from .ledger import SearchLedger
from .protocol import INPUT_SCHEMA, OUTPUT_SCHEMA, PREFIX

ALIAS = "web.search.chatgpt"
SERVER = "chatgpt-web"


def enrollment_path(config):
    if config.chatgpt_search_enrollment:
        return Path(config.chatgpt_search_enrollment).expanduser().absolute()
    return Path.home() / ".local/share/polyinference/chatgpt-search"


def install(runtime, directory, *, recovery=False):
    directory = Path(directory).absolute()
    ledger = SearchLedger(directory)
    if ledger.disconnected() and not recovery:
        raise ValueError("ChatGPT Search enrollment is disconnected")
    principal = ledger.principal
    catalog = (runtime.mcp_catalog or MCPConfig()).model_dump(mode="json")
    if SERVER in catalog["servers"] or ALIAS in catalog["tools"]:
        raise ValueError("ChatGPT Search conflicts with an existing MCP profile")
    catalog["servers"][SERVER] = {
        "transport": "stdio", "argv": [sys.executable, "-m", __package__, str(directory)],
        "pool": principal.removeprefix("chatgpt-"), "principal": principal, "capacity": 1,
    }
    if ledger.enrollment["mode"] == "browser":
        catalog["servers"][SERVER]["env_from"] = {
            name: name for name in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR") if name in os.environ
        }
    catalog["tools"][ALIAS] = {
        "server": SERVER, "remote": "search", "version": 1, "effect_class": "external_write",
        "description": "Send the exact query to ChatGPT and return the assistant text verified by conversation read-back.",
        "max_classification": "public", "result_classification": "project", "idempotency_field": "write_key",
        "input_schema": INPUT_SCHEMA, "output_schema": OUTPUT_SCHEMA,
    }
    runtime.mcp_catalog = MCPConfig.model_validate(catalog)
    program = ProgramRef(
        program_id="chatgpt-web-search", program_version="1", state_schema_version="1",
        graph_digest=digest(canonical([
            digest(path.read_bytes()) for path in sorted(Path(__file__).parent.glob("*.py"))
        ])), prompt_bundle_digest=digest(PREFIX.encode()),
    )
    runtime.register_mcp_write(ALIAS, program=program, verify_completion=ledger.verify_reply,
                               verify_evidence=ledger.verify_evidence, ownership=ledger)
    runtime.chatgpt_search_program = program
    return {ALIAS: ToolEgress(server=SERVER, principal=principal, max_classification="public")}
