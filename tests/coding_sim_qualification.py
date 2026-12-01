"""Opt-in live coding-console simulation in a fresh, disposable test project."""

import argparse
import asyncio
import json
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from polyinference.agent.inference_simulation import PREFIX, configure_simulation, install_simulation
from polyinference.agent.services import AgentServices
from polyinference.agent.system_settings import codex_subscription_endpoint
from polyinference.config import AgentConfig, Endpoint
from polyinference.contracts import ModelQuery
from polyinference.domain import Check, default_limits
from polyinference.runtime.kernel import KernelRuntime
from polyinference.ui import TestUI, make_server

SPECS = {
    "test_bins.py": ("remaining", "stock, shipped", "stock + shipped",
                     "remaining(19, 7) == 12 and remaining(4, 4) == 0"),
    "test_docks.py": ("label", "dock", "str(dock)",
                      "label(3) == 'D03' and label(12) == 'D12'"),
}


async def probe(config, root, options):
    """Isolate pacing from the coding agent's worker-prompt construction."""
    effective = configure_simulation(config, options)
    (root / "effective.json").write_text(effective.model_dump_json(indent=2))
    rt = await KernelRuntime(effective).open()
    try:
        await install_simulation(rt, effective.inference_simulation)
        app = AgentServices(rt, effective)
        tags = ["QUARTZ-514", "PEARL-209", "OPAL-386"]
        requests = []
        for i, tag in enumerate(tags):
            pid = f"probe-{i}"
            app.process(pid, "worker")
            context = app.context("Return only the ticket value as plain text.", {"ticket": tag}, [], pid, {})
            query = ModelQuery(role="worker", phase="development", prompt_template_ref="text/1",
                               context=context, response_schema_ref="text/1", capability_requirements=[],
                               temperature=None, session_ref=None)
            requests.append(app.ensure_request(pid, "ticket", query))
        tasks = [asyncio.create_task(rt.execute(request)) for request in requests]
        peak = 0
        previous = None
        start = time.monotonic()
        with (root / "progress.jsonl").open("x") as stream:
            while not all(t.done() for t in tasks):
                peak = max(peak, rt.admission["local"].active)
                updates = [{"phase": v["phase"], "id": v["operation_id"],
                            "virtual": v.get("simulated_tokens")} for _, _, v in rt.records.scan(PREFIX + "attempt/")]
                sample = dict(active=rt.admission["local"].active, attempts=updates)
                if sample != previous:
                    print(json.dumps(dict(seconds=time.monotonic() - start, **sample)), file=stream, flush=True)
                    previous = sample
                await asyncio.sleep(0.15)
        results = await asyncio.gather(*tasks)
        answers = [json.loads(rt.artifacts.read(r.output_refs[0]))["text"] if r.state == "succeeded" else None
                   for r in results]
        history = rt.records.scan(PREFIX + "attempt/")
        replay = await asyncio.gather(*(rt.execute(request) for request in requests))
        attempts = [v for _, _, v in history]
        outcome = dict(peak=peak, settings=options, answers=answers, tags=tags,
                       states=[r.state for r in results], uncertain=rt.uncertain(),
                       released=rt.admission["local"].active == rt.admission["local"].tokens == 0,
                       replay_unchanged=replay == results and history == rt.records.scan(PREFIX + "attempt/"),
                       attempts=attempts, elapsed_seconds=time.monotonic() - start)
        (root / "outcome.json").write_text(json.dumps(outcome, indent=2))
        print("Probe", outcome["states"], "peak", peak, "answers", answers, flush=True)
        return int(not (answers == tags and peak == 2 and outcome["released"] and outcome["replay_unchanged"]))
    finally:
        await rt.close()


