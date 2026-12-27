"""Adapt the four public LangGraph programs to the shipped OS V1 wire."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StrictStr

from ..builtin_web_search import ALIAS, public_search_egress
from ..chatgpt_search import ALIAS as CHATGPT_SEARCH
from ..chatgpt_search import enrollment_path
from ..chatgpt_search import install as install_chatgpt
from ..config import RuntimeConfig
from ..contracts import (
    AgentJob,
    CapabilityCall,
    ContextPart,
    ContextView,
    DataPolicy,
    DistributionPolicy,
    DistributionRule,
    ModelQuery,
    OperationRequest,
    OperationResult,
    Priority,
    ProcessSpec,
    ProgramRef,
    ScheduleContract,
)
from ..mcp_contracts import Classification, ToolEgress, ToolName, classification_max
from ..primitives import canonical, digest, now, operation_fingerprint
from ..runtime.kernel import KernelRuntime
from .graphs import BUILDERS, MAX_PLAN_ITEM_CHARS, GraphContext, _items, _simple_decision

RAW_PROTOCOLS = {"chat", "responses", "anthropic", "gemini"}
CODEX_PROTOCOL = "general-agents/codex-text/1"


class ModelOutputLimit(RuntimeError):
    message = ("The model reached its output limit before finishing. No partial answer was published. "
               "Try asking for a smaller section.")


def supports_model_endpoint(endpoint):
    return endpoint.protocol in RAW_PROTOCOLS or (
        endpoint.protocol == "codex_app_server" and endpoint.inference_location == "cloud"
        and endpoint.api_key_env is None
    )


class CodexText(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: StrictStr = Field(min_length=1)


class LookupArgs(BaseModel):
    query: str = Field(min_length=1, max_length=MAX_PLAN_ITEM_CHARS)


EXCERPT_CHARS = 2000


def _excerpt(content: str, words: set[str]) -> str:
    if len(content) <= EXCERPT_CHARS or not words:
        return content[:EXCERPT_CHARS]
    # Overlapping windows preserve context around later matches. Ties keep
    # the earliest passage, preserving the prior result when it covers as much.
    def coverage(window):
        normalized = window.lower()
        return sum(word in normalized for word in words)

    stride = EXCERPT_CHARS // 2
    windows = (content[start:start + EXCERPT_CHARS]
               for start in range(0, len(content) - stride, stride))
    return max(windows, key=coverage)


def _search(documents: dict[str, str], query: str) -> dict:
    words = set(re.findall(r"[a-z0-9]{3,}", query.lower()))
    ranked = sorted(documents.items(), key=lambda item: (-sum(item[1].lower().count(w) for w in words), item[0]))
    hits = [{"source_id": source, "excerpt": _excerpt(content, words)} for source, content in ranked[:3]
            if not words or any(word in content.lower() for word in words)]
    return {"query": query, "hits": hits}


class V1AgentIO:
    """One durable, role-pinned OS process and one journaled effect per graph action."""

    def __init__(self, runtime: KernelRuntime, variant: str, task: str, documents: dict[str, str],
                 *, simulated_local=False, invocation_id=None, general_role="general",
                 simple_search_tool=None, task_classification="project", tool_egress=None,
                 shared_host=None, role_aliases=None, deadline=None, workspace_input=None):
        self.runtime, self.variant, self.task, self.documents = runtime, variant, task, documents
        self.simulated_local = simulated_local
        self.general_role = general_role
        self.shared_host = shared_host
        self.role_aliases = role_aliases or {}
        self.deadline = deadline
        self.workspace_input = workspace_input
        self.prefix = f"general-agents/invocations/{invocation_id}" if invocation_id else "general-agents"
        self.process_prefix = f"ga-{invocation_id}.{variant}" if invocation_id else f"ga-{variant}"
        self.thread_id = f"general-agents-invocation/{invocation_id}" if invocation_id else f"general-agents-{variant}"
        self.lookup_capability = f"sources.lookup.{invocation_id}" if invocation_id else "sources.lookup"
        self.invocation_id = invocation_id or "single-" + variant
        self.simple_search_tool = simple_search_tool
        self.task_classification = task_classification
        self.tool_egress = tool_egress or {}
        if self.tool_egress.keys() - ({simple_search_tool} if simple_search_tool else set()):
            raise ValueError("Tool egress exceeds the invocation's tool selection")
        if simple_search_tool:
            if variant not in {"simple", "research"} or not runtime.mcp or not runtime.mcp.has(simple_search_tool):
                raise ValueError("Search requires a configured outbound MCP alias")
            definition = runtime.mcp.config.tools[simple_search_tool]
            if definition.effect_class != "read" and not (
                    simple_search_tool == CHATGPT_SEARCH and getattr(runtime, "chatgpt_search_program", None)):
                raise ValueError("Search requires a read capability")
            self.lookup_description = definition.description or f"Search via {simple_search_tool}."
        else:
            self.lookup_description = None
        self.program = program_ref(variant)
        pinned_program = runtime.records.get(self.prefix + "/program")
        if pinned_program and pinned_program[1] != self.program.model_dump(mode="json"):
            raise ValueError("Saved agent program changed; use the original source or fresh state")
        runtime.records.put_once(self.prefix + "/program", self.program.model_dump(mode="json"))
        input_spec = {"variant": variant, "task": task, "documents": documents}
        if simple_search_tool or task_classification != "project":
            input_spec.update(simple_search_tool=simple_search_tool, task_classification=task_classification,
                              tool_egress={name: ToolEgress.model_validate(grant).model_dump(mode="json")
                                           for name, grant in self.tool_egress.items()})
        self.run_input = digest(canonical(input_spec))
        pinned = runtime.records.get(self.prefix + "/input")
        if pinned and pinned[1]["digest"] != self.run_input:
            raise ValueError("Saved agent input changed; use a fresh state directory")
        runtime.records.put_once(self.prefix + "/input", {"digest": self.run_input})
        self._register_lookup()
        if any(getattr(runtime.config, binding).protocol == "codex_app_server"
               for binding in runtime.config.role_bindings.values()):
            runtime.register_agent_protocol(
                CODEX_PROTOCOL, CodexText.model_json_schema(), workspace="none", codex_subscription=True,
                instructions="Put the complete requested answer in the text string. "
                "If the prompt asks for JSON, put the entire JSON object inside that string. Do not use tools.",
            )

    def _register_lookup(self):
        async def handler(_request, arguments):
            return _search(self.documents, arguments["query"])

        self.runtime.register_capability(self.lookup_capability, handler, input_type=LookupArgs,
                                         effect_class="read", workspace=False,
                                         description="Search the immutable supplied document corpus by keywords.")

    def _scope(self, process_id):
        return self.runtime.scope.model_copy(update={"process_id": process_id})

    def _schedule(self, role: str, binding: str, runtime_role: str) -> ScheduleContract:
        endpoint = getattr(self.runtime.config, binding)
        policy = self.runtime.config.data_policy or DataPolicy(policy_ref="grant/run",
            allowed_inference_locations=["local", "cloud"],
            allowed_destination_classes=sorted(set(self.runtime.config.role_bindings.values())),
            maximum_classification="project")
        if self.variant != "simple" and role in {"local", "cloud"}:
            location = "cloud" if self.simulated_local and role == "local" else role
            if location not in policy.allowed_inference_locations:
                raise ValueError("The configured data policy excludes the role's inference location")
            policy = policy.model_copy(update={"allowed_inference_locations": [location]})
        return ScheduleContract(
            priority=Priority(priority_class="normal", relative_value=50, aging_allowed=True, deadline=None),
            distribution=DistributionPolicy(policy_id="general-agents/static/1", version=1, fidelity="strict",
                rules=[DistributionRule(rule_id="static-role", roles=[runtime_role], phases=["*"], axis="harness_class",
                    eligible_classes=[endpoint.protocol], enforcement="hard", unit="model_decisions",
                    accounting_scope="run", accounting_group_id=self.runtime.run_id, window_slots=1,
                    max_total_variation=0, rounding_slack_slots=0, infeasible_action="reject")],
                max_rebindings=0, minimum_residence_ms=0, migration_boundaries=["before_start"]),
            data_policy=policy,
            requirements=[], prerequisites=[], resource_hints=[], conflict_keys=[], locality_refs=[])

    def _ensure_process(self, role, step, *, capability=None, input_refs=()):
        process_id = f"{self.process_prefix}-{'tool' if capability else role}-{step}"
        if len(process_id) > 256 or not re.fullmatch(r"[A-Za-z0-9_.-]+", process_id):
            raise ValueError("Invalid graph step identity")
        runtime_role = self.role_aliases.get(role, role)
        binding = self.runtime.config.role_bindings[runtime_role]
        scope = self._scope(process_id)
        process = self.runtime.records.get("process/" + process_id)
        if not process:
            refs = list(input_refs) or [self.runtime.artifacts.put(canonical({"task": self.task, "step": step}), scope,
                                                                  classification=self.task_classification)]
            spec = ProcessSpec(record_id="process-spec/" + process_id, revision=1, scope=scope,
                created_at=now(), process_id=process_id, parent_process_id=None,
                program=self.runtime.chatgpt_search_program if capability == CHATGPT_SEARCH
                and getattr(self.runtime, "chatgpt_search_program", None) else self.program,
                entry_point=step, role=runtime_role, input_refs=refs,
                task_spec_ref=None, attempt_id=None,
                workspace_id=None, grant_ref="grant/run", budget_account_ref="budget/run",
                limits=self.runtime.config.limits, schedule=self._schedule(role, binding, runtime_role),
                output_schema_ref="general-agents/text/1", resume_strategy="portable_context",
                extensions={"mcp/invocation": self.invocation_id} if self.simple_search_tool else {})
            if self.shared_host:
                self.runtime.records.put_once("workspace/process-owner/" + process_id, {"id": self.invocation_id})
            self.runtime.processes.register(spec, binding,
                capabilities=[capability] if capability else [])
            process = self.runtime.records.get("process/" + process_id)
        return scope, process

    async def _effect(self, role: str, step: str, payload_factory, *, capability=None, input_refs=()):
        scope, process = self._ensure_process(role, step, capability=capability, input_refs=input_refs)
        process_id = scope.process_id
        request_key = self.prefix + "/request/" + process_id
        retained = self.runtime.records.get(request_key)
        if retained:
            request = OperationRequest.model_validate(retained[1])
            if (capability or self.simple_search_tool) and request.payload != payload_factory(scope):
                raise ValueError("Graph step reused with changed tool or model input")
        else:
            payload = payload_factory(scope)
            started = datetime.fromisoformat(process[1]["started_at"].replace("Z", "+00:00"))
            deadline = started + timedelta(milliseconds=self.runtime.config.limits.max_wall_time_ms - 1)
            if self.deadline:
                deadline = min(deadline, self.deadline)
            request = OperationRequest(record_id="request/" + process_id, revision=1, scope=scope,
                created_at=now(), operation_id="ga-effect-" + process_id,
                logical_step_id=step, intent_digest=digest(b"pending"), causal_parent_ref=None,
                trace_id=self.runtime.run_id, grant_ref="grant/run", owner_generation=1,
                expected_process_revision=1, expected_binding_generation=1,
                schedule_ref="general-agents/static/1", budget_account_ref="budget/run",
                deadline=deadline, limits=self.runtime.config.limits, resources=[], conflict_keys=[],
                safe_boundary="settled_operation", replay_policy="deduplicated", payload=payload)
            request = request.model_copy(update={"intent_digest": operation_fingerprint(request)})
            self.runtime.records.put_once(request_key, request.model_dump(mode="json"))

        async def perform():
            result = await self.runtime.execute(request)
            if result.state != "succeeded":
                if (self.variant == "simple" and not capability and result.state == "failed"
                        and result.execution_termination == "confirmed_stopped" and result.effects == "known"
                        and result.extensions.get("polyinference/incomplete-generation")):
                    raise ModelOutputLimit(ModelOutputLimit.message)
                raise RuntimeError(f"{role}/{step}: {result.state}: {result.error}")
            self.runtime.processes.finish(process_id,
                output_refs=[ref.model_dump(mode="json") for ref in result.output_refs])
            return result

        if process[1]["state"] == "completed":
            result = await self.runtime.execute(request)
        elif process[1]["state"] == "paused":
            raise RuntimeError(f"Process {process_id} is paused; inspect and reconcile it before continuing")
        else:
            result = await self._start_process(process_id, perform)
        if result.state != "succeeded" or not result.output_refs:
            raise RuntimeError(f"No successful effect result for {process_id}")
        return json.loads(self.runtime.artifacts.read(result.output_refs[0]))

    async def model(self, role: str, phase: str, prompt: str, step: str) -> str:
        return await self._model(role, phase, prompt, step)

    def simple_reply_limit(self, step):
        """Stable planning hint. The kernel still owns the physical output cap."""
        role = self.role_aliases.get(self.general_role, self.general_role)
        binding = self.runtime.config.role_bindings[role]
        pair = self.runtime.config.token_limits_for_binding(binding)
        return pair.output_tokens if pair else None

    async def simple_model(self, instructions, task, step, observation):
        return await self.search_model("general", "decide", instructions, task, step, [observation] if observation else [])

    async def search_model(self, role, phase, instructions, data, step, observations):
        return await self._model(role, phase, data, step, instructions=instructions, observations=observations)

    async def _model(self, role, phase, prompt, step, *, instructions=None, observations=()):
        if role == "general":
            role = self.general_role
        runtime_role = self.role_aliases.get(role, role)
        if runtime_role not in self.runtime.config.role_bindings:
            raise ValueError(f"Missing role binding: {role}")
        endpoint = getattr(self.runtime.config, self.runtime.config.role_bindings[runtime_role])
        native = endpoint.protocol == "codex_app_server"

        def payload(scope):
            instruction_text = ("Follow the application prompt. Return the requested text or JSON in the response schema."
                                if native else "Follow the application prompt. Return only the requested text or JSON.")
            if instructions:
                instruction_text += "\n" + instructions
            instruction = self.runtime.artifacts.put(
                (instruction_text + " Do not call native tools.").encode(),
                scope, "text/plain", classification="public" if instructions else "project")
            task_label = self.task_classification if instructions else classification_max(self.task_classification, "project")
            resolved = [self.runtime.tool_service.resolve_observation(item, self.invocation_id) for item in observations]
            if resolved:
                task_label = classification_max(task_label, *(ref.classification for ref, _ in resolved))
            task = self.runtime.artifacts.put(prompt.encode(), scope, "text/plain", classification=task_label)
            parts = [ContextPart(part_id="instruction", content=instruction, part_kind="instruction",
                                 trust="application", source_ref="general-agents/prompt/1", required=True),
                     ContextPart(part_id="task", content=task, part_kind="data", trust="user",
                                 source_ref=self.prefix + "/input", required=True)]
            for index, (ref, argument) in enumerate(resolved):
                suffix = f"-{index}" if index else ""
                parts.extend([
                    ContextPart(part_id="lookup-call" + suffix, content=argument, part_kind="tool_call", trust="model",
                                source_ref=ref.receipt_ref, call_id=ref.operation_id, required=True),
                    ContextPart(part_id="lookup-result" + suffix, content=ref.excerpt_ref, part_kind="tool_result",
                                trust="external_tool", source_ref=ref.receipt_ref, call_id=ref.operation_id,
                                derived_from=[ref.full_ref.artifact_id], required=True),
                ])
            context = ContextView(view_id=digest(canonical([p.model_dump(mode="json") for p in parts])),
                digest=digest(canonical([p.content.digest for p in parts])), parts=parts,
                memory_snapshot_refs=[], tool_catalog_digest=digest(b"no-native-tools"),
                maximum_input_tokens=self.runtime.config.limits.max_input_tokens_per_call, omitted_refs=[])
            if native:
                return AgentJob(role=runtime_role, objective=task, context=context, workspace_id="none",
                                allowed_capabilities=[], required_phase_protocol=CODEX_PROTOCOL,
                                required_guarantees=[], response_schema_ref=CODEX_PROTOCOL, session_ref=None)
            return ModelQuery(role=runtime_role, phase=phase, prompt_template_ref="general-agents/prompt/1",
                context=context, response_schema_ref="general-agents/text/1",
                capability_requirements=[], temperature=None if endpoint.protocol == "anthropic" else 0,
                session_ref=None)

        refs = ()
        if instructions:
            scope = self._scope(f"{self.process_prefix}-{role}-{step}")
            refs = [part.content for part in payload(scope).context.parts]
        output = await self._effect(role, step, payload, input_refs=refs)
        return CodexText.model_validate_json(output["text"]).text if native else output["text"]

    async def lookup(self, query: str, step: str) -> str:
        def payload(scope):
            cap = self.runtime.capabilities.get(self.lookup_capability)
            return CapabilityCall(capability_id=self.lookup_capability, schema_digest=cap.schema_digest,
                arguments=self.runtime.artifacts.put(canonical({"query": query}), scope),
                model_call_id=None, workspace_id=None, expected_code=None, effect_class="read",
                reconciliation_strategy_ref="journal/1")

        output = await self._effect("local", step, payload, capability=self.lookup_capability)
        return json.dumps(output, ensure_ascii=False)

    def _outcome(self, pid, step):
        """Read the kernel's selected result. Never search for a successful sibling."""
        records = self.runtime.records
        request = records.get(self.prefix + "/request/" + pid)
        if not request:
            raise ValueError("Missing producing graph request")
        root = OperationRequest.model_validate(request[1])
        original = records.get("effect/" + root.operation_id)
        if (not original or original[1]["request"] != request[1] or root.scope != self._scope(pid)
                or root.logical_step_id != step or root.operation_id != "ga-effect-" + pid
                or root.intent_digest != operation_fingerprint(root)):
            raise ValueError("Invalid original graph request")
        op = root.operation_id
        fallback = records.get("model-fallback/" + op)
        resolved = records.get("output-retry-outcome/" + op)
        if fallback:
            op = fallback[1]["request"]["operation_id"]
        elif resolved:
            op = resolved[1]["operation_id"]
        saved = records.get("effect/" + op)
        if not saved or saved[1]["state"] != "succeeded":
            raise ValueError("Graph action requires a successful outcome")
        effective = OperationRequest.model_validate(saved[1]["request"])
        if (effective.scope != root.scope or effective.operation_id != op or effective.deadline != root.deadline
                or effective.intent_digest != operation_fingerprint(effective)
                or effective.grant_ref != root.grant_ref or effective.budget_account_ref != root.budget_account_ref
                or self.runtime.model_retries.root(effective) != root.operation_id):
            raise ValueError("Graph outcome has different authority")
        if op != root.operation_id:
            if fallback:
                self.runtime.model_fallback.authorize(effective)
            elif effective.extensions.get("runtime/model-retry"):
                self.runtime.model_retries.authorize(effective)
            elif effective.extensions.get("runtime/output-retry"):
                self.runtime.model_retries.authorize_output(effective)
            else:
                raise ValueError("Unlinked graph outcome")
        result = OperationResult.model_validate(saved[1].get("delivery_result") or saved[1]["result"])
        process = records.get("process/" + pid)
        if (result.state != "succeeded" or result.scope != root.scope or result.operation_id != op
                or not result.output_refs or not process or process[1]["state"] != "completed"
                or process[1]["output_refs"] != result.model_dump(mode="json")["output_refs"]):
            raise ValueError("Graph outcome does not match completed process")
        receipt = {"step": step, "pid": pid, "intent": root.intent_digest, "operation_id": op,
                   "root": root.operation_id, "digest": digest(canonical(result))}
        return receipt, root, effective, result

    async def simple_lookup(self, query, step, *, producing_turn):
        return await self.search_lookup(query, step, producing_turn=producing_turn, role=self.general_role)

    def _search_source(self, query, step, producing_turn, role):
        # The root may have failed. Check the delivered response before
        # releasing a query derived from any of its authorized attempts.
        caller = f"{self.process_prefix}-{role}-{producing_turn}"
        receipt, intent, producer, outcome = self._outcome(caller, producing_turn)
        for req in (intent, producer):
            payload = req.payload
            if not ((isinstance(payload, ModelQuery) and not payload.capability_requirements)
                    or (isinstance(payload, AgentJob) and not payload.allowed_capabilities
                        and payload.workspace_id == "none")) or payload.role != intent.payload.role:
                raise ValueError("Search requires a tool-free producer")
        text = json.loads(self.runtime.artifacts.read(outcome.output_refs[0]))["text"]
        if isinstance(producer.payload, AgentJob):
            text = CodexText.model_validate_json(text).text
        if self.variant == "simple":
            valid = step == producing_turn.replace("decide-", "lookup-") and _simple_decision(text) == ("lookup", query)
        else:
            questions = _items(text, "questions")
            valid = producing_turn in {"plan", "plan-repair"} and any(
                step == f"evidence-{index}" and query == value for index, value in enumerate(questions))
        if not valid:
            raise ValueError("Search query does not match its producing turn")
        inputs = [part.content for part in intent.payload.context.parts]
        inputs.extend(part.content for part in producer.payload.context.parts if part.content not in inputs)
        return receipt, intent, inputs

    async def search_lookup(self, query, step, *, producing_turn, role):
        runtime = self.runtime
        _, intent, inputs = self._search_source(query, step, producing_turn, role)
        label = classification_max(*(ref.classification for ref in inputs))
        scope, process = self._ensure_process("local", step, capability=self.simple_search_tool, input_refs=inputs)
        tools = runtime.bind_tools(
            scope.process_id, self.invocation_id, tool_egress=self.tool_egress, classification=label,
            deadline=intent.deadline if self.simple_search_tool == CHATGPT_SEARCH
            and getattr(runtime, "chatgpt_search_program", None) else self.deadline,
        )

        async def perform():
            result = await tools.call(self.simple_search_tool, {"query": query}, step=step)
            result.raise_for_failure()
            return result

        state = process[1]["state"]
        if state == "completed":
            result = await perform()
        elif state == "paused":
            stopped = await tools.status(step)
            if stopped is None:
                raise ValueError("Paused Search lookup is waiting for operator recovery")
            stopped.raise_for_failure()
            result = await perform()  # Settled receipt replay uses the original process.
        else:
            result = await self._start_process(scope.process_id, perform)
        return result.as_observation_ref().model_dump(mode="json")

    async def _start_process(self, process_id, perform):
        if self.shared_host:
            return await self.shared_host.start_process(self.invocation_id, process_id, perform)
        return await self.runtime.processes.start(process_id, perform)


