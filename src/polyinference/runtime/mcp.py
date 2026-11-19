"""Kernel-owned admission, dispatch and settlement for outbound MCP tools."""

from __future__ import annotations

import asyncio
import copy
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry

from ..contracts import ErrorDetail, OperationRequest, OperationResult, ProgramRef, UsageMeasure
from ..mcp_contracts import (
    ARGUMENT_BYTES,
    CLASSIFICATION_RANK,
    PROTOCOL_VERSION,
    ToolEgress,
    VerifiedToolEvidence,
    classification_max,
)
from ..ports import RecordConflict
from ..primitives import canonical, digest, now
from .mcp_transport import (
    RPCError,
    Session,
    SessionExpired,
    WireFailure,
    bearer,
    bounded_json,
    encode,
    http_client,
    read_body,
)

QUEUE_SIZE = 64
TOOL_SECONDS = 60
CONTROL_SECONDS = 10
COORDINATOR = "mcp/coordinator"
NAMESPACE = "mcp/journal-namespace"
SENT = {"dispatch_intent", "uncertain"}


class KnownUnsent(ValueError):
    def __init__(self, code, state="failed"):
        self.code, self.state = code, state
        super().__init__(code)


@dataclass(frozen=True)
class WriteAdapter:
    program: ProgramRef
    verify_completion: object
    verify_evidence: object = None


def schema_validator(schema):
    """Check the declared draft and resolve only acyclic same-document pointers."""
    if schema.get("type") != "object":
        raise ValueError("MCP tool schemas require an object root")
    bounded_json(canonical(schema))
    visited = set()
    active = set()

    def walk(value):
        if isinstance(value, dict):
            identity = id(value)
            if identity in active:
                raise ValueError("Recursive MCP schema reference")
            if identity in visited:
                return
            active.add(identity)
            if "$id" in value or "$dynamicRef" in value or "$recursiveRef" in value:
                raise ValueError("MCP schema IDs and dynamic references are unsupported")
            if "$schema" in value and value["$schema"] not in {
                "https://json-schema.org/draft/2020-12/schema",
                "https://json-schema.org/draft/2020-12/schema#",
            }:
                raise ValueError("Unsupported MCP schema dialect")
            if "$ref" in value:
                ref = value["$ref"]
                if not isinstance(ref, str) or not ref.startswith("#/") or "%" in ref:
                    raise ValueError("MCP schema references require local JSON pointers")
                target = schema
                try:
                    for part in ref[2:].split("/"):
                        segment = part.replace("~1", "/").replace("~0", "~")
                        target = target[int(segment)] if isinstance(target, list) else target[segment]
                except (KeyError, IndexError, TypeError, ValueError) as exc:
                    raise ValueError("Invalid MCP schema pointer") from exc
                walk(target)
            for child in value.values():
                walk(child)
            active.remove(identity)
            visited.add(identity)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(schema)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, registry=Registry())


def pool_key(pool):
    return "mcp/pool/" + pool


def call_key(operation_id):
    return "mcp/call/" + operation_id


def conflict_key(principal):
    return "permit/mcp-external/" + digest(canonical(principal))[7:]


def seconds(cutoff):
    return max(0, (cutoff - now()).total_seconds())


