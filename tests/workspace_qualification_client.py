"""Opt-in concurrent live workspace trials. All inputs are synthetic.

Use one fresh evidence directory per trial. 'observe' never submits.
Raw evidence is local and may contain provider/session identifiers.
"""

import argparse
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import httpx


def cases(group):
    local = {"general": "local"}
    cloud = {"general": "cloud"}
    mixed = {"local": "local", "cloud": "cloud"}
    if group == "burst":
        return [
            ("warehouse", "simple", local, "Eight trays of 13 bolts less 17 shipped. Answer with the number and bolts.", ["87", "bolt"], {}),
            ("dispatcher", "simple", local, "Truck LIME-27 is due Thursday. Reply with its code and day only.", ["lime-27", "thursday"], {}),
            ("tutor", "simple", cloud, "Explain in a sentence why 25 is a square of 5. Include both numbers.", ["25", "5"], {}),
            ("editor", "writer", mixed, "Draft a two-sentence notice that the Cedar desk opens at 09:30 on Monday. Keep all three details.", ["cedar", "09:30", "monday"], {}),
            ("analyst", "research", mixed, "Using the provided records, report the departure gate and time for Kite. Cite the record IDs.", ["b7", "14:35"], {"documents": {"gate-note": "Kite departs from gate B7.", "time-note": "Kite departs at 14:35."}}),
            ("lead", "supervisor", mixed, "Plan a two-step handoff: count 18 orange labels and deliver them to the Elm desk. Include quantity, color and desk.", ["18", "orange", "elm"], {}),
        ]
    if group == "search":
        return [
            ("researcher", "research", mixed, "Look up the official Python PEP that introduced zip(strict=True). Give its number and the official PEP URL. Use one lookup question.", ["618", "peps.python.org"], {"public_search": True}),
            ("reader", "simple", local, "Return only the shelf code AZURE-81.", ["azure-81"], {}),
        ]
    if group == "research":
        return [
            ("language-teacher", "research", mixed,
             "Use one lookup on the public Python PEP site. Which PEP introduced assignment expressions? "
             "Give its number and official URL, and the spelling of the operator. Use the search reply as evidence.",
             ["572", "peps.python.org/pep-0572", ":="], {"public_search": True}),
            ("library-author", "research", mixed,
             "Use one lookup on the public Python PEP site. Which PEP is the specification for structural "
             "pattern matching? Give the PEP number, official URL and its companion tutorial PEP.",
             ["634", "peps.python.org/pep-0634", "636"], {"public_search": True}),
            ("private-archivist", "research", mixed,
             "Using the attached rehearsal note only, give the project codename and room. Cite its record ID.",
             ["maple-finch", "lilac", "rehearsal-note"],
             {"documents": {"rehearsal-note": "The MAPLE-FINCH rehearsal is in the Lilac room."}}),
        ]
    if group == "local":
        return [
            (f"clerk-{i}", "simple", local, f"The tag is {tag}. Reply with only that tag.", [tag.lower()], {})
            for i, tag in enumerate(("QUARTZ-31", "WREN-84", "MICA-20", "ASPEN-92"))
        ]
    if group == "same-document":
        prompt = ("Read the attached dispatch record. In one sentence give the rehearsal room, "
                  "confirmation code and source ID. Use one lookup question.")
        return [(desk, "research", mixed, prompt, [room.lower(), ticket.lower(), "dispatch-note"],
                 {"documents": {"dispatch-note": f"The rehearsal room is {room}. Confirmation code: {ticket}."}})
                for desk, room, ticket in (("usher", "Willow Annex", "CIRRUS-781"),
                                           ("stage-manager", "Cedar Studio", "TOPAZ-492"))]
    raise ValueError(group)


def utc():
    return datetime.now(timezone.utc).isoformat()