def program_ref(variant):
    source = Path(__file__).with_name("graphs.py").read_bytes()
    adapter = Path(__file__).read_bytes()
    return ProgramRef(program_id="general-agents/" + variant, program_version="1",
                      graph_digest=digest(source + adapter + variant.encode()), state_schema_version="1",
                      prompt_bundle_digest=digest(source))

def validate_v1_input(variant: str, task: str, documents: dict[str, str] | None) -> dict[str, str]:
    """Reject invalid graph input before accepting an invocation."""
    if variant not in BUILDERS:
        raise ValueError(f"Unknown agent design: {variant}")
    if not isinstance(task, str) or not task.strip() or len(task) > 12000:
        raise ValueError("Task must have 1 to 12000 characters")
    documents = {} if documents is None else documents
    if not isinstance(documents, dict) or any(
        not isinstance(k, str) or not 1 <= len(k) <= 128 or not isinstance(v, str)
        for k, v in documents.items()
    ):
        raise ValueError("Documents must map source IDs of 1-128 characters to text")
    if len(documents) > 64 or sum(len(v.encode()) for v in documents.values()) > 128_000:
        raise ValueError("Supplied corpus exceeds the V1 agent input bound")
    return documents


def _validate_bindings(variant, config, simulated_local, general_role="general"):
    required_roles = {general_role, "local"} if variant == "simple" else {"cloud", "local"}
    if not required_roles <= set(config.role_bindings):
        raise ValueError("Configure role_bindings for " + ", ".join(sorted(required_roles)))
    if any(not supports_model_endpoint(getattr(config, config.role_bindings[role])) for role in required_roles):
        raise ValueError("These graphs require raw text endpoints or a subscription-backed cloud Codex endpoint")
    local_location = "cloud" if simulated_local else "local"
    uses_stand_in = simulated_local and (variant != "simple" or config.role_bindings[general_role] == "local")
    if simulated_local and (config.role_bindings["local"] != "local"
                            or config.local.inference_location != "cloud"):
        raise ValueError("Simulation requires an authorized cloud endpoint for the local binding")
    if uses_stand_in and config.data_policy and (
        "cloud" not in config.data_policy.allowed_inference_locations
        or "local" not in config.data_policy.allowed_destination_classes
    ):
        raise ValueError("The configured data policy excludes the Haiku local stand-in")
    if variant != "simple" and (
        config.role_bindings["cloud"] == config.role_bindings["local"]
        or getattr(config, config.role_bindings["cloud"]).inference_location != "cloud"
        or getattr(config, config.role_bindings["local"]).inference_location != local_location
    ):
        if simulated_local:
            raise ValueError("Simulation requires distinct local and cloud bindings declared cloud")
        raise ValueError("Multi-level agents require distinct endpoints explicitly declared cloud and local")


