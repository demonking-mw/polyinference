"""Timed loopback qualification. No provider credentials or remote models.

Repeated, synchronized HTTP bursts exercise one persistent workspace across
idle periods, growing history and two index pages. The wire peer echoes a
unique ticket for each prompt and independently records its receipt.
"""

import argparse
import cProfile
import json
import math
import re
import threading
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import median

import httpx
from test_ui_workspace import config_for, server_for

from polyinference.primitives import canonical, digest
from polyinference.ui_workspace import Workspace


def emit(path, **row):
    with path.open("a") as stream:
        print(json.dumps({"at": datetime.now(timezone.utc).isoformat(), **row}), file=stream, flush=True)


def read_events(path):
    with path.open() as stream:
        # A line without its newline can belong to an in-progress or interrupted write.
        return [json.loads(line) for line in stream if line.endswith("\n")]


def timing(values):
    ordered = sorted(values)
    if not ordered:
        return None
    return {"samples": len(ordered), "median_s": round(median(ordered), 3),
            "p95_s": round(ordered[math.ceil(0.95 * len(ordered)) - 1], 3), "max_s": round(ordered[-1], 3)}


def report(directory):
    rows = read_events(directory / "waves.jsonl")
    batches = [r for r in rows if r["phase"] == "accepted"]
    drains = [r for r in rows if r["phase"] == "drained"]
    receipts = [receipt for r in batches for receipt in r["receipts"]]
    peer_path = directory / "peer.jsonl"
    peer = read_events(peer_path) if peer_path.exists() else []
    readers = {}
    for path in sorted(directory.glob("reader-*.jsonl")):
        samples = read_events(path)
        readers[path.stem] = {
            key: timing(r[key] for r in samples if key in r) for key in ("elapsed_seconds", "index_seconds", "os_seconds")
        }
        ticks = [r["skipped_ticks"] for r in samples if "skipped_ticks" in r]
        readers[path.stem]["missed_ticks"] = sum(ticks) if ticks else None
        readers[path.stem]["errors"] = [r["error"] for r in samples if "error" in r]
    return {
        "last_event": rows[-1]["phase"] if rows else None,
        "last_timestamp": rows[-1]["at"] if rows else None,
        "drained_waves": len(drains), "recorded_receipts": len(receipts),
        "http_202": sum(code == 202 for code, _, _ in receipts),
        "peer_calls": sum(r["phase"] == "enter" for r in peer),
        "peer_exits": sum(r["phase"] == "exit" for r in peer),
        "ack_latency": timing(seconds for _, _, seconds in receipts),
        "dashboard_latency_at_drain": timing(r["monitor_seconds"] for r in drains),
        "nonempty_drains": [r["wave"] for r in drains if r["holds"] or r["unresolved"]],
        "readers": readers,
        "verification": next((r for r in rows if r["phase"] == "verified"), None),
    }


