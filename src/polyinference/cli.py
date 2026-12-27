"""Command line entry points; no credentials are written to state."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shlex
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import scheduler_enabled
from .agent.controller import ProjectAgent
from .agent.services import AgentServices
from .config import AgentConfig, RuntimeConfig
from .history import save_run_history
from .os_config import BOUNDS
from .primitives import canonical
from .runtime.kernel import KernelRuntime
from .runtime.storage import Conflict, Records


def load_saved_credentials():
    """Read the private credential file as data, without executing shell code."""
    if "ANTHROPIC_API_KEY" in os.environ:
        return
    path = Path.home() / ".config" / "polyinference" / "anthropic.env"
    if not path.is_file():
        return
    for number, line in enumerate(path.read_text().splitlines(), 1):
        try:
            parts = shlex.split(line, comments=True)
        except ValueError:
            raise ValueError(f"Invalid credential file syntax at {path}:{number}") from None
        if parts[:1] == ["export"]:
            parts = parts[1:]
        if not parts:
            continue
        if len(parts) != 1 or "=" not in parts[0]:
            raise ValueError(f"Expected KEY=value at {path}:{number}")
        name, value = parts[0].split("=", 1)
        if name == "ANTHROPIC_API_KEY":
            os.environ.setdefault(name, value)


def load_config(path, *, context=None):
    source = Path(path).resolve()
    text = _config_text(source)
    model = AgentConfig
    document = json.loads(text) if '"inference_simulation"' in text else None
    if isinstance(document, dict) and "inference_simulation" in document:
        from .agent.inference_simulation import SimulationAgentConfig

        model = SimulationAgentConfig
        context = {**(context or {}), "resolve_environment_capacity": False}
    config = model.model_validate_json(text, context=context)
    return config.model_copy(
        update={
            "repository": str((source.parent / config.repository).resolve()),
            "state_directory": str((source.parent / config.state_directory).resolve()),
            **({"local_strata_config": str((source.parent / config.local_strata_config).resolve())}
               if config.local_strata_config is not None else {}),
            **({"output_directory": str((source.parent / config.output_directory).resolve())}
               if config.output_directory is not None else {}),
        }
    )


def load_runtime_config(path):
    source = Path(path).resolve()
    config = RuntimeConfig.model_validate_json(_config_text(source))
    return config.model_copy(update={
        "repository": str((source.parent / config.repository).resolve()),
        "state_directory": str((source.parent / config.state_directory).resolve()),
    })


def _config_text(source):
    text = source.read_text(encoding="utf-8")

    def unique_fields(items):
        fields = dict(items)
        if len(fields) != len(items):
            raise ValueError("Duplicate field in runtime configuration")
        return fields

    # Pydantic's default JSON parser keeps the last value for duplicate keys.
    json.loads(text, object_pairs_hook=unique_fields)
    return text


async def reconcile_workspace(source, operation_id, evidence):
    from .ui_workspace import acquire_workspace_lock
    from .ui_workspace_host import install_workspace_search

    root = source.parent.parent
    if not (root / "workspace-v2.sqlite").is_file():
        raise ValueError("Missing workspace database")
    with acquire_workspace_lock(root):
        model = RuntimeConfig
        if scheduler_enabled():
            from .scheduler.routing import RoutingConfig

            model = RoutingConfig
        config = model.model_validate_json(
            _config_text(source), context={"resolve_environment_capacity": False})
        if config.state_path != source.parent / "state" or not (config.state_path / "records.sqlite").is_file():
            raise ValueError("Use the original workspace's shared-v2/effective-config.json and journal")
        runtime = KernelRuntime(config)
        try:
            install_workspace_search(runtime)
            # Applying operator evidence sends no requests. Keep unavailable
            # managed bindings pinned without demanding unrelated credentials.
            await runtime.open(allow_unavailable=scheduler_enabled())
            retained = runtime.records.get("effect/" + operation_id)
            if not retained:
                raise ValueError("Unknown workspace operation")
            request = retained[1]["request"]
            if (request["payload"]["kind"] not in {"model_query", "agent_job"}
                    or not runtime.records.get("workspace/process-owner/" + request["scope"]["process_id"])):
                raise ValueError("Only workspace inference can be confirmed stopped here. MCP requires verified evidence.")
            await runtime.reconcile_stopped(operation_id, evidence)
            return runtime.diagnostics()
        finally:
            await runtime.close()


async def apply_resume(engine, request_ref):
    """Compatibility entry point; coding policy belongs to the agent."""
    if engine.app.ports.records.get("resume-outcome/" + request_ref):
        raise ValueError("This resume request has already been handled")
    await engine.resume(request_ref)


async def execute(config, *, save_history=True, retry_task=None, retry_reason=None, retry_output_reason=None,
                  resume_request_ref=None):
    metadata = {
        "id": uuid.uuid4().hex[:12],
        "state": str(config.state_path),
        "repository": config.repository,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "error": None,
    }
    runtime = KernelRuntime(config)
    try:
        await runtime.open()
        if config.local_strata_config:
            from .agent.local_provider import sync_local_provider
            facts = sync_local_provider(config)
            key = "coding/local-provider-startup"
            prior = runtime.records.get(key)
            runtime.records.compare_and_publish({key: prior[0] if prior else 0}, {key: facts})
            if facts["restart_required"]:
                raise ValueError("Local Strata startup configuration updated from local_token_limits; "
                                 "restart Strata before starting this fresh run")
        if getattr(config, "inference_simulation", None) is not None:
            from .agent.inference_simulation import install_simulation

            await install_simulation(runtime, config.inference_simulation)
        app = AgentServices(runtime, config)
        engine = ProjectAgent(app)
        if resume_request_ref is not None:
            await engine.initialize()
            await engine.resume(resume_request_ref)
        if retry_task is not None:
            await engine.initialize()
            await engine.retry_worker(retry_task, retry_reason or "explicit model recovery")
        if retry_output_reason is not None:
            await engine.initialize()
            engine.retry_outputs(retry_output_reason)
        await engine.run()
        return app.get("app/run")
    except BaseException as exc:
        metadata["error"] = str(exc)[:config.tuning.diagnostic_error_chars] or type(exc).__name__
        raise
    finally:
        try:
            await runtime.close()
        finally:
            if save_history:
                metadata["finished_at"] = datetime.now(timezone.utc).isoformat()
                await save_run_history(config, metadata=metadata)


async def probe_endpoint(config, name):
    """One small readiness request; never starts an application run."""
    from .runtime.codex import CodexAppServer
    from .runtime.inference import CompletedBudgetExceeded, HTTPInference

    endpoint = getattr(config, name)
    messages = [{"role": "user", "content": 'Return only {"status":"ready"}. Use no tools.'}]
    if endpoint.protocol == "codex_proxy":
        raise ValueError("Probe the proxy through its separately pinned snapshot configuration")
    client = CodexAppServer(endpoint, tuning=config.tuning) if endpoint.protocol == "codex_app_server" else HTTPInference(endpoint, tuning=config.tuning)
    client.output_cap = config.max_model_response_bytes
    pair = config.token_limits_for_binding(name)
    try:
        if pair and endpoint.protocol != "codex_app_server":
            prepared = client.prepare(messages, pair.output_tokens)
            size = len(canonical(prepared))
            if size > config.request_byte_limit():
                raise ValueError("Readiness probe exceeds the request byte ceiling")
            measured = await asyncio.wait_for(client.count_input(prepared), endpoint.timeout_seconds) if endpoint.input_token_count_path else None
            tokens = measured["tokens"] if measured else size
            if tokens > pair.input_tokens:
                raise ValueError("Readiness probe exceeds the local input token cap")
        if endpoint.protocol == "codex_app_server":
            with tempfile.TemporaryDirectory(prefix="polyinference-probe-") as directory:
                result = await client.generate_job(
                    messages,
                    Path(directory),
                    {
                        "type": "object",
                        "properties": {"status": {"type": "string"}},
                        "required": ["status"],
                        "additionalProperties": False,
                    },
                )
        else:
            result = await client.generate(messages, pair.output_tokens if pair else None)
        emitted = (result.get("usage") or {}).get("outputTokens")
        if pair and isinstance(emitted, int) and emitted > pair.output_tokens:
            raise CompletedBudgetExceeded(result, pair.output_tokens, scope="native_thread_total")
        return {
            "endpoint": name,
            "protocol": endpoint.protocol,
            "model": result["model"],
            "reply": result["text"],
            "usage": result["usage"],
        }
    finally:
        await client.close()


def record_steering(state_directory, text):
    """Share the same atomic steering write between the CLI and local UI."""
    if not isinstance(text, str) or not text.strip() or len(text) > BOUNDS["resume_chars"]:
        raise ValueError(f"Enter steering instructions of 1–{BOUNDS['resume_chars']} characters")
    path = Path(state_directory).resolve() / "records.sqlite"
    if not path.is_file():
        raise ValueError("Wait until the run has initialized")
    records = Records(path)
    try:
        for _ in range(5):
            retained = records.get("app/run")
            if not retained:
                raise ValueError("Wait until the run has initialized")
            version, run = retained
            if run["status"] == "completed":
                raise ValueError("Completed run is immutable; start a new run")
            sequence = run["steering_received"] + 1
            try:
                records.compare_and_publish(
                    {"app/run": version},
                    {
                        "app/run": {
                            **run,
                            "status": "active" if run["status"] == "paused" else run["status"],
                            "starts_closed": True,
                            "steering_received": sequence,
                            "captured_workers": sorted(
                                set(run["captured_workers"]) | set(run["active_workers"])
                            ),
                            "completion_proposed": False,
                        }
                    },
                    {f"steering/{sequence:08d}": {"sequence": sequence, "text": text.strip()}},
                )
                return sequence
            except Conflict:
                continue
        raise ValueError("Run state changed repeatedly; please send the update again")
    finally:
        records.db.close()


def main():
    parser = argparse.ArgumentParser(description="PolyInference portable LangGraph coding agent")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "resume", "validate-config"):
        item = sub.add_parser(name)
        item.add_argument("config")
        if name == "resume":
            item.add_argument("--text", default="", help="Optional instructions for continuing the run")
    item = sub.add_parser("run-agent", help="Run one of the four general LangGraph agents on OS V1")
    item.add_argument("config", help="OS-only RuntimeConfig JSON; use fresh state for each task")
    item.add_argument("design", choices=["simple", "supervisor", "research", "writer"])
    item.add_argument("task")
    item.add_argument("--documents", help="JSON object mapping source IDs to supplied document text")
    item.add_argument("--search-tool", "--simple-search-tool", dest="simple_search_tool", help="MCP read alias for Simple or Research")
    item.add_argument("--web-search-provider", choices=["auto", "exa", "chatgpt"])
    item.add_argument("--task-classification", choices=["public", "project", "restricted"], default="project",
                      help="Public Simple and Research tasks without supplied documents can search the web via anonymous MCP")
    item.add_argument("--tool-egress", help="Trusted launch JSON mapping tool aliases to egress grants")
    item = sub.add_parser("run-agents", help="Run a concurrent general-agent batch on one OS kernel")
    item.add_argument("config", help="OS-only RuntimeConfig JSON; use fresh state for a new batch")
    item.add_argument("manifest", help="JSON array of invocation objects")
    mode = item.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="Check routes and inputs without submitting")
    mode.add_argument("--add-to", metavar="BATCH", help="Add one invocation to this running batch")
    item.add_argument("--allow-add", type=int, default=0, metavar="N", help="Accept up to N live additions")
    item.add_argument("--web-search-provider", choices=["auto", "exa", "chatgpt"])
    item.add_argument("--sim-haiku", action="store_true", help="Use remote Haiku for the local role")
    item = sub.add_parser("scheduler-status", help="Inspect a managed batch")
    item.add_argument("state_directory")
    mode = item.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true")
    mode.add_argument("--result", metavar="ID", help="Read one answer as soon as it is ready")
    mode.add_argument("--input", metavar="ID", help="Show the private task text and current accepted revision")
    item = sub.add_parser("scheduler-control", help="Request an action on a managed objective")
    item.add_argument("state_directory")
    item.add_argument("action", choices=["pause", "resume", "cancel", "set_priority", "correct"])
    item.add_argument("id")
    item.add_argument("--priority")
    item.add_argument("--task")
    item.add_argument("--revision", type=int)
    item.add_argument("--request-id", help="Stable identity for a retryable control")
    item = sub.add_parser("workspace", help="Open the local chat and monitoring workspace")
    item.add_argument("config", help="OS-only RuntimeConfig JSON for general agents")
    item.add_argument("--web-search-provider", choices=["auto", "exa", "chatgpt"])
    item.add_argument("--port", type=int, default=8765)
    item.add_argument("--sim-haiku", action="store_true", help="Use remote Haiku for the local role")
    item = sub.add_parser("ui")
    item.add_argument("--port", type=int, default=8765)
    item.add_argument("--config")
    item.add_argument("--state")
    def simulation_slots(value):
        try:
            count = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError("--sim-batch requires an integer from 1 to 16") from None
        if not 1 <= count <= 16:
            raise argparse.ArgumentTypeError("--sim-batch requires an integer from 1 to 16")
        return count
    item.add_argument("--sim-batch", type=simulation_slots, metavar="N",
                      help="Invocation-only remote Haiku simulation with N workers/slots (1..16)")
    item.add_argument("--sim-inference", action="store_true",
                      help="Show opt-in normal/buggy/slow-buggy inference controls before Start")
    item = sub.add_parser("probe")
    item.add_argument("config")
    item.add_argument("--endpoint", choices=["local", "cloud"], default="cloud")
    item = sub.add_parser("configure-local")
    item.add_argument("config")
    item.add_argument("--strata-config", help="Existing Strata launch JSON to synchronize before restarting Strata")
    item = sub.add_parser("status")
    item.add_argument("state_directory")
    item = sub.add_parser("steer")
    item.add_argument("state_directory")
    item.add_argument("text")
    item = sub.add_parser("export")
    item.add_argument("state_directory")
    item.add_argument("output")
    item = sub.add_parser("operation")
    item.add_argument("state_directory")
    item.add_argument("operation_id")
    item = sub.add_parser("events")
    item.add_argument("state_directory")
    item.add_argument("--after", type=int, default=0)
    item = sub.add_parser("cancel")
    item.add_argument("state_directory")
    item.add_argument("process_id")
    item.add_argument("--reason", default="operator cancellation")
    item = sub.add_parser("reconcile")
    item.add_argument("config")
    item.add_argument("operation_id")
    item.add_argument(
        "--confirm-stopped",
        action="store_true",
        required=True,
        help="Attest that provider execution AND host descendants have ended",
    )
    item.add_argument("--evidence", required=True, help="Text file recording termination evidence")
    item = sub.add_parser("retry-model")
    item.add_argument("config")
    item.add_argument("task_id")
    item.add_argument("--reason", required=True)
    item = sub.add_parser("retry-output")
    item.add_argument("config")
    item.add_argument("--reason", required=True)
    search = sub.add_parser("search", help="Inspect or reconcile a ChatGPT Search enrollment")
    search_commands = search.add_subparsers(dest="search_command", required=True)
    for command in ("setup", "status", "disconnect", "reconcile"):
        action = search_commands.add_parser(command)
        action.add_argument("config")
        if command == "reconcile":
            action.add_argument("operation_id")
    args = parser.parse_args()
    try:
        if args.command in {"run-agents", "scheduler-status", "scheduler-control"}:
            if scheduler_enabled():
                from .scheduler.batch.cli import legacy_batch
                from .scheduler.batch.cli import main as managed

                if not legacy_batch(args):
                    if args.command == "run-agents" and not args.preview and args.add_to is None:
                        load_saved_credentials()
                    return managed(args)
            elif args.command != "run-agents" or args.preview or args.add_to is not None or args.allow_add:
                raise ValueError("This command requires scheduling")
        load_saved_credentials()
        if args.command == "search":
            from .chatgpt_search.operator import operate

            if args.search_command == "reconcile" and scheduler_enabled():
                from .scheduler.batch.cli import reconcile
                from .scheduler.routing import load_config as routing_config

                result = asyncio.run(reconcile(routing_config(args.config), args.operation_id))
            else:
                result = asyncio.run(operate(load_runtime_config(args.config), args.search_command,
                                             getattr(args, "operation_id", None)))
            print(json.dumps(result, indent=2))
            return
        if args.command == "run-agent":
            from .general_agents.os_v1 import run_v1

            config = load_runtime_config(args.config)
            if args.web_search_provider:
                config = config.model_copy(update={"web_search_provider": args.web_search_provider})
            documents = json.loads(Path(args.documents).read_text()) if args.documents else None
            if args.documents and not isinstance(documents, dict):
                raise ValueError("Documents must be a JSON object")
            tool_egress = json.loads(Path(args.tool_egress).read_text()) if args.tool_egress else None
            result = asyncio.run(run_v1(args.design, config, args.task, documents,
                                        simple_search_tool=args.simple_search_tool,
                                        task_classification=args.task_classification, tool_egress=tool_egress))
            print(json.dumps(result, indent=2))
            return
        if args.command == "run-agents":
            from pydantic import TypeAdapter

            from .general_agents.os_v1 import BatchInvocation, run_v1_batch

            config = load_runtime_config(args.config)
            if args.web_search_provider:
                config = config.model_copy(update={"web_search_provider": args.web_search_provider})
            if args.sim_haiku:
                from .agent.system_settings import general_agent_haiku_simulation

                config = general_agent_haiku_simulation(config)
            invocations = TypeAdapter(list[BatchInvocation]).validate_json(Path(args.manifest).read_bytes())
            results = asyncio.run(run_v1_batch(config, invocations, simulated_local=args.sim_haiku))
            print(json.dumps(results, indent=2))
            if any(row["status"] == "failed" for row in results):
                raise SystemExit(1)
            return
        if args.command == "workspace":
            from .ui import serve_workspace

            serve_workspace(args.config, args.port, sim_haiku=args.sim_haiku,
                            web_search_provider=args.web_search_provider)
            return
        if args.command == "configure-local":
            from .agent.local_provider import sync_local_provider
            print(json.dumps(sync_local_provider(load_config(args.config), args.strata_config), indent=2))
            return
        if args.command == "retry-output":
            result = asyncio.run(execute(load_config(args.config), retry_output_reason=args.reason))
            print(json.dumps(result, indent=2))
            if result["status"] != "completed":
                sys.exit(2)
            return
        if args.command == "retry-model":
            result = asyncio.run(execute(load_config(args.config), retry_task=args.task_id, retry_reason=args.reason))
            print(json.dumps(result, indent=2))
            if result["status"] != "completed":
                sys.exit(2)
            return
        if args.command == "reconcile":

            async def recover():
                source = Path(args.config).resolve()
                if (source.parts[-2:] == ("shared-v2", "effective-config.json")
                        and "objective" not in json.loads(_config_text(source))):
                    return await reconcile_workspace(source, args.operation_id, Path(args.evidence).read_text())
                if scheduler_enabled() and "objective" not in json.loads(_config_text(source)):
                    from .scheduler.batch.cli import reconcile
                    from .scheduler.routing import load_config as routing_config

                    return await reconcile(routing_config(source), args.operation_id, Path(args.evidence).read_text())
                runtime = KernelRuntime(load_config(args.config))
                try:
                    await runtime.open()
                    AgentServices(runtime, runtime.config)
                    await runtime.reconcile_stopped(args.operation_id, Path(args.evidence).read_text())
                    return runtime.diagnostics()
                finally:
                    await runtime.close()

            try:
                print(json.dumps(asyncio.run(recover()), indent=2))
            except OSError as exc:
                raise ValueError(f"Could not read reconciliation files: {exc}") from exc
            return
        if args.command == "ui":
            from .ui import serve

            serve(args.port, args.config, args.state, sim_batch=args.sim_batch,
                  **({"sim_inference": True} if args.sim_inference else {}))
            return
        if args.command == "probe":
            print(json.dumps(asyncio.run(probe_endpoint(load_config(args.config), args.endpoint)), indent=2))
            return
        if args.command in {"run", "resume", "validate-config"}:
            config = load_config(args.config)
            if args.command == "validate-config":
                print("Configuration valid; endpoint availability has not been tested.")
                return
            request_ref = None
            if args.command == "resume":
                from .runtime.processes import request_resume

                records = Records(config.state_path / "records.sqlite")
                try:
                    request_ref = request_resume(records, text=args.text)
                finally:
                    records.db.close()
            result = asyncio.run(execute(config, resume_request_ref=request_ref))
            print(json.dumps(result, indent=2))
            if result["status"] != "completed":
                sys.exit(2)
            return
        db_path = Path(args.state_directory).resolve() / "records.sqlite"
        if args.command == "status" and not db_path.is_file():
            raise ValueError(f"State database not found: {db_path}")
        records = Records(db_path)
        try:
            if args.command == "events":
                print(json.dumps(records.events(args.after), indent=2))
            elif args.command == "cancel":
                from .agent.services import close_for_cancellation
                from .runtime.processes import request_cancel

                request_cancel(records, args.process_id, args.reason)
                close_for_cancellation(records, args.process_id)
                print("Cancellation recorded; the current effect settles before the process stops.")
            elif args.command == "status":
                run = records.get("app/run")
                report = {
                    "run": run[1] if run else None,
                    "processes": [value for _, _, value in records.scan("process-status/")],
                    "reservations": [
                        value for _, _, value in records.scan("reservation/") if value["state"] == "held"
                    ],
                    "owners": [value for _, _, value in records.scan("permit/") if value.get("process_id")],
                    "provisional": records.get("head/provisional"),
                    "reviewed": records.get("head/reviewed"),
                    "repository_setup": records.get("repository/setup"),
                    "repository_summary": records.get("coding/repository-summary"),
                    "tasks": [
                        {
                            **body,
                            "resolved": bool(
                                body.get("report_ref")
                                and records.get("resolution/" + body["report_ref"])
                                and records.get("resolution/" + body["report_ref"])[1]["action"]
                                in {"keep", "revert"}
                            ),
                        }
                        for _, _, body in records.scan("task/")
                    ],
                    "uncertain_operations": [
                        key[7:] for key, _, value in records.scan("effect/") if value["state"] == "uncertain"
                    ],
                }
                print(json.dumps(report, indent=2))
            elif args.command == "export":
                setup = records.get("repository/setup")
                git_directory = (setup[1].get("common_git_directory") if setup else None) or str(
                    Path(args.state_directory).resolve() / "repository.git")
                initial = records.get("head/initial")[1]["code"]["commit_id"]
                final = records.get("head/provisional")[1]["code"]["commit_id"]
                patch = subprocess.check_output(
                    [
                        "git",
                        "--git-dir",
                        git_directory,
                        "diff",
                        "--binary",
                        initial,
                        final,
                    ]
                )
                destination = Path(args.output).resolve()
                destination.write_bytes(patch)
                run = records.get("app/run")[1]
                accepted = run["status"] == "completed" and bool(run.get("acceptance_ref"))
                metadata = {
                    "artifact_status": "accepted" if accepted else "partial_provisional",
                    "run_status": run["status"],
                    "provisional_code": records.get("head/provisional")[1]["code"],
                    "reviewed_code": records.get("head/reviewed")[1]["code"],
                    "acceptance_ref": run.get("acceptance_ref"),
                    "semantic_review": run.get("semantic_completion"),
                    "blocker": run.get("blocker"),
                    "unresolved_reports": [
                        key
                        for key, _, _ in records.scan("report/")
                        if not records.get("resolution/" + key)
                        or records.get("resolution/" + key)[1]["action"] in {"retry", "defer"}
                    ],
                }
                Path(str(destination) + ".status.json").write_text(json.dumps(metadata, indent=2) + "\n")
                print(str(destination))
            elif args.command == "operation":
                value = records.get("effect/" + args.operation_id)
                print(json.dumps(value[1] if value else None, indent=2))
            else:
                sequence = record_steering(args.state_directory, args.text)
                print(f"Steering {sequence} recorded; started workers finish before review.")
        finally:
            records.db.close()
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
