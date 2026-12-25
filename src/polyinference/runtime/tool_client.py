"""Process-bound tool SDK, built-in projection and labelled observations."""

from __future__ import annotations

import asyncio
import base64
import json
from datetime import datetime, timedelta
from typing import Annotated

from pydantic import Field, JsonValue, TypeAdapter

from ..contracts import ArtifactRef, Feature, Identifier, OperationRequest, OperationResult, Wire
from ..mcp_contracts import (
    ARGUMENT_BYTES,
    CHUNK_BYTES,
    EXCERPT_BYTES,
    MCP_FEATURE,
    RESERVED_TOOLS,
    Classification,
    ObservationRef,
    ToolEgress,
    ToolObservation,
    classification_max,
    excerpt,
)
from ..primitives import canonical, digest, now, operation_fingerprint
from .mcp_deadline import MCPDeadline

DICT = TypeAdapter(dict[str, JsonValue])
EGRESS = TypeAdapter(dict[str, ToolEgress])
LABEL = TypeAdapter(Classification)
ID = TypeAdapter(Identifier)


class ArtifactPut(Wire):
    data: Annotated[str, Field(max_length=4 * ((CHUNK_BYTES + 2) // 3))]


class ArtifactRead(Wire):
    ref: ArtifactRef
    offset: Annotated[int, Field(ge=0)] = 0
    length: Annotated[int, Field(ge=1, le=CHUNK_BYTES)] = CHUNK_BYTES


ARTIFACT_TOOLS = {"artifacts.put", "artifacts.read"}


def artifact_key(ref):
    return "mcp/artifact/" + digest(canonical(ref))[7:]


def step_key(invocation, process, step):
    return "mcp/step/" + digest(canonical([invocation, process, step]))[7:]


def _discard_disabled_commands(config, capabilities):
    if config.shell_execution == "disabled":
        capabilities.discard("shell.run")
    if config.check_execution == "disabled":
        capabilities.discard("checks.run")


def capabilities_for(runtime, process, workspace_id):
    granted = set(process["capabilities"])
    available = granted.intersection(runtime.capabilities.definitions)
    available.difference_update(RESERVED_TOOLS - ARTIFACT_TOOLS)
    workspace_tools = {name for name in available if runtime.capabilities.get(name).workspace}
    if workspace_id:
        manifest = runtime.workspaces.current(workspace_id)
        grant = runtime.workspaces.grant(workspace_id)
        if manifest.process_id == grant.process_id == process["process_id"]:
            workspace_tools.difference_update(grant.capabilities)
    available.difference_update(workspace_tools)
    _discard_disabled_commands(runtime.config, available)
    return available


class ToolService:
    def __init__(self, runtime):
        self.runtime = runtime
        self._observed: dict[str, Classification] = {}
        self._legacy_observations: dict[str, ObservationRef] = {}
        self._legacy_grants: dict[str, str] = {}
        self._legacy_refs: dict[str, ArtifactRef] = {}
        runtime.register_capability("artifacts.put", self.put, input_type=ArtifactPut, effect_class="private_write")
        runtime.register_capability("artifacts.read", self.read, input_type=ArtifactRead)

    def effective_label(self, process_id, label):
        # Plain arguments can contain copies of earlier results or process inputs.
        label = classification_max(label, self._observed.get(process_id, "public"))
        if self._legacy_refs:
            inputs = (self._classified_ref(ArtifactRef.model_validate(ref))
                      for ref in self.spec(process_id)["input_refs"])
            label = classification_max(label, *(ref.classification for ref in inputs))
        if label == "public" and self._has_workspace_access(process_id):
            return "project"
        return label

    def _has_workspace_access(self, process_id):
        records = self.runtime.records
        process = records.get("process/" + process_id)[1]
        capabilities = self.runtime.capabilities.definitions
        workspace_tools = {name for name in process["capabilities"]
                           if name in capabilities and capabilities[name].workspace}
        _discard_disabled_commands(self.runtime.config, workspace_tools)
        return bool(workspace_tools) and any(
            grant["process_id"] == process_id and workspace_tools.intersection(grant["capabilities"])
            for _, _, grant in records.scan("workspace-grant/")
        )

    def local_result_label(self, request, arguments):
        payload = request.payload
        label = self.effective_label(request.scope.process_id, payload.arguments.classification)
        if payload.workspace_id:
            label = classification_max(label, "project")
        if payload.capability_id == "artifacts.read":
            ref = self.authorized_ref(request.scope, ArtifactRef.model_validate(arguments["ref"]))
            label = classification_max(label, ref.classification)
        return label

    def index_effect(self, effect):
        """Rebuild the same process floor on open as on successful publication."""
        result = effect.get("result")
        if not result or result["state"] != "succeeded":
            return
        request = effect["request"]
        payload = request["payload"]
        if payload["kind"] != "capability_call":
            return
        raw = result.get("extensions", {}).get("mcp/observation")
        if not payload.get("workspace_id") and not raw:
            return
        pid = request["scope"]["process_id"]
        label = payload["arguments"]["classification"]
        if raw:
            label = classification_max(label, raw["classification"])
        if payload.get("workspace_id"):
            label = classification_max(label, "project")
        self._observed[pid] = classification_max(label, self._observed.get(pid, "public"))
        if raw and raw["classification"] != label:
            # Present pre-#27 workspace receipts at their true floor. Preserve
            # the original receipt and grant only its exact, relabelled refs.
            old = ObservationRef.model_validate(raw)
            full = old.full_ref.model_copy(update={"classification": label})
            short = old.excerpt_ref.model_copy(update={"classification": label})
            self._legacy_observations[old.operation_id] = old.model_copy(update={
                "classification": label, "full_ref": full, "excerpt_ref": short,
            })
            for original, corrected in ((old.full_ref, full), (old.excerpt_ref, short)):
                original_key = artifact_key(original)
                self._legacy_grants[artifact_key(corrected)] = original_key
                self._legacy_refs[original_key] = corrected

    def projected_result(self, result):
        corrected = self._legacy_observations.get(result.operation_id)
        if not corrected:
            return result
        return result.model_copy(update={
            "output_refs": [corrected.full_ref, corrected.excerpt_ref],
            "extensions": {**result.extensions, "mcp/observation": corrected.model_dump(mode="json")},
        })

    def _classified_ref(self, ref):
        return self._legacy_refs.get(artifact_key(ref), ref)

    def authorized_ref(self, scope, ref):
        spec = self.spec(scope.process_id)
        if ref.model_dump(mode="json") in spec["input_refs"]:
            return self._classified_ref(ref)
        key = artifact_key(ref)
        records = self.runtime.records
        if ref.scope != scope or not (records.get(key) or records.get(self._legacy_grants.get(key, key))):
            raise ValueError("Artifact reference exceeds the bound process authority")
        return self._classified_ref(ref)

    def spec(self, process_id):
        process = self.runtime.records.get("process/" + process_id)
        if not process:
            raise ValueError("Unknown MCP caller process")
        return self.runtime.records.get(process[1]["spec_ref"])[1]

    def request_binding(self, request):
        invocation = request.extensions.get("mcp/invocation")
        if not invocation:
            return None
        record = self.runtime.records.get(step_key(invocation, request.scope.process_id, request.logical_step_id))
        if not record or record[1]["request"] != request.model_dump(mode="json"):
            raise ValueError("MCP call must use the bound tool client")
        binding = self.runtime.records.get("mcp/binding/" + request.scope.process_id)
        if not binding or binding[1]["invocation"] != invocation:
            raise ValueError("MCP invocation binding unavailable")
        saved = binding[1]
        return {**saved, "classification": self.effective_label(request.scope.process_id, saved["classification"])}

    async def put(self, request, arguments):
        self.request_binding(request) or self._require_client()
        data = base64.b64decode(arguments["data"], validate=True)
        if len(data) > min(CHUNK_BYTES, request.limits.max_output_bytes):
            raise ValueError("Artifact chunk exceeds the MCP byte limit")
        ref = self.runtime.artifacts.put(data, request.scope, "application/octet-stream",
                                        classification=self.local_result_label(request, arguments))
        self.runtime.records.put_once(artifact_key(ref), {"ref": ref.model_dump(mode="json")})
        return {"ref": ref.model_dump(mode="json")}

    async def read(self, request, arguments):
        self.request_binding(request) or self._require_client()
        ref = self.authorized_ref(request.scope, ArtifactRef.model_validate(arguments["ref"]))
        start = arguments.get("offset", 0)
        length = min(arguments.get("length", CHUNK_BYTES), request.limits.max_output_bytes)
        data = self.runtime.artifacts.read_chunk(ref, start, length)
        return {"data": base64.b64encode(data).decode(), "offset": start, "size_bytes": ref.size_bytes}

    @staticmethod
    def _require_client():
        raise ValueError("Artifact tool requires a bound MCP client")

    def retain_observation(self, request, full, representation):
        text = excerpt(representation)
        short = self.runtime.artifacts.put(text.encode(), request.scope, "text/plain",
                                           classification=full.classification)
        observation = ObservationRef(operation_id=request.operation_id, receipt_ref="result/" + request.operation_id,
                                     full_ref=full, excerpt_ref=short, classification=full.classification)
        return observation, {
            artifact_key(ref): {"ref": ref.model_dump(mode="json")} for ref in (full, short)
        }

    def resolve_observation(self, reference, invocation):
        value = ObservationRef.model_validate(reference)
        row = self.runtime.records.get("effect/" + value.operation_id)
        if not row or row[1]["request"]["extensions"].get("mcp/invocation") != invocation:
            raise ValueError("Tool observation is outside this invocation")
        result = row[1].get("result")
        cancel = self.runtime.mcp._cancelled(value.operation_id, row[1]["request"]["scope"]["process_id"])
        corrected = self._legacy_observations.get(value.operation_id)
        if (not result or result["state"] != "succeeded" or cancel
                or result["record_id"] != value.receipt_ref
                or (value != corrected and result["extensions"].get("mcp/observation") != value.model_dump(mode="json"))):
            raise ValueError("Tool observation differs from retained receipt or delivery is fenced")
        value = corrected or value
        self.runtime.artifacts.read(value.excerpt_ref)
        self.runtime.artifacts.read(value.full_ref)
        return value, ArtifactRef.model_validate(row[1]["request"]["payload"]["arguments"])

    def context_authority(self, request):
        """Verify MCP provenance again at the model boundary, including checkpoint replay."""
        spec = self.spec(request.scope.process_id)
        for part in request.payload.context.parts:
            if part.trust != "external_tool" or not part.source_ref.startswith("result/"):
                continue
            op = self.runtime.records.get("effect/" + part.source_ref[7:])
            if not op or not op[1]["request"]["extensions"].get("mcp/invocation"):
                if part.call_id and part.call_id == part.source_ref[7:]:
                    raise ValueError("MCP model input lacks its retained receipt")
                continue
            result = op[1].get("result") or {}
            ref, arguments = self.resolve_observation(
                result.get("extensions", {}).get("mcp/observation"),
                spec["extensions"].get("mcp/invocation"),
            )
            pair = next((candidate for candidate in request.payload.context.parts
                         if candidate.part_kind == "tool_call" and candidate.call_id == part.call_id), None)
            if (part.content != ref.excerpt_ref or part.call_id != ref.operation_id
                    or part.derived_from != [ref.full_ref.artifact_id]
                    or part.part_kind != "tool_result" or pair is None or pair.content != arguments
                    or part.content.model_dump(mode="json") not in spec["input_refs"]
                    or pair.content.model_dump(mode="json") not in spec["input_refs"]):
                raise ValueError("MCP tool context differs from the process input grant")


class BoundTools:
    def __init__(self, service, process_id, invocation_id, *, tool_egress, classification, workspace_id, deadline=None):
        self.service = service
        self.runtime = runtime = service.runtime
        self.process_id = ID.validate_python(process_id)
        self.invocation = ID.validate_python(invocation_id)
        spec = service.spec(process_id)
        self.scope = type(runtime.scope).model_validate(spec["scope"])
        if self.scope != runtime.scope.model_copy(update={"process_id": process_id}):
            raise ValueError("MCP process scope differs from the coordinator's scope")
        self.epoch = self._process()["owner_generation"]
        self.workspace_id = workspace_id if workspace_id is not None else spec.get("workspace_id")
        if self.workspace_id:
            if runtime.workspaces.current(self.workspace_id).process_id != process_id:
                raise ValueError("MCP client cannot bind another process's workspace")
        labels = [ref["classification"] for ref in spec["input_refs"]]
        self._binding_label = classification_max(LABEL.validate_python(classification), *labels)
        self.egress = EGRESS.validate_python(tool_egress or {})
        if self.egress.keys() - set(self._process()["capabilities"]):
            raise ValueError("MCP egress grant exceeds process capability grants")
        record = {"invocation": self.invocation, "scope": self.scope.model_dump(mode="json"),
                  "egress": {alias: grant.model_dump(mode="json") for alias, grant in self.egress.items()},
                  "classification": self._binding_label, "workspace_id": self.workspace_id}
        self.deadline = deadline
        if deadline is not None:
            if not isinstance(deadline, datetime) or deadline.utcoffset() is None:
                raise ValueError("An inherited tool deadline must include a timezone")
            record["deadline"] = deadline.isoformat()
        runtime.records.put_once("mcp/binding/" + process_id, record)

    @property
    def classification(self):
        return self.service.effective_label(self.process_id, self._binding_label)

    def _process(self):
        return self.runtime.records.get("process/" + self.process_id)[1]

    def _authorized(self):
        process = self._process()
        if process["owner_generation"] != self.epoch:
            raise ValueError("MCP client has been fenced")
        return process

    def _deadline(self, process):
        runtime = self.runtime
        deadline = datetime.fromisoformat(process["started_at"]) + timedelta(
            milliseconds=runtime.config.limits.max_wall_time_ms)
        inherited = runtime.process_deadline(self.process_id)
        return min(value for value in (deadline, inherited, self.deadline) if value is not None)

    async def list(self):
        names = capabilities_for(self.runtime, self._authorized(), self.workspace_id)
        remote = self.runtime.mcp.config.tools
        names.difference_update(name for name in remote if name in names and not
                                self.runtime.mcp.can_send(name, self.egress.get(name), self.classification))
        return self.runtime.capabilities.descriptors(sorted(names))

    def _lookup(self, step):
        self._authorized()
        step = ID.validate_python(step)
        return self.runtime.records.get(step_key(self.invocation, self.process_id, step))

    async def call(self, name, arguments, *, step):
        runtime = self.runtime
        step = ID.validate_python(step)
        name = ID.validate_python(name)
        arguments = DICT.validate_python(arguments, strict=True)
        raw = canonical(arguments)
        if len(raw) > ARGUMENT_BYTES:
            raise ValueError("MCP arguments exceed the byte limit")
        # Use the same bounded JSON decoder and finite-number rules as the wire.
        runtime.mcp.validate_json(raw)
        identity = step_key(self.invocation, self.process_id, step)
        op = identity.rsplit("/", 1)[1]
        identity_parts = [name, arguments]
        if name in runtime.mcp.adapter_pins:
            identity_parts.append(runtime.mcp.adapter_pins[name])
        intent = digest(canonical(identity_parts))
        retained = self._lookup(step)
        if retained is None:
            if name not in capabilities_for(runtime, self._authorized(), self.workspace_id):
                return self._unsent(op, "denied", "capability_denied")
            request = await self._request(name, arguments, step, op)
            retained = self._lookup(step)  # A concurrent caller may have finished workspace binding.
            if retained is None:
                runtime.records.put_once(identity, {"intent": intent, "request": request.model_dump(mode="json")})
                retained = runtime.records.get(identity)
        if retained[1]["intent"] != intent:
            raise ValueError("MCP step reused with changed intent")
        request = OperationRequest.model_validate(retained[1]["request"])
        waiter = runtime.processes.read_waiter
        watched = waiter and waiter.observe(request)
        cancelled = False
        try:
            result = await runtime.execute(request)
        except asyncio.CancelledError:
            cancelled = True
            raise
        except runtime.mcp.uncertain_effect:
            pending = await self.status(step)
            return pending if pending and pending.state == "uncertain" else self._unsent(op, "denied", "reconciliation_required")
        except ValueError:
            row = runtime.records.get("effect/" + op)
            if row:
                raise
            return self._unsent(op, "denied", "process_denied")
        finally:
            if watched:
                await waiter.rejoin(request, cancelled=cancelled)
        if not await runtime.mcp.await_delivery(op, self.process_id, request.deadline):
            return self._undelivered(result, request, "delivery_deferred")
        self._authorized()
        return self._project(request, result)

    async def _request(self, name, arguments, step, operation_id):
        from ..contracts import CapabilityCall

        rt, process = self.runtime, self._authorized()
        cap = rt.capabilities.get(name)
        workspace_id = self.workspace_id if cap.workspace else None
        expected = None
        label = self.classification
        if workspace_id:
            if "generation" in arguments:
                raise ValueError("Tool workspace generation is host metadata")
            manifest = rt.workspaces.current(workspace_id)
            arguments = {**arguments, "generation": manifest.generation}
            if cap.effect_class != "read":
                expected = await rt.workspaces.revision(workspace_id)
        if name == "artifacts.read":
            ref = self.service.authorized_ref(self.scope, ArtifactRef.model_validate(arguments.get("ref")))
            label = classification_max(label, ref.classification)
        payload = CapabilityCall(capability_id=name, schema_digest=cap.schema_digest,
                                 arguments=rt.artifacts.put(canonical(arguments), self.scope, classification=label),
                                 model_call_id=None, workspace_id=workspace_id, expected_code=expected,
                                 effect_class=cap.effect_class, reconciliation_strategy_ref="journal/1")
        spec = self.service.spec(self.process_id)
        request = OperationRequest(
            record_id="request/" + operation_id, revision=1, scope=self.scope, created_at=now(),
            required_features=[Feature(feature_id=MCP_FEATURE, version="1")],
            operation_id=operation_id, logical_step_id=step, intent_digest=digest(b"pending"),
            causal_parent_ref=None, trace_id=rt.run_id, grant_ref=spec["grant_ref"],
            owner_generation=self.epoch, expected_process_revision=1, expected_binding_generation=1,
            schedule_ref=spec["schedule"]["distribution"]["policy_id"], budget_account_ref=spec["budget_account_ref"],
            deadline=self._deadline(process), limits=rt.config.limits, resources=[], conflict_keys=[],
            safe_boundary="settled_operation", replay_policy="deduplicated", payload=payload,
            extensions={"mcp/invocation": self.invocation, **(
                {"mcp/read_adapter": rt.mcp.adapter_pins[name]} if name in rt.mcp.adapter_pins else {})},
        )
        return request.model_copy(update={"intent_digest": operation_fingerprint(request)})

    def _project(self, request, result):
        result = self.service.projected_result(result)
        cancelled = self.runtime.mcp._cancelled(request.operation_id, self.process_id)
        label = request.payload.arguments.classification
        if cancelled and result.state != "uncertain":
            return self._undelivered(result, request, "cancelled")
        _, control = self.runtime.mcp._control(self.process_id)
        if control.get("mcp_eligible") is False and result.state == "succeeded":
            return self._undelivered(result, request, "delivery_deferred")
        raw = result.extensions.get("mcp/observation")
        if result.state != "succeeded" or not raw:
            return ToolObservation.from_result(result, label)
        observation = ObservationRef.model_validate(raw)
        reply = json.loads(self.runtime.artifacts.read(observation.full_ref))
        short = self.runtime.artifacts.read(observation.excerpt_ref).decode()
        if result.extensions.get("mcp/remote"):
            structured = reply.get("structured")
            text = reply.get("text", [])
        else:
            structured, text = reply, [reply] if isinstance(reply, str) else []
        if (structured is not None and request.payload.capability_id != "artifacts.read"
                and len(canonical(structured)) > EXCERPT_BYTES):
            structured = None
        if sum(len(value.encode()) for value in text) + max(0, len(text) - 1) > EXCERPT_BYTES:
            text = [excerpt("\n".join(text))]
        if structured is None and not text:
            text = [short]
        return ToolObservation.from_result(result, observation.classification, structured=structured,
                                           text=text, observation=observation)

    def _undelivered(self, result, request, code):
        view = ToolObservation.from_result(result, request.payload.arguments.classification)
        return view.model_copy(update={"state": "cancelled" if code == "cancelled" else result.state,
                                       "error_code": code, "artifact_refs": []})

    def _unsent(self, op, state, code):
        return ToolObservation(operation_id=op, state=state, execution_termination="not_started",
                               effects="none", classification=self.classification, error_code=code)

    async def status(self, step):
        retained = self._lookup(step)
        if not retained:
            return None
        request = OperationRequest.model_validate(retained[1]["request"])
        op = request.operation_id
        row = self.runtime.records.get("effect/" + op)
        if row and row[1].get("result"):
            return self._project(request, OperationResult.model_validate(row[1]["result"]))
        state = row[1]["state"] if row else "prepared"
        return ToolObservation(operation_id=op, state=state, effects="none" if state == "prepared" else "unknown",
                               classification=request.payload.arguments.classification,
                               execution_termination={"prepared": "not_started", "uncertain": "unknown"}.get(state, "active"))

    async def wait(self, step):
        changed = self.runtime.records.changed
        deadline = MCPDeadline.start(self._deadline(self._authorized()))
        while True:
            changed.clear()
            result = await self.status(step)
            if result is None or (result.state not in {"prepared", "active", "submitting"}
                                  and result.error_code != "delivery_deferred"):
                return result
            exchange = self.runtime.records.get("mcp/call/" + result.operation_id)
            budget = MCPDeadline.load(exchange[1]) if exchange and result.error_code != "delivery_deferred" else deadline
            try:
                await budget.wait(changed.wait())
            except asyncio.TimeoutError:
                return await self.status(step)

    async def cancel(self, step):
        result = await self.status(step)
        if result and (result.state in {"prepared", "submitting", "active", "uncertain"}
                       or result.error_code == "delivery_deferred"):
            ref = "mcp/cancel/" + result.operation_id
            if not self.runtime.records.get(ref):
                self.runtime.records.put_once(ref, {"process_id": self.process_id, "request": result.operation_id})
            await self.runtime.mcp.request_cancel(result.operation_id)
        return await self.status(step)


class InProcessTools:
    """The local tools/list and tools/call surface with host-supplied step keys."""

    def __init__(self, client):
        self.client = client

    async def list_tools(self):
        descriptors = [{"name": item["name"], "description": item["description"], "inputSchema": item["input_schema"]}
                       for item in await self.client.list()]
        descriptors.extend({
            "name": name, "description": "Inspect or control a retained operation in this process.",
            "inputSchema": {"type": "object", "properties": {"step": {"type": "string"}},
                            "required": ["step"], "additionalProperties": False},
        } for name in ("operations.status", "operations.wait", "operations.cancel"))
        return {"tools": descriptors}

    async def call_tool(self, name, arguments, *, step):
        if name in {"operations.status", "operations.wait", "operations.cancel"}:
            if not isinstance(arguments, dict) or set(arguments) != {"step"}:
                raise ValueError("Operation control requires a target step")
            method = getattr(self.client, name.split(".")[1])
            result = await method(arguments["step"])
        else:
            result = await self.client.call(name, arguments, step=step)
        value = result.model_dump(mode="json") if result else {"state": "not_found"}
        return {"content": [{"type": "text", "text": canonical(value).decode()}],
                "structuredContent": value, "isError": result is None or result.error_code is not None}