async def _invoke(io: V1AgentIO) -> dict:
    runtime = io.runtime
    graph = BUILDERS[io.variant](runtime.checkpointer)
    thread = {"configurable": {"thread_id": io.thread_id}, "recursion_limit": 32}
    saved = await graph.aget_state(thread)
    if saved.values and not saved.next and saved.values.get("answer"):
        result = saved.values
    else:
        initial = None if saved.values else {"task": io.task, "documents": io.documents}
        # An account-backed result is project-labelled and cannot inform a second public query.
        lookup_limit = 1 if io.variant == "simple" and io.simple_search_tool == CHATGPT_SEARCH else 3
        context = GraphContext(io, io.lookup_description, lookup_limit, has_documents=bool(io.documents))
        result = await graph.ainvoke(initial, thread, context=context, durability="sync")
    key = io.prefix + "/result/" + io.variant
    retained = runtime.records.get(key)
    if retained:
        return retained[1]
    final_label = io.task_classification
    if io.simple_search_tool:
        refs = result.get("evidence_refs", []) if io.variant == "research" else [result.get("observation")]
        for ref in filter(None, refs):
            observation, _ = runtime.tool_service.resolve_observation(ref, io.invocation_id)
            final_label = classification_max(final_label, observation.classification)
    else:
        final_label = classification_max(final_label, "project")
    answer_ref = runtime.artifacts.put(result["answer"].encode(), runtime.scope, "text/plain", classification=final_label)
    output = {"variant": io.variant, "answer": result["answer"], "artifact": answer_ref.model_dump(mode="json")}
    runtime.records.put_once(key, output)
    return output


