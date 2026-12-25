"""Coordinator-only observation updates. The launch configuration remains the ceiling."""

from __future__ import annotations

from dataclasses import replace

from ...primitives import canonical, digest
from .contracts import Account, Observation


class Observations:
    def __init__(self, nodes, records):
        self.nodes = nodes
        self.records = records
        self.original = {node.account: node.limits for node in nodes.values()}
        self.generation = 0
        if records is not None:
            for name, ceiling in self.original.items():
                saved = records.get(self._key(name))
                if saved:
                    revision, body = saved
                    if body["ceiling"] != digest(canonical(ceiling)):
                        raise ValueError("Account policy differs from retained observation")
                    self._update(name, revision, Account.model_validate(body["account"]))

    def _key(self, name):
        return "scheduler/routing/observation/" + digest(canonical(name))

    def _update(self, name, revision, current):
        for key, node in self.nodes.items():
            if node.account == name:
                self.nodes[key] = replace(node, limits=current, observation_revision=revision)
        self.generation += 1

    def state(self, name):
        if name not in self.original:
            raise ValueError("Unknown account")
        node = next(node for node in self.nodes.values() if node.account == name)
        return {"revision": node.observation_revision, **node.limits.model_dump(mode="json")}

    def publish(self, name, observation, expected, at):
        if self.records is None:
            raise ValueError("Only a runtime coordinator can publish observations")
        state = self.state(name)
        if type(expected) is not int or state["revision"] != expected:
            raise ValueError("Stale account revision")
        report = Observation.model_validate(observation)
        ceiling = self.original[name]
        if not ceiling.verified:
            raise ValueError("Account identity not verified")
        key = self._key(name)
        current = self.records.get(key)
        if (current[0] if current else 0) != expected:
            raise ValueError("Stale account revision")
        prior = Account.model_validate(current[1]["account"]) if current else ceiling
        previous = [w.observed_at for w in prior.windows if w.observed_at]
        if current:
            previous.append(Observation.model_validate(current[1]["report"]).observed_at)
        if (report.observed_at > at or report.known_until <= at
                or previous and report.observed_at <= max(previous)):
            raise ValueError("Stale or future account observation")
        if len(report.used) != len(prior.windows) or (
                report.limits is not None and len(report.limits) != len(prior.windows)):
            raise ValueError("Expected a measurement for every configured window")
        concurrency = report.max_inflight or prior.max_inflight
        if ceiling.max_inflight and concurrency > ceiling.max_inflight:
            raise ValueError("Concurrency above pinned ceiling")
        windows = []
        for i, original in enumerate(ceiling.windows):
            limit = report.limits[i] if report.limits else prior.windows[i].limit
            if limit > original.limit:
                raise ValueError("Window above pinned ceiling")
            windows.append(original.model_copy(update={
                "used": report.used[i], "observed_at": report.observed_at,
                "limit": limit, "reserve": min(original.reserve, limit),
            }))
        cooldown = max(filter(None, (prior.cooldown_until, report.cooldown_until)), default=None)
        updated = prior.model_copy(update={
            "windows": tuple(windows), "max_inflight": concurrency, "known_until": report.known_until,
            "available": report.available, "cooldown_until": cooldown,
        })
        body = {"ceiling": digest(canonical(ceiling)), "account": updated.model_dump(mode="json"),
                "report": report.model_dump(mode="json")}
        self.records.compare_and_publish({key: expected}, {key: body}, {key + f"/{expected + 1}": body})
        self._update(name, expected + 1, updated)
        return expected + 1