def compare_readiness(root):
    from polyinference.cli import load_saved_credentials, probe_endpoint

    load_saved_credentials()
    manager = TestUI(root / "console", sim_batch=2)
    config = manager.configuration()
    cli_result = {}
    with make_server(manager, 0) as server:
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            with httpx.Client(base_url=origin, headers={"Origin": origin}, timeout=10, trust_env=False) as client:
                receipt = client.post("/api/endpoint-test", json={"endpoint_profile": "configured"})
                receipt.raise_for_status()
                try:
                    cli_result = asyncio.run(probe_endpoint(config, "local"))
                except Exception as exc:
                    cli_result = {"error": str(exc)}
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    ui = client.get("/api/runs").raise_for_status().json()["endpoint_probe"]
                    if ui["status"] != "running":
                        break
                    time.sleep(0.5)
        finally:
            server.shutdown()
            worker.join()
    passed = ui["status"] == "succeeded" and '"ready"' in cli_result.get("reply", "").lower()
    result = {"ui": ui, "cli": cli_result, "model": config.local.model,
              "pair": config.local_token_limits.model_dump(), "passed": passed}
    (root / "outcome.json").write_text(json.dumps(result, indent=2))
    print("Endpoint test:", ui["status"], "CLI:", cli_result.get("reply") or cli_result.get("error"), flush=True)
    return int(not passed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--seed", default=1124, type=int)
    parser.add_argument("--tps", default=100, type=int)
    parser.add_argument("--bug-rate", default=8, type=float)
    parser.add_argument("--probe", choices=["buggy", "slow-buggy"])
    parser.add_argument("--cloud-workers", action="store_true",
                        help="Use the coding application's specialist allocation as a comparison to local workers")
    parser.add_argument("--readiness", action="store_true", help="Compare coding-console and CLI Haiku endpoint probes")
    args = parser.parse_args()
    if args.cloud_workers and args.probe:
        parser.error("--cloud-workers applies to the coding-console trial")
    root = args.directory.resolve()
    root.mkdir(parents=True, exist_ok=False)
    if args.readiness:
        return compare_readiness(root)
    repo = root / "fixture"
    repo.mkdir()
    checks = []
    for file, (function, signature, initial, condition) in SPECS.items():
        (repo / file).write_text(f"def {function}({signature}):\n    return {initial}\n")
        checks.append(Check(name=file[:-3], argv=[sys.executable, "-B", "-c",
                            f"from {file[:-3]} import {function}; assert {condition}"]))
    for command in (["init", "-q"], ["add", "."], ["-c", "user.name=Fixture", "-c",
                    "user.email=fixture@example.invalid", "commit", "-qm", "Synthetic QA inputs"]):
        subprocess.run(["git", "-C", str(repo), *command], check=True)
    objective = ("Repair both independent QA fixture helpers. In test_bins.py, remaining(stock, shipped) "
                 "must return stock minus shipped, including zero. In test_docks.py, label(dock) "
                 "must return D plus a two-digit, zero-padded dock number. Keep both signatures. "
                 "Use separate one-file assignments with the matching configured check for each. "
                 "Complete only after both checks pass.")
    limits = default_limits().model_copy(update={"max_wall_time_ms": 900000})
    config = AgentConfig(repository=str(repo), state_directory=str(root / "unused"),
                         objective=objective, allowed_write_paths=list(SPECS), closure_paths=list(SPECS),
                         prepare_repository=False, check_execution="trusted", shell_execution="disabled",
                         checks=checks, local=Endpoint(model="local-placeholder"),
                         cloud=codex_subscription_endpoint(brokered_tools=True), limits=limits,
                         max_sprints=3)
    config_path = root / "base.json"
    if args.cloud_workers:
        config = config.model_copy(update={"senior_development_fraction": 1.0})
    config_path.write_text(config.model_dump_json(indent=2))
    options = dict(mode=args.probe or "slow-buggy", seed=args.seed, tps=args.tps, batch=2, bug_rate=args.bug_rate)
    if args.probe:
        return asyncio.run(probe(config, root, options))
    manager = TestUI(root / "console", config_path, sim_inference=True)
    with make_server(manager, 0) as server:
        driver = threading.Thread(target=server.serve_forever, daemon=True)
        driver.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            with httpx.Client(base_url=origin, headers={"Origin": origin}, trust_env=False, timeout=30) as client:
                result = client.post("/api/run", json={"repository": str(repo), "objective": objective,
                                                       "simulation": options})
                result.raise_for_status()
                identity = result.json()["id"]
                print(f"Accepted {identity} on {origin}, evidence {root}", flush=True)
                previous = None
                with (root / "progress.jsonl").open("x") as stream:
                    while manager.active == identity:
                        summaries = client.get("/api/runs").raise_for_status().json()["runs"]
                        summary = next(s for s in summaries if s["id"] == identity)
                        sample = {k: summary.get(k) for k in ("status", "error", "cost")}
                        if sample != previous:
                            print(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(), **sample)),
                                  file=stream, flush=True)
                            previous = sample
                        time.sleep(2)
                final = next(s for s in client.get("/api/runs").raise_for_status().json()["runs"]
                             if s["id"] == identity)
        finally:
            server.shutdown()
            driver.join()
    actual = {}
    for check in checks:
        result = subprocess.run(check.argv, cwd=repo, capture_output=True, text=True)
        actual[check.name] = {"code": result.returncode, "stderr": result.stderr[-500:]}
    outcome = dict(run_id=identity, status=final["status"], error=final.get("error"),
                   checks=actual, simulation=options, senior_development_fraction=config.senior_development_fraction)
    (root / "outcome.json").write_text(json.dumps(outcome, indent=2))
    print(json.dumps(outcome), flush=True)
    return int(final["status"] != "completed" or any(r["code"] for r in actual.values()))


if __name__ == "__main__":
    raise SystemExit(main())