def _automatic_search(config, design, label, supplied_documents, selected, egress):
    if selected is not None:
        return False
    if egress:
        raise ValueError("Tool egress requires an explicit search alias")
    return (design in {"simple", "research"} and label == "public" and not supplied_documents
            and config.builtin_web_search is not False and not (config.mcp and ALIAS in config.mcp.tools))


def _search_selection(config, design, label, supplied_documents, selected, egress, *, mixed=False):
    preference = config.web_search_provider
    if selected and preference in {"exa", "chatgpt"} and not mixed:
        raise ValueError("Choose a built-in search provider or an explicit search alias")
    eligible = _automatic_search(config, design, label, supplied_documents, selected, egress)
    if not eligible:
        if preference in {"exa", "chatgpt"} and not selected and not mixed:
            raise ValueError("Built-in search requires an enabled public Simple or Research task without supplied documents")
        return selected, egress
    if preference == "chatgpt" or (design == "simple" and preference in {None, "auto"}):
        return CHATGPT_SEARCH, {}
    return ALIAS, public_search_egress()


def _pin_search_launch(runtime):
    configuration = runtime.config
    runtime.records.put_once("chatgpt-search/launch", {
        "web_search_provider": configuration.web_search_provider,
        "role_bindings": configuration.role_bindings,
        "builtin_web_search": configuration.builtin_web_search,
    })