def make_peer(directory):
    lock = threading.Lock()
    active = Counter()

    class Peer(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            markers = re.findall(r"QTK-[0-9]+-[0-9]+", str(body["messages"]))
            ticket = markers[-1] if markers else "MISSING"
            lane = body["model"]
            with lock:
                active[lane] += 1
                emit(directory / "peer.jsonl", phase="enter", ticket=ticket, active=dict(active))
            time.sleep(0.35)
            data = json.dumps({"model": lane, "choices": [{"finish_reason": "stop",
                               "message": {"role": "assistant", "content": json.dumps({"final": ticket})}}],
                               "usage": {"prompt_tokens": 80, "completion_tokens": 8, "total_tokens": 88}}).encode()
            with lock:
                active[lane] -= 1
                emit(directory / "peer.jsonl", phase="exit", ticket=ticket, active=dict(active))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer(("127.0.0.1", 0), Peer)


def wave(client, origin, root, index, directory):
    headers = {"Origin": origin}
    items = [{"id": uuid.uuid4().hex, "api_version": 2, "state_root_id": root,
              "expected_admission_revision": 0, "action": "send", "agent": "simple",
              "models": {"general": "cloud" if i % 3 == 0 else "local"},
              "text": f"Return this ticket unchanged: QTK-{index}-{i}"} for i in range(6)]
    emit(directory / "waves.jsonl", phase="planned", wave=index, inputs=items)
    gate = threading.Barrier(8)

    def send(body):
        gate.wait(timeout=10)
        start = time.monotonic()
        try:
            response = client.post("/api/workspace/send", headers=headers, json=body)
        except httpx.RequestError as exc:
            return None, {"id": body["id"], "error": type(exc).__name__}, round(time.monotonic() - start, 3)
        return response.status_code, response.json(), round(time.monotonic() - start, 3)

    with ThreadPoolExecutor(8) as pool:
        receipts = list(pool.map(send, [*items, items[0], items[1]]))
    emit(directory / "waves.jsonl", phase="accepted", wave=index, inputs=items, receipts=receipts)
    missing = [i for i, (code, _, _) in enumerate(receipts) if code is None]
    for i in missing:
        item = items[i if i < 6 else i - 6]
        confirm = {"id": item["id"], "state_root_id": root, "fingerprint": digest(canonical(item))}
        response = client.post("/api/workspace/confirm", headers=headers, json=confirm, timeout=20)
        emit(directory / "waves.jsonl", phase="receipt_after_timeout", wave=index, index=i,
             http_status=response.status_code, acknowledgement=response.json())
    assert all(code == 202 for code, _, _ in receipts), receipts
    assert receipts[0][1] == receipts[6][1] and receipts[1][1] == receipts[7][1]
    start = time.monotonic()
    while time.monotonic() - start < 35:
        state = client.get("/api/workspace").raise_for_status().json()
        by_id = {r["id"]: r["status"] for r in state["runs"]}
        if all(by_id.get(i["id"]) == "completed" for i in items):
            break
        time.sleep(0.2)
    else:
        raise AssertionError({i["id"]: by_id.get(i["id"]) for i in items})
    for i, item in enumerate(items):
        rows = client.get("/api/workspace/chat", params={"id": item["id"], "state_root_id": root}).json()
        assert len(rows) == 1 and rows[0]["answer"] == f"QTK-{index}-{i}", rows
        confirm = {"id": item["id"], "state_root_id": root, "fingerprint": digest(canonical(item))}
        receipt = client.post("/api/workspace/confirm", headers=headers, json=confirm)
        assert receipt.status_code == 200 and receipt.json() == receipts[i][1]
    monitor_start = time.monotonic()
    monitor = client.get("/api/workspace/os").raise_for_status().json()
    latency = time.monotonic() - monitor_start
    emit(directory / "waves.jsonl", phase="drained", wave=index, invocations=monitor["invocations"],
         effects=monitor["effect_counts"], holds=monitor["holds"], unresolved=monitor["unresolved"],
         monitor_seconds=latency, max_ack_seconds=max(r[2] for r in receipts))
    assert monitor["journals"] == 1 and not monitor["unavailable"]
    assert not monitor["holds"] and not monitor["unresolved"] and not monitor["active_ids"]
    print(f"Wave {index}: six answers, eight acknowledgements, monitor {latency:.3f}s", flush=True)
    return items


def watch_monitor(origin, root, reader, stop, directory):
    """Poll independently at the visible browser's 1.6-second refresh cadence."""
    samples = 0
    peak = 0.0
    next_tick = time.monotonic()
    with httpx.Client(base_url=origin, trust_env=False, timeout=20) as client:
        while not stop.is_set():
            start = time.monotonic()
            try:
                index = client.get("/api/workspace").raise_for_status().json()
                index_end = time.monotonic()
                assert index["state_root_id"] == root and not index["host_error"]
                monitor = client.get("/api/workspace/os", params={"state_root_id": root}).raise_for_status().json()
                assert monitor["journals"] == 1 and not monitor["unavailable"]
                observed = time.monotonic() - start
                next_tick += 1.6
                skipped = 0
                while next_tick <= start + observed:
                    next_tick += 1.6
                    skipped += 1
                emit(directory / f"reader-{reader}.jsonl", samples=samples, elapsed_seconds=observed,
                     index_seconds=index_end - start, os_seconds=start + observed - index_end, skipped_ticks=skipped,
                     invocations=monitor["invocations"], active=len(monitor["active_ids"]))
                peak = max(peak, observed)
                samples += 1
            except Exception as exc:
                emit(directory / f"reader-{reader}.jsonl", samples=samples, error=repr(exc))
                raise
            stop.wait(max(0, next_tick - time.monotonic()))
    return {"reader": reader, "samples": samples, "max_seconds": peak}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--waves", type=int, default=24)
    parser.add_argument("--interval", type=float, default=180)
    parser.add_argument("--readers", type=int, choices=range(0, 9), default=0)
    parser.add_argument("--profile-final-monitor", action="store_true",
                        help="Save a CPU profile of the settled OS dashboard projection after all timed samples")
    parser.add_argument("--report", action="store_true", help="Summarize existing evidence without starting a host")
    args = parser.parse_args()
    directory = args.directory.resolve()
    if args.report:
        print(json.dumps(report(directory), indent=2))
        return
    directory.mkdir(parents=True, exist_ok=False)
    first = time.monotonic()
    with make_peer(directory) as peer:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        config = config_for(directory)
        address = f"http://127.0.0.1:{peer.server_port}/v1"
        config = config.model_copy(update={"max_workers": 4, "builtin_web_search": False,
            "local": config.local.model_copy(update={"model": "local", "base_url": address, "max_inflight": 2}),
            "cloud": config.cloud.model_copy(update={"model": "cloud", "base_url": address, "max_inflight": 1})})
        (directory / "config.json").write_text(config.model_dump_json(indent=2))
        ws = Workspace(config)
        expected = []
        try:
            with server_for(ws) as (client, origin):
                root = client.get("/api/workspace").json()["state_root_id"]
                stop = threading.Event()
                with ThreadPoolExecutor(max(1, args.readers)) as pool:
                    readers = [pool.submit(watch_monitor, origin, root, r, stop, directory) for r in range(args.readers)]
                    try:
                        for index in range(args.waves):
                            time.sleep(max(0, first + index * args.interval - time.monotonic()))
                            expected.extend(wave(client, origin, root, index, directory))
                            for reader in readers:
                                if reader.done():
                                    reader.result()
                    finally:
                        stop.set()
                    if readers:
                        emit(directory / "waves.jsonl", phase="readers", results=[r.result() for r in readers])
                seen, params = [], {}
                while True:
                    page = client.get("/api/workspace/runs", params=params).raise_for_status().json()
                    seen.extend(r["id"] for r in page["runs"])
                    if not page["before"]:
                        break
                    params["before"] = page["before"]
                assert len(seen) == len(expected) and set(seen) == {r["id"] for r in expected}
                if args.profile_final_monitor:
                    profile = cProfile.Profile()
                    final = profile.runcall(ws.inspect_os)
                    profile.dump_stats(str(directory / "monitor.prof"))
                    assert final["invocations"] == len(expected) and not final["holds"]
        finally:
            ws.close()
            peer.shutdown()
            thread.join()
    events = [json.loads(line) for line in (directory / "peer.jsonl").read_text().splitlines()]
    calls = [r for r in events if r["phase"] == "enter"]
    assert Counter(r["ticket"] for r in calls) == Counter(r["text"].split()[-1] for r in expected)
    peaks = {lane: max(r["active"].get(lane, 0) for r in calls) for lane in ("local", "cloud")}
    assert peaks == {"local": 2, "cloud": 1}, peaks
    emit(directory / "waves.jsonl", phase="verified", waves=args.waves, calls=len(calls), peaks=peaks,
         elapsed_seconds=time.monotonic() - first)


if __name__ == "__main__":
    main()
