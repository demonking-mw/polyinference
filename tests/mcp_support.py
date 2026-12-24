"""Credential-free process bootstrapping shared by the MCP fixtures."""

import json
from pathlib import Path

from conftest import static_schedule

from polyinference.config import Endpoint, RuntimeConfig
from polyinference.contracts import ProcessSpec
from polyinference.primitives import now

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = next(record for record in json.loads(
    (ROOT / "design-docs/langgraph-agent/examples.json").read_text())["records"]
    if record["kind"] == "process_spec")


def config(tmp, *, servers=None, tools=None, enable=True):
    endpoint = Endpoint(model="fixture", protocol="chat", inference_location="local", max_inflight=1)
    return RuntimeConfig(
        repository=str(tmp), state_directory=str(tmp / "state"), prepare_repository=False,
        local=endpoint, cloud=endpoint, max_workers=2, role_bindings={"general": "local", "local": "local"},
        mcp={"fixture_loopback": True, "servers": servers or {}, "tools": tools or {}} if enable else None,
    )


def process(runtime, pid, grants, *, classification="public", invocation=None, workspace=None, program=None,
            input_refs=()):
    scope = runtime.scope.model_copy(update={"process_id": pid})
    source = runtime.artifacts.put(b"fixture", scope, classification=classification)
    spec = ProcessSpec.model_validate({
        **TEMPLATE, "record_id": "process-spec/" + pid, "scope": scope, "created_at": now(),
        "required_features": [], "extensions": {"mcp/invocation": invocation} if invocation else {},
        "process_id": pid, "parent_process_id": None, "role": "general", "entry_point": "fixture",
        "task_spec_ref": None, "attempt_id": None, "workspace_id": workspace,
        "input_refs": [source, *input_refs], "program": program or TEMPLATE["program"],
        "limits": runtime.config.limits, "output_schema_ref": "fixture/1",
        "grant_ref": "grant/run", "budget_account_ref": "budget/run",
        "schedule": static_schedule(TEMPLATE["schedule"], runtime.config, "general"),
    })
    runtime.processes.register(spec, "local", capabilities=grants)
    return spec


def client(runtime, pid, *, invocation="fixture", name="test.echo", ceiling="public"):
    return runtime.bind_tools(pid, invocation, classification="public", tool_egress={
        name: {"server": "fixture", "principal": "fixture-principal", "max_classification": ceiling},
    })