async def run_v1(variant: str, config: RuntimeConfig, task: str,
                 documents: dict[str, str] | None = None, *, simulated_local=False,
                 simple_search_tool=None, task_classification="project", tool_egress=None) -> dict:
    """Run or replay one graph with a pinned input and V1 effect journal."""
    search_tool, tool_egress = _search_selection(
        config, variant, task_classification, documents is not None, simple_search_tool, tool_egress
    )
    use_chatgpt = simple_search_tool is None and search_tool == CHATGPT_SEARCH
    if search_tool == ALIAS and tool_egress == public_search_egress() and not (config.mcp and ALIAS in config.mcp.tools):
        config = config.model_copy(update={"builtin_web_search": True})
    documents = validate_v1_input(variant, task, documents)
    _validate_bindings(variant, config, simulated_local)
    runtime = KernelRuntime(config)
    try:
        if use_chatgpt:
            tool_egress = install_chatgpt(runtime, enrollment_path(config))
        await runtime.open()
        if use_chatgpt:
            _pin_search_launch(runtime)
        return await _invoke(V1AgentIO(runtime, variant, task, documents, simulated_local=simulated_local,
                                      simple_search_tool=search_tool,
                                      task_classification=task_classification, tool_egress=tool_egress))
    finally:
        await runtime.close()


