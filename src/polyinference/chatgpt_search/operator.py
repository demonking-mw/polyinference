"""Redacted operator actions for the Search enrollment and retained evidence."""

import asyncio

from . import enrollment_path, install
from .browser import BeforeSend, check_browser_session, setup_browser
from .ledger import SearchLedger


async def operate(config, action, operation_id=None):
    location = enrollment_path(config)
    if action in {"setup", "status"}:
        try:
            ledger = SearchLedger(location)
        except FileNotFoundError:
            if action == "status":
                return {"state": "login_required"}
            ledger = None
        except BeforeSend as exc:
            return {"state": exc.code}

        mode = ledger.enrollment["mode"] if ledger is not None else "browser"
        occupied = ledger is not None and not ledger.available()
        details = {"mode": mode, "account_occupied": occupied}
        if ledger is not None and ledger.disconnected():
            return {"state": "disconnected", **details}
        if occupied:
            return {"state": "busy", **details}
        if mode == "browser":
            try:
                if action == "setup":
                    await asyncio.to_thread(setup_browser, location)
                    if ledger is None:
                        SearchLedger(location)
                await asyncio.to_thread(check_browser_session, location)
            except BeforeSend as exc:
                if exc.code == "no_access_token":
                    return {"state": "login_required", "code": exc.code, **details}
                return {"state": exc.code, **details}
        return {"state": "ready", **details}
    if action == "disconnect":
        SearchLedger(location).disconnect()
        return {"state": "disconnected"}
    if action != "reconcile":
        raise ValueError("Unknown ChatGPT Search action")

    from ..primitives import canonical, digest
    from ..runtime.kernel import KernelRuntime
    from ..runtime.storage import Records

    journal = config.state_path / "records.sqlite"
    if not journal.is_file():
        raise ValueError("Reconcile requires the original run journal")
    records = Records(journal, tuning=config.tuning)
    try:
        launch = records.get("chatgpt-search/launch")
        pin = records.get("runtime/config")
        if launch and pin:
            effective = config.model_copy(update=launch[1])
            if digest(canonical(effective)) == pin[1]["digest"]:
                config = effective
    finally:
        records.db.close()
    runtime = KernelRuntime(config)
    try:
        install(runtime, location, recovery=True)
        await runtime.open()
        settled = runtime.reconcile_mcp("mcp/call/" + operation_id, {"lookup": "local_terminal_receipt"})
        return {"state": "settled" if settled else "unresolved", "operation_id": operation_id}
    finally:
        await runtime.close()
