"""Scheduling adapter for the four public programs. Leave direct program pins intact."""

from __future__ import annotations

import json
from copy import copy

from ..contracts import AgentJob, ModelQuery, OperationRequest, OperationResult
from ..general_agents.graphs import _items, _object
from ..general_agents.os_v1 import CODEX_PROTOCOL, CodexText, V1AgentIO
from ..mcp_contracts import classification_max
from ..primitives import canonical, digest, operation_fingerprint
from ..runtime.codex import CodexAppServer
from ..runtime.inference import EndpointError, HTTPInference
from .graphs import managed_program_ref
from .routing.selection import output_limit, qualify


class ManagedIO(V1AgentIO):
    """Grant one graph action at a time, keeping the registered destination on replay."""

    def __init__(self, runtime, *args, dispatcher, legacy=False, **kwargs):
        with runtime.records.transaction():
            super().__init__(runtime, *args, **kwargs)
            self._pin_program(legacy)
        self.dispatcher = dispatcher
        self._selected_pid = None
        self.saver = None

    def _pin_program(self, legacy):
        if legacy:
            if self.runtime.records.get(self.prefix + "/scheduler-program"):
                raise ValueError("Managed program cannot reopen as a direct graph")
            return
        # The V1 dependency retains its own source pin. All managed processes
        # use this additional program pin, including the new topology and saver.
        self.program = managed_program_ref(self.variant)
        self.runtime.records.put_once(self.prefix + "/scheduler-program", self.program.model_dump(mode="json"))

    def _prepared_inputs(self, request, prompt, instructions, excerpts):
        """Mirror V1's required parts without publishing a process or contacting a provider."""
        rt = self.runtime
        for name, node in self.dispatcher.router.nodes.items():
            if qualify(rt.config, node, request):
                continue
            client = rt.clients[name]
            system = ("Follow the application prompt. Return the requested text or JSON in the response schema."
                      if isinstance(client, CodexAppServer) else
                      "Follow the application prompt. Return only the requested text or JSON.")
            if instructions:
                system += "\n" + instructions
            messages = [{"role": "system", "content": system + " Do not call native tools."},
                        {"role": "user", "content": prompt}, *excerpts]
            try:
                if isinstance(client, CodexAppServer):
                    protocol = rt.agent_protocols[CODEX_PROTOCOL]
                    wire = client.prepare(messages, protocol["schema"], tools=[], instructions=protocol["instructions"])
                elif isinstance(client, HTTPInference):
                    # Measure the envelope once. A priority change can select a
                    # different integer limit, whose width is added by input_size.
                    limit = 1 if node.route.output_sizes else output_limit(rt.config, node, request)
                    wire = client.prepare(messages, limit,
                                          temperature=None if node.endpoint.protocol == "anthropic" else 0.0)
                else:
                    yield name, None
                    continue
                yield name, len(canonical(wire)) - int(bool(node.route.output_sizes))
            except EndpointError:
                yield name, None

    async def _model(self, role, phase, prompt, step, *, instructions=None, observations=()):
        job = self.dispatcher.jobs[self.invocation_id]
        process_role = self.general_role if role == "general" else role
        pid = f"{self.process_prefix}-{process_role}-{step}"
        if self.saver:
            self.saver.check()
        locations = ()
        if role in {"cloud", "local"}:
            locations = ("cloud" if self.simulated_local else role,)
        label = self.task_classification if instructions else classification_max(self.task_classification, "project")
        excerpts = []
        for value in observations:
            ref, argument = self.runtime.tool_service.resolve_observation(value, self.invocation_id)
            label = classification_max(label, ref.classification)
            excerpts.extend([{"role": "assistant", "content": self.runtime.artifacts.read(argument).decode()},
                             {"role": "user", "content": self.runtime.artifacts.read(ref.excerpt_ref).decode()}])
        request = job.request(pid, role, step, classification=label, locations=locations)
        sizes = tuple(self._prepared_inputs(request, prompt, instructions, excerpts))
        request = request.model_copy(update={"prepared_inputs": sizes})
        # Never replace a pinned input while a continuation is waiting or recovering.
        pins = {self.prefix + "/scheduler-input/" + pid: {
            "digest": digest(canonical([role, phase, prompt, instructions, observations])),
        }}
        async with self.dispatcher.admit(job.id, pid, step, request=request, pins=pins) as ticket:
            adapter = copy(self)
            adapter.role_aliases = {**self.role_aliases, process_role: ticket.decision.role_alias}
            adapter._selected_pid = pid
            adapter.deadline = job.window(step)[3]
            return await V1AgentIO._model(adapter, role, phase, prompt, step,
                                          instructions=instructions, observations=observations)

    def _ensure_process(self, role, step, *, capability=None, input_refs=()):
        # A graph intent, process owner and spec form one activation. Never
        # hold this transaction across an await or a provider handoff.
        with self.runtime.records.transaction():
            if self.saver:
                pid = f"{self.process_prefix}-{'tool' if capability else role}-{step}"
                self.saver.begin(step, pid)
            return super()._ensure_process(role, step, capability=capability, input_refs=input_refs)

    async def _start_process(self, process_id, perform):
        async def guarded():
            if self.saver:
                self.saver.check()
            return await perform()

        if self._selected_pid == process_id:
            return await self.dispatcher._start(self.invocation_id, process_id, guarded)
        return await self.dispatcher.start_process(self.invocation_id, process_id, guarded)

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

    async def _effect(self, role, step, payload_factory, *, capability=None, input_refs=()):
        output = await super()._effect(role, step, payload_factory, capability=capability, input_refs=input_refs)
        if self.saver:
            pid = f"{self.process_prefix}-{'tool' if capability else role}-{step}"
            receipt, _, _, result = self._outcome(pid, step)
            if json.loads(self.runtime.artifacts.read(result.output_refs[0])) != output:
                raise ValueError("Graph delivery diverged from its receipt")
            self.saver.stage(receipt)
        return output

    async def search_lookup(self, query, step, *, producing_turn, role):
        # The underlying adapter checks the original effect, which can be a failed
        # first attempt. Resolve the actual successful producer without retrying it.
        caller = f"{self.process_prefix}-{role}-{producing_turn}"
        receipt, intent, producer, outcome = self._outcome(caller, producing_turn)
        if self.saver:
            consumed = self.runtime.records.get(self.saver.prefix + "consumed/" + producing_turn)
            if not consumed or consumed[1]["outcome"] != receipt:
                raise ValueError("Uncommitted search producer")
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
            valid = step == producing_turn.replace("decide-", "lookup-") and _object(text).get("lookup") == query
        else:
            questions = _items(text, "questions")
            valid = producing_turn in {"plan", "plan-repair"} and any(
                step == f"evidence-{index}" and query == value for index, value in enumerate(questions))
        if not valid:
            raise ValueError("Search query does not match its producing turn")
        inputs = [part.content for part in intent.payload.context.parts]
        inputs.extend(part.content for part in producer.payload.context.parts if part.content not in inputs)
        self.runtime.records.put_once(self.prefix + "/search-source/" + step,
                                      {"producer": receipt, "query": digest(query.encode())})
        scope, process = self._ensure_process("local", step, capability=self.simple_search_tool, input_refs=inputs)
        tools = self.runtime.bind_tools(scope.process_id, self.invocation_id, tool_egress=self.tool_egress,
                                        classification=classification_max(*(i.classification for i in inputs)),
                                        deadline=min(intent.deadline, self.dispatcher.jobs[self.invocation_id].window(step)[3]))

        async def perform():
            result = await tools.call(self.simple_search_tool, {"query": query}, step=step)
            result.raise_for_failure()
            return result

        if process[1]["state"] == "completed":
            result = await perform()
        elif process[1]["state"] == "paused":
            stopped = await tools.status(step)
            if stopped is None:
                raise ValueError("Paused Search lookup is waiting for operator recovery")
            stopped.raise_for_failure()
            result = await perform()
        else:
            result = await self._start_process(scope.process_id, perform)
        ref = result.as_observation_ref().model_dump(mode="json")
        if self.saver:
            self.runtime.tool_service.resolve_observation(ref, self.invocation_id)
            self.saver.stage({"step": step, "pid": scope.process_id, "operation_id": ref["operation_id"],
                              "digest": digest(canonical(ref))})
        return ref