class BatchInvocation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
    design: Literal["simple", "supervisor", "research", "writer"]
    task: StrictStr
    documents: dict[StrictStr, StrictStr] = Field(default_factory=dict)
    binding: Literal["cloud", "local"] | None = None
    simple_search_tool: ToolName | None = Field(default=None, validation_alias=AliasChoices("search_tool", "simple_search_tool"),
                                               exclude_if=lambda value: value is None)
    task_classification: Classification = Field(default="project", exclude_if=lambda value: value == "project")
    tool_egress: dict[ToolName, ToolEgress] = Field(default_factory=dict, exclude_if=lambda value: not value)


async def run_v1_batch(
    config: RuntimeConfig, invocations: list[BatchInvocation], *, simulated_local=False,
) -> list[dict]:
    """Run a fixed batch on one coordinator, one journal and shared endpoint slots."""
    if not 1 <= len(invocations) <= config.max_workers:
        raise ValueError("Batch size must be between 1 and the configured max_workers")
    if len({item.id for item in invocations}) != len(invocations):
        raise ValueError("Batch invocation IDs must be unique")
    roles = dict(config.role_bindings)
    selected_roles = []
    resolved = []
    use_builtin = config.builtin_web_search
    chatgpt_invocations = set()
    for item in invocations:
        validate_v1_input(item.design, item.task, item.documents)
        selected, egress = _search_selection(
            config, item.design, item.task_classification, "documents" in item.model_fields_set,
            item.simple_search_tool, item.tool_egress, mixed=True,
        )
        if selected == ALIAS and egress == public_search_egress() and not (config.mcp and ALIAS in config.mcp.tools):
            use_builtin = True
        if item.simple_search_tool is None and selected == CHATGPT_SEARCH:
            chatgpt_invocations.add(item.id)
        item = item.model_copy(update={"simple_search_tool": selected, "tool_egress": egress or {}})
        resolved.append(item)
        if item.binding and item.design != "simple":
            raise ValueError("Only Simple accepts a per-invocation binding")
        role = f"general-agents.simple.{item.binding}" if item.binding else "general"
        if item.binding:
            if role in roles and roles[role] != item.binding:
                raise ValueError("Simple binding conflicts with a reserved static role")
            roles[role] = item.binding
        selected_roles.append(role)
    invocations = resolved
    effective = config.model_copy(update={"role_bindings": roles, "builtin_web_search": use_builtin})
    for item, role in zip(invocations, selected_roles):
        _validate_bindings(item.design, effective, simulated_local, role)

    async def run(item, io):
        try:
            return {"id": item.id, "status": "completed", **await _invoke(io)}
        except Exception as exc:
            return {"id": item.id, "status": "failed", "variant": item.design, "error": str(exc)}
        finally:
            await io.runtime.close_mcp_invocation(item.id)

    runtime = KernelRuntime(effective)
    try:
        if chatgpt_invocations:
            egress = install_chatgpt(runtime, enrollment_path(effective))
            invocations = [item.model_copy(update={"tool_egress": egress})
                           if item.id in chatgpt_invocations else item
                           for item in invocations]
        await runtime.open()
        if chatgpt_invocations:
            _pin_search_launch(runtime)
        manifest = {"digest": digest(canonical({
            "simulated_local": simulated_local,
            "invocations": [item.model_dump(mode="json") for item in invocations],
        }))}
        pinned = runtime.records.get("general-agents/batch")
        if pinned and pinned[1] != manifest:
            raise ValueError("Saved agent batch changed; use a fresh state directory")
        runtime.records.put_once("general-agents/batch", manifest)
        drivers = [
            V1AgentIO(runtime, item.design, item.task, item.documents,
                      simulated_local=simulated_local, invocation_id=item.id, general_role=role,
                      simple_search_tool=item.simple_search_tool, task_classification=item.task_classification,
                      tool_egress=item.tool_egress)
            for item, role in zip(invocations, selected_roles)
        ]
        return await asyncio.gather(*(run(item, io) for item, io in zip(invocations, drivers)))
    finally:
        await runtime.close()
