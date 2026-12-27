"""CLI launch, read-only follow and authenticated requests to the live batch owner."""

import asyncio
import json
import sqlite3
import sys
import uuid
from contextlib import closing
from pathlib import Path

from ..routing import load_config
from .host import config_pin, launch_pin, open_managed_batch, preview_managed_batch
from .manifest import MAX_ROW_BYTES, MAX_ROWS, parse_manifest
from .operator import TERMINAL, _display_time, _task_limits, command, inspect_batch


def legacy_batch(args):
    """A pre-scheduler manifest pin keeps its original launcher and ID scheme."""
    if args.command != "run-agents" or args.preview or args.allow_add or args.add_to is not None:
        return False
    journal = load_config(args.config).state_path / "records.sqlite"
    if not journal.is_file():
        return False
    with closing(sqlite3.connect(journal.as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='records'").fetchone():
            return False
        pins = db.execute("SELECT key FROM records WHERE key IN ('general-agents/batch', 'runtime/managed')")
        return pins.fetchall() == [("general-agents/batch",)]


async def reconcile(config, operation_id, evidence=None):
    """Restore the original provider wiring under the kernel lease, without launching a graph."""

    from ...chatgpt_search import enrollment_path, install
    from ...runtime.kernel import KernelRuntime
    from ..dispatch import open_managed, prepare_config
    from .operator import BATCH

    journal = config.state_path / "records.sqlite"
    if not journal.is_file():
        raise ValueError("Reconcile requires the original journal")
    with closing(sqlite3.connect(journal.as_uri() + "?mode=ro", uri=True)) as db:
        record = db.execute("SELECT body FROM records WHERE key=?", (BATCH,)).fetchone()
    if not record:
        if evidence is not None:
            raise ValueError("Not a managed batch")
        from ...chatgpt_search.operator import operate

        return await operate(config, "reconcile", operation_id)
    inspect_batch(config.state_path)
    meta = json.loads(record[0])
    config = config.model_copy(update={"web_search_provider": meta["web_search_provider"]})
    if meta["simulated_local"]:
        from ...agent.system_settings import general_agent_haiku_simulation

        config = general_agent_haiku_simulation(config)
    if config_pin(config, meta["simulated_local"]) != meta["config"]:
        raise ValueError("Use the original batch configuration")
    effective = prepare_config(config).model_copy(update={"builtin_web_search": meta["builtin_web_search"]})
    runtime = KernelRuntime(effective)
    try:
        if runtime.records.get(BATCH)[1] != meta:
            raise ValueError("Batch changed during recovery")
        if runtime.records.get("chatgpt-search/launch"):
            install(runtime, enrollment_path(config), recovery=True)
        await open_managed(runtime)
        if evidence is None:
            call = runtime.records.get("mcp/call/" + operation_id)
            if not call or call[1]["alias"] != "web.search.chatgpt":
                raise ValueError("Not a ChatGPT Search operation")
            settled = runtime.reconcile_mcp("mcp/call/" + operation_id, {"lookup": "local_terminal_receipt"})
            return {"state": "settled" if settled else "unresolved", "operation_id": operation_id}
        effect = runtime.records.get("effect/" + operation_id)
        if not effect or effect[1]["request"]["payload"]["kind"] not in {"model_query", "agent_job"}:
            raise ValueError("Only inference can be confirmed stopped here")
        await runtime.reconcile_stopped(operation_id, evidence)
        return {"state": "confirmed_stopped", "operation_id": operation_id}
    finally:
        await runtime.close()


def emit(value, *, readable=False):
    utf8 = (getattr(sys.stdout, "encoding", None) or "").lower() in {"utf-8", "utf8"}
    print(json.dumps(value, indent=2, ensure_ascii=not (readable and utf8)), flush=True)


def _overview(report):
    """Put the operator's summary first without changing the underlying snapshot."""
    lines = []
    for index, row in enumerate(report["objectives"], start=1):
        label = row.get("id", f"Row {index}")
        if "priority" in row:
            label += f" [{row['priority']}]"
        lines.append(f"{label} {row.get('status_line', row['status'])}")
    hint = ("Use --input ID to check the accepted task or --result ID to read a finished answer "
            "while other tasks are still running. Both can show private text.")
    if any(row.get("depends_on") for row in report["objectives"]):
        hint += (" Only named results carry over from prerequisite tasks. Their files stay separate. "
                 "Use --input ID to check which results the scheduler loaded.")
    overview = {"overview": lines}
    # An operator may set a tighter clock for any invocation. The batch
    # clock cannot extend those limits. Omit rejected manifest rows.
    if cutoff := report.get("cutoff"):
        limits = {(row["cutoff"], row.get("stop_sending_at")) for row in report["objectives"]
                  if row.get("cutoff")}
        if limits and limits != {(cutoff, cutoff)}:
            labels = ["Batch cutoff " + _display_time(cutoff)]
            if len(limits) == 1:
                finish, send = next(iter(limits))
                labels.append(_task_limits(finish, send))
            else:
                labels.append("Tasks have different cutoffs. Check each cutoff and stop_sending_at below.")
                if any(send and send != finish for finish, send in limits):
                    labels.append("After sends stop, in-flight replies can still arrive before the task cutoff")
            overview["timing"] = " · ".join(labels)
    return {**overview, "inspect": hint, **report}


async def _run(config, rows, args):
    if args.add_to is not None:
        if args.allow_add or len(rows) != 1 or not isinstance(rows[0], dict) or not isinstance(rows[0].get("id"), str):
            raise ValueError("Use --add-to with exactly one identified invocation")
        emit(await command(config.state_path, {"action": "submit", "batch": args.add_to,
                                               "config": config_pin(config, args.sim_haiku), "row": rows[0]}))
        return
    options = dict(simulated_local=args.sim_haiku, allow_add=args.allow_add)
    if args.preview:
        results = preview_managed_batch(config, rows, **options)
    else:
        try:
            async with open_managed_batch(config, rows, **options) as batch:
                print(json.dumps({"batch": batch.meta["id"], "state": str(config.state_path),
                                  "objectives": batch.meta["entries"]}), file=sys.stderr, flush=True)
                results = await batch.wait(until_blocked=not args.allow_add)
        except RuntimeError as exc:
            if not isinstance(exc.__cause__, BlockingIOError):
                raise
            # A follower never owns, recovers, cancels or reopens the running journal.
            pin = launch_pin(config, rows, args.sim_haiku, args.allow_add, {})
            report = inspect_batch(config.state_path, pin=pin, all_results=True)
            if not report["finished"]:
                emit(report)
                raise SystemExit(3) from None
            results = report["objectives"]
    emit(results)
    if any(row["status"] not in {"eligible", "completed"} for row in results):
        raise SystemExit(1)


async def _main(args):
    if args.command == "scheduler-status":
        while True:
            report = inspect_batch(args.state_directory, args.result, input_id=args.input)
            if args.result is None and args.input is None:
                emit(_overview(report), readable=True)
            else:
                emit(report, readable=args.result is not None and report.get("status") not in TERMINAL)
            if not args.watch or report["finished"]:
                return
            await asyncio.sleep(1)
    elif args.command == "scheduler-control":
        request = {"id": args.id, "action": args.action, "priority": args.priority}
        if args.action == "correct":
            if args.revision is None or not args.task or args.request_id or args.priority:
                raise ValueError("A correction requires only --revision and --task")
            request.update(revision=args.revision, task=args.task)
        else:
            if args.task is not None:
                raise ValueError("Only correct accepts --task")
            request.update(revision=args.revision, request_id=args.request_id if args.request_id is not None
                           else uuid.uuid4().hex)
            print(json.dumps({"request_id": request["request_id"]}), file=sys.stderr, flush=True)
        emit(await command(args.state_directory, request))
    else:
        config = load_config(args.config)
        if args.web_search_provider:
            config = config.model_copy(update={"web_search_provider": args.web_search_provider})
        if args.sim_haiku:
            from ...agent.system_settings import general_agent_haiku_simulation

            config = general_agent_haiku_simulation(config)
        with Path(args.manifest).open("rb") as stream:
            limit = MAX_ROW_BYTES * (1 if args.add_to is not None else MAX_ROWS)
            raw = stream.read(limit + 1)
            if len(raw) > limit:
                raise ValueError("Manifest exceeds the managed input limit")
        await _run(config, parse_manifest(raw), args)


def main(args):
    try:
        asyncio.run(_main(args))
    except KeyboardInterrupt:
        print("Interrupted. Inspect the original state before resuming.", file=sys.stderr)
        raise SystemExit(130) from None
    except (OSError, sqlite3.Error) as exc:
        raise ValueError(f"Batch I/O failed ({type(exc).__name__})") from None