class Trial:
    def __init__(self, args):
        self.directory = args.directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self.manifest = self.directory / "manifest.json"
        self.lock = threading.Lock()
        self.origin = f"http://127.0.0.1:{args.port}"
        self.client = httpx.Client(base_url=self.origin + "/api/workspace",
                                   headers={"Origin": self.origin}, timeout=30, trust_env=False)

    def record(self, event, **details):
        with self.lock, (self.directory / "events.jsonl").open("a") as stream:
            row = {"at": utc(), "event": event, **details}
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            if event != "sample":
                print(event, details.get("name", ""), details.get("status", ""), flush=True)

    def prepare(self, group):
        root = self.client.get(self.origin + "/api/workspace").raise_for_status().json()["state_root_id"]
        entries = []
        for name, agent, models, prompt, terms, extra in cases(group):
            body = dict(api_version=2, state_root_id=root, action="send",
                        expected_admission_revision=0, id=uuid.uuid4().hex, agent=agent,
                        models=models, text=prompt, **extra)
            entries.append(dict(name=name, body=body, terms=terms))
        if group == "same-document":
            for entry in entries:
                entry["forbidden"] = [term for other in entries if other is not entry
                                      for term in other["terms"] if term not in entry["terms"]]
        with self.manifest.open("x") as stream:
            json.dump(dict(origin=self.origin, root=root, entries=entries), stream, indent=2)
        gate = threading.Barrier(len(entries))

        def submit(entry):
            gate.wait(timeout=15)
            started = utc()
            try:
                response = self.client.post("send", json=entry["body"])
                self.record("ack", name=entry["name"], started=started, status=response.status_code,
                            receipt=response.json())
            except httpx.RequestError as exc:
                self.record("ack_unknown", name=entry["name"], status=type(exc).__name__)

        with ThreadPoolExecutor(len(entries)) as pool:
            list(pool.map(submit, entries))

    def prepare_followups(self):
        root = self.client.get(self.origin + "/api/workspace").raise_for_status().json()["state_root_id"]
        desks = []
        for name, ticket, other in (("night", "CYPRESS-468", "WILLOW-927"),
                                    ("day", "WILLOW-927", "CYPRESS-468")):
            head = dict(api_version=2, id=uuid.uuid4().hex, state_root_id=root, action="send",
                        expected_admission_revision=0, agent="simple", models={"general": "local"},
                        text=f"Your dispatch ticket is {ticket}. Confirm the ticket code exactly.",
                        documents={"handoff-note": "For this desk's rehearsal only."})
            follow = {**head, "id": uuid.uuid4().hex, "chat_id": head["id"], "target_invocation_id": head["id"],
                      "action": "queue" if name == "night" else "steer", "models": {"general": "cloud"},
                      "include_previous": True, "expected_tail_id": head["id"],
                      "text": "Return only the dispatch ticket code from the previous exchange."}
            del follow["documents"]
            desks.append([dict(name=name + "-open", body=head, terms=[ticket.lower()], forbidden=[other.lower()]),
                          dict(name=name + "-follow", body=follow, terms=[ticket.lower()], forbidden=[other.lower()],
                               expected_included=head["id"])])
        with self.manifest.open("x") as stream:
            json.dump(dict(origin=self.origin, root=root, entries=[e for desk in desks for e in desk]), stream, indent=2)
        gate = threading.Barrier(len(desks))

        def dispatch(desk):
            gate.wait(timeout=10)
            for entry in desk:
                row = entry["body"]
                started = utc()
                response = self.client.post("send", json=row)
                self.record("ack", name=entry["name"], started=started, status=response.status_code,
                            receipt=response.json())
                if response.status_code != 202:
                    break
                if "chat_id" in row:
                    replay = self.client.post("send", json=row)
                    stable = replay.status_code == 202 and replay.json() == response.json()
                    self.record("replay", name=entry["name"], status=replay.status_code, stable=stable)
                    return stable
            return False

        with ThreadPoolExecutor(len(desks)) as pool:
            return all(list(pool.map(dispatch, desks)))

    def observe(self, seconds):
        manifest = json.loads(self.manifest.read_text())
        root = manifest["root"]
        if self.client.get(self.origin + "/api/workspace").raise_for_status().json()["state_root_id"] != root:
            raise RuntimeError("workspace root changed")
        entries = {e["body"]["id"]: e for e in manifest["entries"]}
        events = [json.loads(s) for s in (self.directory / "events.jsonl").read_text().splitlines()]
        rejected = {r["name"] for r in events if r["event"] == "ack" and r["status"] != 202}
        pending = {i for i, e in entries.items() if e["name"] not in rejected}
        failed = bool(rejected)
        deadline = time.monotonic() + seconds
        previous = None
        while pending and time.monotonic() < deadline:
            view = self.client.get(self.origin + "/api/workspace").raise_for_status().json()
            if view["state_root_id"] != root:
                raise RuntimeError("workspace root changed")
            monitor = self.client.get("os", params={"state_root_id": root}).raise_for_status().json()
            statuses = {r["id"]: r["status"] for r in view["runs"] if r["id"] in entries}
            sample = dict(statuses=statuses, active=monitor["active_ids"], lanes=[
                {k: lane[k] for k in ("name", "held", "ordinary_waiters", "finishing_waiters", "retained_held", "limit")}
                for lane in monitor["lanes"]], unresolved=monitor["unresolved"], host_error=view["host_error"])
            if sample != previous:
                self.record("sample", **sample)
                previous = sample
            for identity in list(pending):
                if statuses.get(identity) in ("running", "claimed", "queued"):
                    continue
                params = {"id": identity, "state_root_id": root}
                entry = entries[identity]
                chat_params = {**params, "id": entry["body"].get("chat_id", identity)}
                chat = self.client.get("chat", params=chat_params).raise_for_status().json()
                row = next((r for r in chat if r["id"] == identity), None)
                if row is None or row["status"] in ("running", "claimed", "queued"):
                    continue
                inspection = self.client.get("invocation", params=params).raise_for_status().json()
                answer = row.get("answer") or ""
                missing = [term for term in entry["terms"] if term not in answer.casefold()]
                unexpected = [term for term in entry.get("forbidden", []) if term in answer.casefold()]
                context_ok = row.get("included_run") == entry.get("expected_included")
                foreign = [p["id"] for p in inspection["processes"] if not p["id"].startswith("ga-" + identity)]
                passed = (row["status"] == "completed" and not missing and not unexpected and context_ok
                          and not foreign and bool(inspection["processes"]))
                self.record("result", name=entry["name"], status=row["status"], passed=passed, missing=missing,
                            unexpected=unexpected, context_ok=context_ok, foreign=foreign, transcript=row, inspection=inspection)
                failed |= not passed
                pending.remove(identity)
            if pending:
                time.sleep(0.8)
        self.record("end", status="incomplete" if pending else "finished", pending=sorted(pending),
                    rejected=sorted(rejected), failed=failed)
        return 1 if failed or pending else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("burst", "search", "research", "local", "followups", "same-document", "observe"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--port", type=int, default=18766)
    parser.add_argument("--seconds", type=int, default=360)
    args = parser.parse_args()
    trial = Trial(args)
    try:
        if args.mode == "followups":
            if not trial.prepare_followups():
                return 1
        elif args.mode != "observe":
            trial.prepare(args.mode)
        return trial.observe(args.seconds)
    finally:
        trial.client.close()


if __name__ == "__main__":
    raise SystemExit(main())
