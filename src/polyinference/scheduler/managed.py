"""Scheduling adapter for the four public programs. Leave direct program pins intact."""

from __future__ import annotations

import json
from copy import copy

from ..general_agents.os_v1 import CODEX_PROTOCOL, V1AgentIO
from ..mcp_contracts import classification_max
from ..primitives import canonical, digest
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

    def simple_reply_limit(self, step):
        """Size sections before measuring the wire request, independent of live priorities."""
        job = self.dispatcher.jobs[self.invocation_id]
        phase = job.phase(step)
        binding = job.bindings.get("general")
        limits = [phase.get("output_tokens")]
        for name, node in self.dispatcher.router.nodes.items():
            if binding not in (None, "auto", name) or (
                    "general" in job.approved and name not in job.approved["general"]) or (
                    phase.get("bindings") and name not in phase["bindings"]):
                continue
            pair = self.runtime.config.token_limits_for_binding(name)
            limits.extend([pair.output_tokens if pair else None, node.route.output_tokens,
                           node.route.output_sizes[0] if node.route.output_sizes else None])
        return min(filter(None, limits), default=None)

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
                widths = 0
                if node.route.output_sizes:
                    # The probe uses one digit for each output-dependent field.
                    widths = 1 + int(bool(node.endpoint.reasoning_budget_for(1)))
                yield name, len(canonical(wire)) - widths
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
        receipt, intent, inputs = self._search_source(query, step, producing_turn, role)
        if self.saver:
            consumed = self.runtime.records.get(self.saver.prefix + "consumed/" + producing_turn)
            if not consumed or consumed[1]["outcome"] != receipt:
                raise ValueError("Uncommitted search producer")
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