class MCPBroker:
    validate_json = staticmethod(bounded_json)

    def __init__(self, runtime, uncertain_effect):
        self.runtime, self.records = runtime, runtime.records
        self.config = runtime.config.mcp.model_copy(deep=True)
        self.uncertain_effect = uncertain_effect
        self.adapters = {alias: WriteAdapter(*entry) for alias, entry in runtime._mcp_write_adapters.items()}
        self.verifiers = dict(runtime._mcp_control_verifiers)
        self.reconcilers = dict(runtime._mcp_reconcilers)
        self.profiles, self.outputs, self.sessions = {}, {}, {}
        self.live = {}
        self.draining = False

        for server, profile in self.config.servers.items():
            args = list(profile.argv)
            executable_digest = None
            if args:
                if not Path(args[0]).is_absolute():
                    raise ValueError("stdio MCP argv[0] must be an absolute executable path")
                executable = Path(args[0]).resolve(strict=True)
                if not executable.is_file() or not os.access(executable, os.X_OK):
                    raise ValueError("Configured MCP executable is unavailable")
                args[0] = str(executable)
                executable_digest = digest(executable.read_bytes())
            self.profiles[server] = (args, executable_digest,
                digest(canonical([profile.model_dump(mode="json"), args, executable_digest])))

        descriptors = {}
        for alias, tool in self.config.tools.items():
            if alias in runtime.capabilities.definitions:
                raise ValueError("MCP alias collides with a capability: " + alias)
            if tool.effect_class == "external_write" and alias not in self.adapters:
                raise ValueError("MCP external write requires a completion verifier: " + alias)
            validator = schema_validator(tool.input_schema)
            self.outputs[alias] = schema_validator(tool.output_schema) if tool.output_schema is not None else None
            if tool.idempotency_field and tool.idempotency_field not in tool.input_schema.get("properties", {}):
                raise ValueError("MCP idempotency field must be declared in the remote schema")
            descriptors[alias] = (tool, validator)
        if self.adapters.keys() - self.config.tools.keys() or self.reconcilers.keys() - self.config.tools.keys():
            raise ValueError("MCP adapter references an unknown alias")
        if self.verifiers.keys() - self.config.servers.keys():
            raise ValueError("MCP verifier references an unknown server")
        pinned = {"version": 1, "protocol": PROTOCOL_VERSION,
                  "catalog": digest(canonical(self.config)),
                  "profiles": {server: data[2] for server, data in self.profiles.items()},
                  "writes": {alias: adapter.program.model_dump(mode="json") for alias, adapter in self.adapters.items()},
                  "control_verifiers": {server: pin for server, (pin, _) in self.verifiers.items()},
                  "reconcilers": {alias: pin.model_dump(mode="json") for alias, (pin, _) in self.reconcilers.items()}}
        self.records.put_once("runtime/mcp", pinned)
        self._open_namespace()
        for profile in self.config.servers.values():
            for target in (profile, profile.status):
                if target and not self.records.get(pool_key(target.pool)):
                    key = pool_key(target.pool)
                    self.records.compare_and_publish({key: 0}, {key: {"capacity": target.capacity,
                        "next_ticket": 0, "queue": [], "holds": {}}})
        for alias, (tool, validator) in descriptors.items():
            def validate(value, *, schema=validator):
                if not schema.is_valid(value):
                    raise ValueError("Arguments do not match the pinned MCP input schema")
            runtime.register_capability(alias, None, effect_class=tool.effect_class, description=tool.description,
                                        schema=tool.input_schema, validate=validate)
        self._restore()

    def _open_namespace(self):
        existing = self.records.get(NAMESPACE)
        if not existing:
            if self.records.scan("mcp/call/") or self.records.scan("mcp/control/"):
                raise RuntimeError("MCP effects exist without a journal namespace")
            self.records.put_once(NAMESPACE, {"uuid": str(uuid.uuid4())})
        self.namespace = self.records.get(NAMESPACE)[1]["uuid"]
        revision, old = self.records.get(COORDINATOR) or (0, {"generation": 0})
        self.generation = old["generation"] + 1
        self.records.compare_and_publish({COORDINATOR: revision}, {COORDINATOR: {"generation": self.generation}})

    def _fence(self):
        revision, saved = self.records.get(COORDINATOR)
        if saved["generation"] != self.generation:
            raise RuntimeError("Stale MCP coordinator")
        return {COORDINATOR: revision}

    def _restore(self):
        for key, _, row in self.records.scan("mcp/control/"):
            if row["state"] == "prepared":
                self._control_terminal(key, "interrupted_between_stages")
            elif row["state"] == "dispatch_intent":
                self._update_row(key, state="uncertain")
        for _, _, row in self.records.scan("mcp/call/"):
            if row["state"] == "dispatch_intent":
                request = self._request(row["operation_id"])
                self._finish(request, "uncertain", "unknown", self._unknown_effect(request), "reply_unresolved")
            if row["state"] == "queued" and row.get("discovery") in self.control_holds():
                request = self._request(row["operation_id"])
                self._finish(request, "failed", "not_started", "none", "discovery_unresolved")
        self._sweep_queued()

    def _sweep_queued(self, pool=None):
        for _, _, row in self.records.scan("mcp/call/"):
            if row["state"] != "queued" or (pool is not None and row["pool"] != pool):
                continue
            if self._cancelled(row["operation_id"], row["process_id"]):
                self._finish(self._request(row["operation_id"]), "cancelled", "not_started", "none", "cancelled")
            elif row["queue_full"] or not seconds(datetime.fromisoformat(row["cutoff"])):
                code = "queue_full" if row["queue_full"] else "deadline"
                self._finish(self._request(row["operation_id"]), "failed", "not_started", "none", code)

    def has(self, alias):
        return alias in self.config.tools

    def can_send(self, alias, grant, label):
        tool = self.config.tools[alias]
        server = self.config.servers[tool.server]
        return (grant is not None and grant.server == tool.server and grant.principal == server.principal
                and CLASSIFICATION_RANK[label] <= min(CLASSIFICATION_RANK[grant.max_classification],
                                                      CLASSIFICATION_RANK[tool.max_classification]))

    def _request(self, operation_id):
        return OperationRequest.model_validate(self.records.get("effect/" + operation_id)[1]["request"])

    def prepare(self, request, key, effect):
        name = request.payload.capability_id
        tool = self.config.tools[name]
        profile = self.config.servers[tool.server]
        binding = self.runtime.tool_service.request_binding(request)
        if not binding or request.causal_parent_ref:
            raise ValueError("Outbound MCP requires a bound top-level tool step")
        mkey, pkey = call_key(request.operation_id), pool_key(profile.pool)
        self._sweep_queued(profile.pool)
        version, pool = self.records.get(pkey)
        queue_full = len(pool["queue"]) >= QUEUE_SIZE
        cutoff = min(request.deadline, now() + timedelta(seconds=TOOL_SECONDS))
        external_key = None
        if tool.effect_class == "external_write":
            scope = request.scope
            external_key = digest(canonical([
                "mcp-write/1", self.namespace, scope.tenant_id, scope.project_id, scope.run_id, binding["invocation"],
                scope.process_id, request.logical_step_id, profile.principal, name,
            ]))[7:]
        row = {
            "state": "queued", "operation_id": request.operation_id, "process_id": request.scope.process_id,
            "invocation": binding["invocation"], "alias": name, "server": tool.server, "principal": profile.principal,
            "pool": profile.pool, "ticket": pool["next_ticket"] + 1, "intent_fingerprint": request.intent_digest,
            "profile_digest": self.profiles[tool.server][2], "cutoff": cutoff.isoformat(),
            "enqueued_at": now().isoformat(), "deadline": request.deadline.isoformat(),
            "account": request.budget_account_ref, "owner_generation": request.owner_generation,
            "resource_account": self.runtime.account(request.scope.process_id),
            "external_write_key": external_key, "queue_full": queue_full, "delivery": "pending",
        }
        pool["next_ticket"] = row["ticket"]
        if not queue_full:
            pool["queue"].append(mkey)
        self.runtime.prepare_effect(request, key, effect,
            expected={**self._fence(), mkey: 0, pkey: version}, updates={mkey: row, pkey: pool})

    def _control(self, process_id):
        key = "process-control/" + process_id
        version, body = self.records.get(key) or (0, {})
        return {key: version}, body

    def _cancelled(self, operation_id, process_id):
        return (self.records.get("mcp/cancel/" + operation_id)
                or self._control(process_id)[1].get("cancel_requested"))

    def _admission_versions(self, row):
        pid, op = row["process_id"], row["operation_id"]
        process, parked, cancel = "process/" + pid, "process-parked/" + pid, "mcp/cancel/" + op
        saved = self.records.get(process)
        control_versions, control = self._control(pid)
        if (not saved or saved[1]["owner_generation"] != row["owner_generation"]
                or saved[1]["state"] in {"paused", "completed", "failed", "cancelled"}
                or row["alias"] not in saved[1]["capabilities"] or self.records.get(parked)
                or self.records.get(cancel) or control.get("cancel_requested")
                or control.get("mcp_eligible", True) is False
                or not seconds(datetime.fromisoformat(row["cutoff"]))):
            return None
        expected = {process: saved[0], parked: 0, cancel: 0, **control_versions}
        if row["external_write_key"]:
            key = conflict_key(row["principal"])
            permit = self.records.get(key)
            if permit and permit[1].get("process_id"):
                return None
            expected[key] = permit[0] if permit else 0
        return expected

    def _head(self, pool):
        for key in pool["queue"]:
            saved = self.records.get(key)
            if saved is None:
                raise RuntimeError("MCP queue is missing its durable operation")
            if self._admission_versions(saved[1]) is not None:
                return key
        return None

    def _session(self, request, binding):
        tool = self.config.tools[request.payload.capability_id]
        profile = self.config.servers[tool.server]
        args, executable_digest, profile_digest = self.profiles[tool.server]
        authority = {k: binding[k] for k in ("egress", "classification")}
        authority["capabilities"] = sorted(
            self.records.get("process/" + request.scope.process_id)[1]["capabilities"])
        owner = digest(canonical([self.namespace, binding["invocation"], tool.server, profile_digest,
                                  profile.principal, digest(canonical(authority))]))[7:]
        return owner, self.sessions.get(owner)

    def _new_session(self, owner, server, invocation):
        profile = self.config.servers[server]
        args, executable_digest, _ = self.profiles[server]
        generation = uuid.uuid4().hex
        self.records.put_once("mcp/session/" + generation, {"owner": owner, "invocation": invocation,
            "server": server, "coordinator_generation": self.generation})
        value = Session(profile, argv=args, executable_digest=executable_digest, generation=generation)
        value.next_id = 0
        self.sessions[owner] = value
        return value

    @staticmethod
    def _wire_id(session):
        session.next_id += 1
        return session.next_id

    async def dispatch(self, request):
        op = request.operation_id
        key = call_key(op)
        deadline = datetime.fromisoformat(self.records.get(key)[1]["cutoff"])
        expired_session = False
        self.runtime._effect_status(request, True)
        try:
            while True:
                self.records.changed.clear()
                revision, row = self.records.get(key)
                if row["state"] != "queued":
                    return self._result(op)
                if self.draining or self._cancelled(op, row["process_id"]):
                    raise KnownUnsent("cancelled", "cancelled")
                process = self.records.get("process/" + row["process_id"])[1]
                if (process["owner_generation"] != row["owner_generation"]
                        or process["state"] in {"completed", "failed", "cancelled", "paused"}):
                    raise KnownUnsent("process_fenced", "denied")
                if row["queue_full"]:
                    raise KnownUnsent("queue_full")
                if not seconds(deadline):
                    raise KnownUnsent("deadline")
                if self.control_holds() or self.runtime.uncertain():
                    raise KnownUnsent("reconciliation_required", "denied")
                tool, profile = self.config.tools[row["alias"]], self.config.servers[row["server"]]
                host_arguments = {tool.idempotency_field: row["external_write_key"]} if row["external_write_key"] else None
                _, arguments = await self.runtime._authorize_capability(request, host_arguments=host_arguments)
                binding = self.runtime.tool_service.request_binding(request)
                egress = binding["egress"].get(row["alias"])
                label = request.payload.arguments.classification
                if (label != binding["classification"] or request.payload.arguments.scope != request.scope
                        or not self.can_send(row["alias"], ToolEgress.model_validate(egress) if egress else None, label)):
                    raise KnownUnsent("egress_denied", "denied")
                if row["external_write_key"]:
                    adapter = self.adapters[row["alias"]]
                    if adapter.program.model_dump(mode="json") != self.runtime.tool_service.spec(row["process_id"])["program"]:
                        raise KnownUnsent("write_adapter_program_mismatch", "denied")
                    if len(canonical(arguments)) > ARGUMENT_BYTES:
                        raise KnownUnsent("argument_limit", "denied")
                pv, pool = self.records.get(pool_key(row["pool"]))
                owner, session = self._session(request, binding)
                if (len(pool["holds"]) < profile.capacity and self._head(pool) == key
                        and (session is None or not session.lock.locked())):
                    if session is None or session.failed:
                        if session:
                            await self._retire(owner, session)
                            continue
                        session = self._new_session(owner, row["server"], row["invocation"])
                    async with session.lock:
                        if session.catalog is None:
                            control = self._claim_control(row, "discovery", deadline, session=session, call=(key, revision))
                            if control is None:
                                continue
                            try:
                                await asyncio.wait_for(self._discover(control, session, row["server"]),
                                                       seconds(datetime.fromisoformat(self.records.get(control)[1]["cutoff"])))
                            except SessionExpired:
                                self._control_terminal(control, "expired_session")
                                await self._retire(owner, session)
                                if expired_session:
                                    raise KnownUnsent("session_expired")
                                expired_session = True
                            except (KnownUnsent, asyncio.CancelledError):
                                self._control_interrupted(control)
                                raise
                            except Exception:
                                self._control_interrupted(control)
                                await self._retire(owner, session)
                                raise KnownUnsent("discovery_unresolved" if control in self.control_holds()
                                                  else "discovery_failed") from None
                            else:
                                self._control_terminal(control, "catalog_received")
                            continue
                        if row["alias"] not in session.catalog:
                            raise KnownUnsent("catalog_pin_mismatch", "denied")
                        wire_id = self._wire_id(session)
                        body = encode("tools/call", wire_id, name=tool.remote, arguments=arguments)
                        if not self._claim_tool(request, row, revision, pv, pool, session, wire_id, body):
                            continue
                        return await self._tool_reply(request, owner, session, wire_id, body, deadline)
                try:
                    await asyncio.wait_for(self.records.changed.wait(), min(seconds(deadline), 0.5))
                except asyncio.TimeoutError:
                    # Other record writers may change eligibility without
                    # signalling this process-local Event.
                    continue
        except (KnownUnsent, asyncio.TimeoutError, asyncio.CancelledError, ValueError) as exc:
            final = self.records.get(key)[1]
            if final["state"] in SENT:
                return self._finish(request, "uncertain", "unknown", self._unknown_effect(request), "reply_unresolved")
            if final["state"] != "queued":
                return self._result(op)
            if not isinstance(exc, KnownUnsent):
                if isinstance(exc, asyncio.CancelledError):
                    exc = KnownUnsent("cancelled", "cancelled")
                elif isinstance(exc, asyncio.TimeoutError):
                    exc = KnownUnsent("deadline")
                else:
                    exc = KnownUnsent("capability_denied", "denied")
            return self._finish(request, exc.state, "not_started", "none", exc.code)

    def _claim_tool(self, request, row, revision, pv, pool, session, wire_id, body):
        key, pkey = call_key(request.operation_id), pool_key(row["pool"])
        ev, effect = self.records.get("effect/" + request.operation_id)
        guard = self._admission_versions(row)
        if guard is None:
            return False
        expected = {**self._fence(), **guard, key: revision, pkey: pv, "effect/" + request.operation_id: ev}
        pool["queue"].remove(key)
        pool["holds"][key] = "tool"
        updates = {pkey: pool, key: {**row, "state": "dispatch_intent", "sent_at": now().isoformat(),
                    "coordinator_generation": self.generation, "session_generation": session.generation,
                    "catalog_digest": digest(canonical(sorted(session.catalog))),
                    "wire_id": wire_id, "outbound_fingerprint": digest(body)},
                   "effect/" + request.operation_id: {**effect, "state": "submitting"}}
        if row["external_write_key"]:
            permit = conflict_key(row["principal"])
            updates[permit] = {"process_id": row["process_id"], "operation_id": request.operation_id,
                               "permit": "mcp/" + request.operation_id, "resource": permit[7:]}
        try:
            self.records.compare_and_publish(expected, updates)
        except RecordConflict:
            return False
        return True

    def _claim_control(self, origin, kind, deadline, *, session=None, call=None, target=None, resume_ref=None):
        pool_id = target.pool if target else origin["pool"]
        pkey = pool_key(pool_id)
        pv, pool = self.records.get(pkey)
        admission = self._admission_versions(origin) if call else {}
        if len(pool["holds"]) >= pool["capacity"] or admission is None:
            return None
        seq_key = "mcp/control-sequence"
        revision, seq = self.records.get(seq_key) or (0, {"next": 1})
        key = f"mcp/control/{seq['next']:016d}"
        cutoff = min(deadline, now() + timedelta(seconds=CONTROL_SECONDS))
        row = {"state": "prepared", "kind": kind, "stage": "setup", "pool": pool_id,
               "server": origin["server"], "principal": target.principal if target else origin["principal"],
               "operation_id": origin.get("operation_id"), "process_id": origin.get("process_id"),
               "session_generation": session.generation if session else origin.get("session_generation"),
               "coordinator_generation": self.generation, "cutoff": cutoff.isoformat(),
               "profile_digest": self.profiles[origin["server"]][2],
               "original_owner": origin.get("owner_ref")}
        pool["holds"][key] = kind
        expected = {**self._fence(), **admission, pkey: pv, key: 0, seq_key: revision}
        updates = {pkey: pool, key: row, seq_key: {"next": seq["next"] + 1}}
        if resume_ref:
            expected[resume_ref] = 0
            updates[resume_ref] = {"control": key, "owner": origin["owner_ref"]}
        if call:
            call_ref, call_rev = call
            expected[call_ref] = call_rev
            updates[call_ref] = {**origin, "discovery": key}
        try:
            self.records.compare_and_publish(expected, updates)
        except RecordConflict:
            return None
        return key

    def _update_row(self, key, **values):
        revision, row = self.records.get(key)
        self.records.compare_and_publish({**self._fence(), key: revision}, {key: {**row, **values}})

    def _auxiliary(self, owner, body):
        revision, row = self.records.get(owner)
        if row["state"] != "dispatch_intent" or row["coordinator_generation"] != self.generation:
            raise WireFailure("MCP auxiliary message has no active dispatch owner")
        seq = row.get("auxiliary_count", 0) + 1
        if seq > 64:
            raise WireFailure("MCP auxiliary message limit")
        self.records.compare_and_publish({**self._fence(), owner: revision},
            {owner: {**row, "auxiliary_count": seq}},
            {f"mcp/aux/{owner}/{seq}": {"fingerprint": digest(body), "session": row["session_generation"]}})

    async def _control_exchange(self, key, session, method, **params):
        wire_id = None if method.startswith("notifications/") else self._wire_id(session)
        frame = encode(method, wire_id, **params)
        revision, row = self.records.get(key)
        seq = row.get("stage_sequence", 0) + 1
        intent = {"stage": method, "wire_id": wire_id, "outbound_fingerprint": digest(frame),
                  "stage_sequence": seq}
        self.records.compare_and_publish({**self._fence(), key: revision},
            {key: {**row, **intent, "state": "dispatch_intent"}},
            {f"mcp/stage/{key}/{seq}": intent})
        reply = await session.exchange(method, wire_id, frame, lambda body: self._auxiliary(key, body))
        # Even when the notification was written, only a matching list reply fences it.
        if wire_id is not None:
            self._update_row(key, state="prepared", matched_stage=method)
        return reply

    async def _discover(self, key, session, server):
        if not session.initialized:
            if session.child is None and session.client is None:
                await session.start()
            response = await self._control_exchange(key, session, "initialize")
            if isinstance(response, RPCError) or (response.protocolVersion != PROTOCOL_VERSION
                                                  or response.capabilities.tools is None):
                raise KnownUnsent("protocol_or_tools_unsupported", "denied")
            await self._control_exchange(key, session, "notifications/initialized")
            session.initialized = True
        change = session.catalog_revision
        remote, cursors = {}, set()
        cursor = None
        for _ in range(32):
            response = await self._control_exchange(key, session, "tools/list", **({"cursor": cursor} if cursor else {}))
            if isinstance(response, RPCError):
                raise KnownUnsent("catalog_unavailable")
            for descriptor in response.tools:
                if descriptor.name in remote or len(remote) == 1024:
                    raise KnownUnsent("invalid_catalog")
                remote[descriptor.name] = descriptor
            cursor = response.nextCursor
            if not cursor:
                break
            if cursor in cursors:
                raise KnownUnsent("catalog_cursor_cycle")
            cursors.add(cursor)
        else:
            raise KnownUnsent("catalog_page_limit")
        if session.catalog_revision != change:
            raise KnownUnsent("catalog_changed")
        session.catalog = {
            alias for alias, tool in self.config.tools.items()
            if tool.server == server and (descriptor := remote.get(tool.remote)) is not None
            and (not descriptor.execution or descriptor.execution.taskSupport != "required")
            and canonical(descriptor.inputSchema) == canonical(tool.input_schema)
            and canonical(descriptor.outputSchema) == canonical(tool.output_schema)
        }

    def control_holds(self, process_id=None):
        return [key for key, _, row in self.records.scan("mcp/control/")
                if row["state"] == "uncertain" and (process_id is None or row.get("process_id") == process_id)]

    def blocks_dispatch(self):
        return self.control_holds() or any(row["state"] == "uncertain" for _, _, row in self.records.scan("mcp/call/"))

    def _control_terminal(self, key, reason, *, evidence_digest=None):
        revision, row = self.records.get(key)
        pkey = pool_key(row["pool"])
        pv, pool = self.records.get(pkey)
        pool["holds"].pop(key, None)
        self.records.compare_and_publish({**self._fence(), key: revision, pkey: pv},
            {key: {**row, "state": "settled", "settlement": reason, "evidence_digest": evidence_digest}, pkey: pool})

    def _control_interrupted(self, key):
        row = self.records.get(key)[1]
        if row["state"] in SENT:
            self._update_row(key, state="uncertain")
        else:
            self._control_terminal(key, "no_exchange_in_flight")

    @staticmethod
    def _unknown_effect(request):
        return "unknown" if request.payload.effect_class == "external_write" else "none"

    async def _tool_reply(self, request, owner, session, wire_id, body, deadline):
        key = call_key(request.operation_id)
        self.live[request.operation_id] = (session, wire_id)
        try:
            response = await asyncio.wait_for(
                session.exchange("tools/call", wire_id, body, lambda data: self._auxiliary(key, data)), seconds(deadline))
        except SessionExpired:
            self._finish(request, "failed", "not_started", "none", "session_expired")
            await self._retire(owner, session)
            return self._result(request.operation_id)
        except (Exception, asyncio.CancelledError):
            result = self._finish(request, "uncertain", "unknown", self._unknown_effect(request), "reply_unresolved")
            await self._retire(owner, session)
            return result
        finally:
            self.live.pop(request.operation_id, None)
        write = request.payload.effect_class == "external_write"
        if isinstance(response, RPCError) or response.isError:
            return self._finish(request, "uncertain" if write else "failed", "confirmed_stopped",
                                self._unknown_effect(request), "remote_tool_error")
        try:
            if len(response.content) > 64 or any(block.type != "text" for block in response.content):
                raise ValueError("Unsupported MCP result contents")
            payload = {"text": [block.text for block in response.content], "structured": response.structuredContent}
            self._check_output(request.payload.capability_id, payload)
            remote_ref = None
            if write:
                remote_ref = self.adapters[request.payload.capability_id].verify_completion(
                    copy.deepcopy(self.records.get(key)[1]), copy.deepcopy(payload))
                if not isinstance(remote_ref, str) or not 1 <= len(remote_ref) <= 256:
                    raise ValueError("No contracted write completion evidence")
        except Exception:
            return self._finish(request, "uncertain" if write else "failed", "confirmed_stopped",
                                self._unknown_effect(request), "result_unverified")
        try:
            return self._finish(request, "succeeded", "confirmed_stopped", "known" if write else "none",
                                payload=payload, remote_ref=remote_ref)
        except (OSError, RuntimeError):
            row = self.records.get(key)[1]
            if row["state"] != "dispatch_intent":
                return self._result(request.operation_id)
            return self._finish(request, "failed", "confirmed_stopped", "known" if write else "none",
                                "result_storage_failed", remote_ref=remote_ref)

    def _check_output(self, alias, payload):
        if (set(payload) != {"text", "structured"} or not isinstance(payload["text"], list)
                or len(payload["text"]) > 64 or any(not isinstance(value, str) for value in payload["text"])
                or (payload["structured"] is not None and not isinstance(payload["structured"], dict))):
            raise ValueError("Invalid MCP output")
        bounded_json(canonical(payload))
        validator = self.outputs[alias]
        if validator is not None and not validator.is_valid(payload["structured"]):
            raise ValueError("MCP result differs from the pinned output schema")

    def _result(self, operation_id):
        return OperationResult.model_validate(self.records.get("effect/" + operation_id)[1]["result"])

    def _finish(self, request, state, termination, effects, code=None, *, payload=None,
                remote_ref=None, evidence_digest=None):
        op = request.operation_id
        key, ekey = call_key(op), "effect/" + op
        revision, row = self.records.get(key)
        e_revision, effect = self.records.get(ekey)
        pkey = pool_key(row["pool"])
        pv, pool = self.records.get(pkey)
        permit = conflict_key(row["principal"])
        expected = {**self._fence(), **self._control(row["process_id"])[0], key: revision, pkey: pv, ekey: e_revision}
        immutable, updates, outputs, usage = {}, {}, [], []
        extensions = {"mcp/remote": True}
        if evidence_digest:
            extensions["mcp/reconciliation"] = {"evidence_digest": evidence_digest}
        cancelled = self._cancelled(op, row["process_id"])
        if state != "uncertain" and cancelled:
            state, code = "cancelled", "cancelled"
        if payload is not None and state == "succeeded":
            classification = classification_max(request.payload.arguments.classification,
                self.config.tools[row["alias"]].result_classification)
            ref = self.runtime.artifacts.put(canonical(payload), request.scope, classification=classification)
            text = canonical(payload["structured"]).decode() if payload["structured"] is not None else "\n".join(payload["text"])
            obs, owned = self.runtime.tool_service.retain_observation(request, ref, text)
            immutable.update(owned)
            extensions["mcp/observation"] = obs.model_dump(mode="json")
            outputs = [obs.full_ref, obs.excerpt_ref]
        sent_at = row.get("sent_at")
        if sent_at:
            for metric, value, unit in (
                ("tool_attempts", 1, "attempt"),
                ("tool_elapsed", max(0, (now() - datetime.fromisoformat(sent_at)).total_seconds()), "seconds"),
                ("tool_result", len(canonical(payload)) if payload else 0, "bytes"),
            ):
                usage.append(UsageMeasure(metric=metric, unit=unit, value=value, provenance="measured",
                                          account_scope_ref=request.budget_account_ref))
        previous = effect.get("result")
        result = OperationResult(record_id="result/" + op, revision=previous["revision"] + 1 if previous else 1,
            scope=request.scope, created_at=now(), operation_id=op, logical_step_id=request.logical_step_id,
            state=state, output_refs=outputs, paired_call_id=None, binding_ref=row["server"], binding_generation=1,
            actual_backend=None, usage=usage, execution_termination=termination, effects=effects,
            started_at=datetime.fromisoformat(sent_at) if sent_at else None, finished_at=now(),
            error=ErrorDetail(code=code, message=code, retryable_after_reconciliation=False, retry_after_ms=None)
            if code else None, continuation_ref=None, extensions=extensions)
        if termination != "unknown":
            pool["holds"].pop(key, None)
        if key in pool["queue"]:
            pool["queue"].remove(key)
        permit_row = self.records.get(permit) if row["external_write_key"] else None
        if effects != "unknown" and permit_row and permit_row[1].get("operation_id") == op:
            expected[permit] = permit_row[0]
            updates[permit] = {**permit_row[1], "process_id": None, "operation_id": None}
        disposition = "fenced" if cancelled else "result_ready" if state != "uncertain" else "unresolved"
        result_body = result.model_dump(mode="json")
        updates.update({key: {**row, "state": state, "execution_termination": termination, "effects": effects,
                            "delivery": disposition, "receipt_ref": result.record_id,
                            "remote_ref": remote_ref or row.get("remote_ref")},
                        pkey: pool, ekey: {**effect, "state": state, "result": result_body}})
        immutable[f"mcp/receipt/{op}/{result.revision}"] = result_body
        self.records.compare_and_publish(expected, updates, immutable)
        self.runtime._effect_status(request, False)
        return result

    def _verifier(self, row):
        if row.get("kind"):
            return self.verifiers.get(row["server"], (None, None))[1]
        adapter = self.adapters.get(row["alias"])
        if adapter and adapter.verify_evidence:
            return adapter.verify_evidence
        pin, verify = self.reconcilers.get(row["alias"], (None, None))
        spec = self.runtime.tool_service.spec(row["process_id"])
        return verify if pin and pin.model_dump(mode="json") == spec["program"] else None

    def reconcile(self, owner_ref, evidence):
        """Import evidence through a pinned, trusted verifier under the coordinator lease."""
        if not owner_ref.startswith(("mcp/call/", "mcp/control/")):
            raise ValueError("Unknown MCP owner")
        saved = self.records.get(owner_ref)
        if not saved:
            raise ValueError("Unknown MCP owner")
        _, row = saved
        if row["state"] != "uncertain":
            return False
        verify = self._verifier(row)
        encoded = canonical(evidence)
        bounded_json(encoded)
        evidence_hash = digest(encoded)
        if not verify:
            raise ValueError("MCP owner has no installed evidence verifier")
        conclusion = verify({**row, "owner_ref": owner_ref}, copy.deepcopy(evidence))
        if row.get("kind"):
            if conclusion is not True:
                return False
            self._control_terminal(owner_ref, "verified_evidence", evidence_digest=evidence_hash)
            return True
        if conclusion is None:
            return False
        verdict = VerifiedToolEvidence.model_validate(conclusion)
        request = self._request(row["operation_id"])
        if verdict.result is not None:
            self._check_output(row["alias"], verdict.result)
            if verdict.effects == "unknown":
                raise ValueError("MCP result requires established effects")
        if verdict.effects == "unknown" and row.get("execution_termination") == "confirmed_stopped":
            return False
        state = "uncertain" if verdict.effects == "unknown" else "succeeded" if verdict.result is not None else "failed"
        self._finish(request, state, "confirmed_stopped", verdict.effects,
                     None if state == "succeeded" else "reconciled_" + state,
                     payload=verdict.result, remote_ref=verdict.remote_ref, evidence_digest=evidence_hash)
        return state != "uncertain"

    def unresolved(self):
        return [row for row in self.observations() if row["state"] == "uncertain"]

    async def resume(self, request_ref):
        """At most one admitted evidence request per explicit operator Resume."""
        saved = self.records.get(request_ref)[1]
        pid = saved.get("process_id")
        marker = "mcp/resume/" + digest(request_ref.encode())[7:]
        if not self.records.get(marker):
            for info in self.unresolved():
                if pid and info["process_id"] != pid:
                    continue
                origin = self.records.get(info["owner"])[1]
                if origin.get("kind") == "status":
                    continue
                profile = self.config.servers[origin["server"]]
                target = profile.status
                if not target or not self._verifier(origin):
                    continue
                try:
                    headers = bearer(target.bearer_env)
                except ValueError:
                    continue
                link = {**origin, "owner_ref": info["owner"]}
                control = self._claim_control(link, "status", now() + timedelta(seconds=CONTROL_SECONDS),
                                              target=target, resume_ref=marker)
                if control:
                    await self._status_probe(control, info["owner"], origin, target, headers)
                    break
        unresolved = self.unresolved()
        if unresolved:
            facts = ", ".join(f"{row['owner']} ({row['stage'] or 'tools/call'}, pool {row['pool']})"
                              for row in unresolved[:6])
            raise RuntimeError("MCP recovery unresolved for " + facts)

    async def _status_probe(self, control, owner_ref, origin, target, headers):
        correlation = {key: origin.get(key) for key in (
            "principal", "outbound_fingerprint", "session_generation", "wire_id",
            "remote_ref", "external_write_key", "stage", "stage_sequence",
        )}
        body = canonical({**correlation, "owner": owner_ref, "probe": control})
        async def post():
            async with http_client(**headers) as client:
                async with client.stream("POST", target.url, content=body,
                                         headers={"Content-Type": "application/json", "Accept-Encoding": "identity"}) as response:
                    if response.status_code != 200:
                        raise WireFailure("MCP status reply unavailable")
                    reply = bounded_json(await read_body(response))
                    if (not isinstance(reply, dict) or reply.get("probe") != control
                            or reply.get("owner") != owner_ref or "evidence" not in reply):
                        raise WireFailure("MCP status reply did not match its retained owner")
                    return reply["evidence"]
        self._update_row(control, state="dispatch_intent", stage="status", outbound_fingerprint=digest(body))
        try:
            cutoff = datetime.fromisoformat(self.records.get(control)[1]["cutoff"])
            evidence = await asyncio.wait_for(post(), seconds(cutoff))
        except (Exception, asyncio.CancelledError):
            self._control_interrupted(control)
            return
        self._control_terminal(control, "matched_status_reply")
        try:
            self.reconcile(owner_ref, evidence)
        except Exception:
            pass  # An invalid provider proof grants no original settlement.

    async def await_delivery(self, operation_id, process_id, deadline):
        if not self.records.get(call_key(operation_id)):
            return True
        while True:
            self.records.changed.clear()
            if self._cancelled(operation_id, process_id):
                return True  # The caller projects a fenced, content-free result.
            if self._control(process_id)[1].get("mcp_eligible", True):
                return True
            try:
                await asyncio.wait_for(self.records.changed.wait(), seconds(deadline))
            except asyncio.TimeoutError:
                return False

    async def request_cancel(self, op):
        active = self.live.get(op)
        if not active:
            return
        session, wire_id = active
        key = call_key(op)

        async def send():
            row = self.records.get(key)[1]
            if row.get("cancel_sent") or row["state"] != "dispatch_intent":
                return
            frame = encode("notifications/cancelled", requestId=wire_id)
            if session.child is not None:
                self._auxiliary(key, frame)
                self._update_row(key, cancel_sent=True)
                await session.auxiliary(frame)
                return
            # An HTTP cancellation has its own exchange. A full pool still
            # fences result delivery via the caller's cancellation record.
            cutoff = min(datetime.fromisoformat(row["cutoff"]), now() + timedelta(seconds=1))
            if not seconds(cutoff):
                return
            control = self._claim_control({**row, "owner_ref": key}, "cancel", cutoff, session=session)
            if control is None:
                return
            self._update_row(key, cancel_sent=True)
            self._update_row(control, state="dispatch_intent", stage="notifications/cancelled",
                             wire_id=wire_id, outbound_fingerprint=digest(frame))
            try:
                await session.auxiliary(frame)
            except (Exception, asyncio.CancelledError):
                self._control_interrupted(control)
            else:
                self._control_terminal(control, "cancel_notification_acknowledged")

        try:
            await asyncio.wait_for(send(), 1)
        except Exception:
            pass

    async def _retire(self, owner, session):
        if self.sessions.get(owner) is session:
            self.sessions.pop(owner)
        await session.close()

    def observations(self, process_id=None):
        reservations = {}
        for _, _, row in self.records.scan("reservation/"):
            if row.get("state") == "held":
                pid = row.get("process_id")
                reservations[pid] = reservations.get(pid, 0) + row.get("tokens", 0)
        rows = []
        for prefix in ("mcp/call/", "mcp/control/"):
            for key, revision, row in self.records.scan(prefix):
                if process_id is not None and row.get("process_id") != process_id:
                    continue
                state = row["state"]
                if state == "settled":
                    continue
                pool = self.records.get(pool_key(row["pool"]))[1]
                pid = row.get("process_id")
                residency = self.records.get("process-residency/" + pid) if pid else None
                permit = self.records.get(conflict_key(row["principal"])) if row.get("external_write_key") else None
                rows.append({"owner": key, "revision": revision, "process_id": row.get("process_id"),
                             "pool": row["pool"], "state": state, "stage": row.get("stage"),
                             "endpoint_held": key in pool["holds"], "delivery": row.get("delivery"),
                             "resident": bool(residency and residency[1]["state"] == "resident"),
                             "inference_reserved_tokens": reservations.get(pid, 0),
                             "conflict_held": bool(permit and permit[1].get("operation_id") == row["operation_id"]),
                             "wait_reason": {"queued": "mcp_queue", "dispatch_intent": "mcp_reply",
                                             "uncertain": "mcp_reconcile"}.get(state, "result_ready"),
                             "eligible": self._control(row["process_id"])[1].get("mcp_eligible", True)
                             if pid else None, "suspension_supported": False,
                             "preemption_acknowledgement": "unsupported"})
        return rows

    async def drain(self):
        cutoff = now() + timedelta(seconds=CONTROL_SECONDS)
        self.draining = True
        self.records.changed.set()
        tasks = [task for op, task in self.runtime.inflight.items() if self.records.get(call_key(op)) and not task.done()]
        if tasks:
            _, pending = await asyncio.wait(tasks, timeout=seconds(cutoff))
            for task in pending:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        await self.close_invocation(cutoff=cutoff)

    async def close_invocation(self, invocation=None, *, cutoff=None):
        cutoff = cutoff or now() + timedelta(seconds=CONTROL_SECONDS)
        for owner, session in list(self.sessions.items()):
            record = self.records.get("mcp/session/" + session.generation)[1]
            if invocation is not None and record["invocation"] != invocation:
                continue
            if session.lock.locked():
                continue
            async with session.lock:
                try:
                    if session.http_id and not session.failed and seconds(cutoff):
                        await self._close_http(record["server"], session, cutoff)
                finally:
                    await self._retire(owner, session)

    async def _close_http(self, server, session, cutoff):
        profile = self.config.servers[server]
        control = self._claim_control({"server": server, "pool": profile.pool, "principal": profile.principal},
                                      "cleanup", cutoff, session=session)
        if control is None:
            return
        self._update_row(control, state="dispatch_intent", stage="delete_session",
                         outbound_fingerprint=digest(canonical(["DELETE", session.generation])))
        try:
            await asyncio.wait_for(session.delete(), seconds(cutoff))
        except asyncio.CancelledError:
            self._control_interrupted(control)
            raise
        except Exception:
            self._control_interrupted(control)
        else:
            self._control_terminal(control, "session_cleanup_completed")
