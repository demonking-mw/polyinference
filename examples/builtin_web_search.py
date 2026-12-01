"""Look up one public query from a standalone process, without a model endpoint."""

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

from polyinference.builtin_web_search import ALIAS, public_search_egress
from polyinference.config import Endpoint, RuntimeConfig
from polyinference.contracts import ProcessSpec
from polyinference.primitives import digest, now
from polyinference.runtime.kernel import KernelRuntime


async def search(query, directory, enrollment=None):
    endpoint = Endpoint(model="unused", inference_location="local", protocol="chat")
    config = RuntimeConfig(repository=str(directory), state_directory=str(directory), prepare_repository=False,
                           local=endpoint, cloud=endpoint, role_bindings={"general": "local"}, builtin_web_search=True)
    runtime = KernelRuntime(config)
    try:
        alias, egress, program = ALIAS, public_search_egress(), None
        if enrollment is not None:
            from polyinference.chatgpt_search import ALIAS as CHATGPT_ALIAS
            from polyinference.chatgpt_search import install

            alias, egress = CHATGPT_ALIAS, install(runtime, enrollment)
            program = runtime.chatgpt_search_program
        await runtime.open()
        scope = runtime.scope.model_copy(update={"process_id": "lookup"})
        source = runtime.artifacts.put(query.encode(), scope, classification="public")
        rule = dict(rule_id="local", roles=["general"], phases=["*"], axis="harness_class",
                    eligible_classes=["chat"], enforcement="hard", unit="model_decisions",
                    accounting_scope="run", accounting_group_id="run", window_slots=1,
                    max_total_variation=0, rounding_slack_slots=0, infeasible_action="reject")
        spec = ProcessSpec(record_id="spec/lookup", revision=1, scope=scope, created_at=now(),
            process_id="lookup", parent_process_id=None, entry_point="lookup", role="general",
            input_refs=[source], task_spec_ref=None, attempt_id=None, workspace_id=None,
            program=program or dict(program_id="public-search-example", program_version="1", state_schema_version="1",
                         graph_digest=digest(Path(__file__).read_bytes()), prompt_bundle_digest=digest(b"")),
            schedule=dict(priority=dict(priority_class="normal", relative_value=50, aging_allowed=True, deadline=None),
                distribution=dict(policy_id="static", version=1, fidelity="strict", rules=[rule],
                                  max_rebindings=0, minimum_residence_ms=0, migration_boundaries=["before_start"]),
                data_policy=dict(policy_ref="grant/run", allowed_inference_locations=["local"],
                                 allowed_destination_classes=["local"], maximum_classification="public"),
                requirements=[], prerequisites=[], resource_hints=[], conflict_keys=[], locality_refs=[]),
            grant_ref="grant/run", budget_account_ref="budget/run", limits=config.limits,
            output_schema_ref="web-search/1", resume_strategy="portable_context", extensions={"mcp/invocation": "demo"})
        runtime.processes.register(spec, "local", capabilities=[alias])
        tools = runtime.bind_tools("lookup", "demo", classification="public", tool_egress=egress)

        async def lookup():
            observation = await tools.call(alias, {"query": query}, step="lookup-0")
            observation.raise_for_failure()
            return observation.structured

        return await runtime.processes.start("lookup", lookup)
    finally:
        await runtime.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="Public search query")
    parser.add_argument("--chatgpt-enrollment", type=Path, help="Private explicit ChatGPT Search enrollment")
    args = parser.parse_args()
    state = Path(tempfile.mkdtemp(prefix="polyinference-search-"))
    print(f"Search journal: {state}", file=sys.stderr)
    print(json.dumps(asyncio.run(search(args.query, state, args.chatgpt_enrollment)), ensure_ascii=False, indent=2))
