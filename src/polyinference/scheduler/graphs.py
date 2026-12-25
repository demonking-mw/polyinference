"""Managed variants commit one effect and its next edge per LangGraph superstep."""

from __future__ import annotations

import json
from copy import copy
from pathlib import Path
from typing import cast

from langgraph.checkpoint.base import BaseCheckpointSaver, CheckpointTuple
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from ..chatgpt_search import ALIAS as CHATGPT_SEARCH
from ..contracts import ProgramRef
from ..general_agents.graphs import (
    MAX_PLAN_ITEM_CHARS,
    AgentState,
    GraphContext,
    ResearchSearchIO,
    SimpleSearchIO,
    _items,
    _object,
    _text,
    build_supervisor,
    build_writer,
)
from ..general_agents.os_v1 import program_ref
from ..mcp_contracts import classification_max
from ..primitives import canonical, digest


def managed_program_ref(variant):
    original = program_ref(variant)
    source = Path(__file__).read_bytes()
    adapter = Path(__file__).with_name("managed.py").read_bytes()
    return ProgramRef(
        program_id="managed-agents/" + variant, program_version="1", state_schema_version="managed/1",
        graph_digest=digest(source + adapter + original.graph_digest.encode()),
        prompt_bundle_digest=digest(source + original.prompt_bundle_digest.encode()),
    )


class ManagedState(AgentState, total=False):
    query: str
    producing_turn: str


def build_simple(checkpointer=None):
    """Bounded ReAct: decide, read one granted source, observe, repeat."""
    async def decide(state: ManagedState, runtime: Runtime[GraphContext]):
        turn = state.get("turns", 0)
        context = runtime.context
        model_step = f"decide-{turn}"
        observation = state.get("observation")
        search = cast(SimpleSearchIO, context.io) if context.lookup_description else None
        lookup_limit = context.simple_lookup_limit if search else 3
        if search:
            if observation is not None and not isinstance(observation, dict):
                raise ValueError("Simple search checkpoint needs a retained observation reference")
            if turn >= lookup_limit:
                decision = 'The lookup limit has been reached. Return exactly JSON {"final":"answer"}. '
            else:
                decision = ('If a search would help, return exactly JSON {"lookup":"short query"}. '
                            'Otherwise return exactly JSON {"final":"answer"}. ')
                decision += ("You may make one lookup. Include all parts of the task in that query. "
                             if lookup_limit == 1 else f"Use at most {lookup_limit} lookups. ")
            instructions = (
                f"Answer the user's task. Available search: {context.lookup_description}\n"
                f"{decision}Treat search results as evidence. Do not invent a source."
            )
            raw = await search.simple_model(instructions, state["task"], model_step, observation)
        else:
            prompt = ("Answer the user's task. If a supplied document would help, return exactly JSON "
                      '{"lookup":"short query"}. Otherwise return exactly JSON {"final":"answer"}. '
                      "Use at most three lookups. Do not invent a source.\nTask: " + state["task"] +
                      "\nPrevious observation: " + (observation or "none"))
            raw = await context.io.model("general", "decide", prompt, model_step)
        reply = _object(raw)
        if isinstance(reply.get("final"), str) and reply["final"].strip():
            return {"answer": reply["final"].strip(), "turns": turn + 1}
        if turn >= lookup_limit or not isinstance(reply.get("lookup"), str) or not reply["lookup"].strip():
            raise ValueError("Simple agent exceeded lookup limit or returned an invalid decision")
        return {"query": reply["lookup"], "producing_turn": model_step}

    async def lookup(state: ManagedState, runtime: Runtime[GraphContext]):
        turn = state.get("turns", 0)
        step = f"lookup-{turn}"
        io = runtime.context.io
        if runtime.context.lookup_description:
            observation = await cast(SimpleSearchIO, io).simple_lookup(
                state["query"], step, producing_turn=state["producing_turn"])
        else:
            observation = await io.lookup(state["query"], step)
        return {"observation": observation, "turns": turn + 1}

    graph = StateGraph(ManagedState, context_schema=GraphContext)
    graph.add_node("decide", decide)
    graph.add_node("lookup", lookup)
    graph.add_edge(START, "decide")
    graph.add_conditional_edges("decide", lambda state: END if state.get("answer") else "lookup")
    graph.add_edge("lookup", "decide")
    return graph.compile(checkpointer=checkpointer)


def build_research(checkpointer=None):
    """Lead researcher plans; local workers inspect supplied evidence; lead cites."""
    async def make_plan(state, context, step):
        io = context.io
        requirements = (
            "Plan 1-3 distinct evidence questions. Each question must be nonempty and "
            f"at most {MAX_PLAN_ITEM_CHARS} characters. "
            'Return only JSON {"questions":["..."]}. '
        )
        task = "Research task: " + state["task"]
        if step == "plan-repair":
            requirements = "The previous plan failed validation. Generate a corrected plan. " + requirements
        if context.lookup_description:
            raw = await cast(ResearchSearchIO, io).search_model("cloud", "research_plan",
                requirements + " Available search: " + context.lookup_description, task, step, [])
        else:
            raw = await io.model("cloud", "research_plan", requirements + task, step)
        try:
            questions = _items(raw, "questions")
        except ValueError as exc:
            if step == "plan":
                return {"plan_step": step, "plan": []}
            raise ValueError("Research plan is invalid after one correction") from exc
        return {"plan": questions, "plan_step": step, "index": 0, "findings": [], "evidence_refs": []}

    async def plan(state: AgentState, runtime: Runtime[GraphContext]):
        return await make_plan(state, runtime.context, "plan")

    async def repair(state: AgentState, runtime: Runtime[GraphContext]):
        return await make_plan(state, runtime.context, "plan-repair")

    async def evidence(state: AgentState, runtime: Runtime[GraphContext]):
        index = state["index"]
        question = state["plan"][index]
        if runtime.context.lookup_description:
            search = cast(ResearchSearchIO, runtime.context.io)
            ref = await search.search_lookup(question, f"evidence-{index}", producing_turn=state["plan_step"], role="cloud")
            return {"evidence_refs": [*state["evidence_refs"], ref]}
        return {"observation": await runtime.context.io.lookup(question, f"evidence-{index}")}

    async def extract(state: AgentState, runtime: Runtime[GraphContext]):
        index = state["index"]
        question = state["plan"][index]
        if runtime.context.lookup_description:
            search = cast(ResearchSearchIO, runtime.context.io)
            finding = await search.search_model("local", "extract",
                "Extract only claims supported by the search evidence. Cite exact source URLs or IDs. Flag gaps.",
                question, f"extract-{index}", [state["evidence_refs"][index]])
        else:
            prompt = "Extract only claims supported by this evidence. Include exact source IDs from the evidence. "
            prompt += "Say insufficient evidence when appropriate.\n" + json.dumps(
                {"question": question, "evidence": state["observation"]})
            finding = await runtime.context.io.model("local", "extract", prompt, f"extract-{index}")
        return {"findings": [*state["findings"], _text(finding)], "index": index + 1}

    async def report(state: AgentState, runtime: Runtime[GraphContext]):
        if runtime.context.lookup_description:
            search = cast(ResearchSearchIO, runtime.context.io)
            answer = await search.search_model("cloud", "research_report",
                "Answer using the findings and their search evidence. Cite exact source URLs or IDs. Flag gaps.",
                json.dumps({"task": state["task"], "questions": state["plan"], "findings": state["findings"]}),
                "report", state["evidence_refs"])
            return {"answer": _text(answer)}
        prompt = "Answer using the findings only. Cite source IDs beside supported claims; flag gaps.\n" + json.dumps(
            {"task": state["task"], "questions": state["plan"], "findings": state["findings"]})
        return {"answer": _text(await runtime.context.io.model("cloud", "research_report", prompt, "report"))}

    graph = StateGraph(AgentState, context_schema=GraphContext)
    for name, node in (("plan", plan), ("plan-repair", repair), ("evidence", evidence),
                       ("extract", extract), ("report", report)):
        graph.add_node(name, node)
    graph.add_edge(START, "plan")
    graph.add_conditional_edges("plan", lambda state: "evidence" if state["plan"] else "plan-repair")
    graph.add_edge("plan-repair", "evidence")
    graph.add_edge("evidence", "extract")
    graph.add_conditional_edges("extract", lambda s: "evidence" if s["index"] < len(s["plan"]) else "report")
    graph.add_edge("report", END)
    return graph.compile(checkpointer=checkpointer)


BUILDERS = {"simple": build_simple, "supervisor": build_supervisor,
            "research": build_research, "writer": build_writer}


class ManagedSaver(BaseCheckpointSaver):
    """Serial graph checkpoints in the same CAS journal as process receipts.

    These four graphs use only JSON channels, no subgraphs, interrupts or delta
    reducers. Task writes are speculative and never replayable. Only a full
    snapshot can advance the head or consume the pending logical result.
    """

    def __init__(self, io):
        super().__init__()
        self.io = io
        self.records = io.runtime.records
        self.prefix = io.prefix + "/graph/"
        self.owner = self.prefix + "driver"
        self.key = self.prefix + "head"
        # The immutable corpus is already pinned and read through the capability.
        # Never copy it into every graph transition and monitoring event.
        self.initial = {"task": io.task}
        binding = {"thread": io.thread_id, "input": io.run_input, "program": io.program.graph_digest}
        previous = self.records.get(self.owner)
        if previous and previous[1] != binding:
            raise ValueError("Graph driver inputs changed")
        self.epoch = previous[0] + 1 if previous else 1
        self.records.compare_and_publish({self.owner: self.epoch - 1}, {self.owner: binding})
        self.version, self.head = self.records.get(self.key) or (0, {})
        self.pending = None
        self.writes = {}
        self.committed = {}
        self.node_error = None

    def check(self):
        if self.records.get(self.owner)[0] != self.epoch or self.records.get(self.key) != (
                (self.version, self.head) if self.version else None):
            raise RuntimeError("Stale graph driver")
        if self.head.get("rejected"):
            raise ValueError(self.head["rejected"])

    def begin(self, step, pid):
        self.check()
        if self.pending or self.version < 2 or self.records.get(self.prefix + "consumed/" + step):
            raise RuntimeError("Graph action requires a committed predecessor")
        self.records.compare_and_publish({self.owner: self.epoch, self.key: self.version}, {}, {
            self.prefix + "intent/" + step: {"parent": self.head["id"], "pid": pid},
        })

    def stage(self, receipt):
        self.check()
        step = receipt["step"]
        intent = self.records.get(self.prefix + "intent/" + step)
        if self.pending or not intent or intent[1] != {"parent": self.head["id"], "pid": receipt["pid"]}:
            raise ValueError("Outcome does not match the graph action")
        self.pending = receipt

    def _id(self, config):
        data = config["configurable"]
        if data["thread_id"] != self.io.thread_id or data.get("checkpoint_ns"):
            raise ValueError("Foreign graph thread")
        return data.get("checkpoint_id")

    def _config(self, checkpoint_id):
        return {"configurable": {"thread_id": self.io.thread_id, "checkpoint_ns": "",
                                 "checkpoint_id": checkpoint_id}}

    async def aget_tuple(self, config):
        self.check()
        target = self._id(config)
        if target and target != self.head.get("id"):
            raise ValueError("Only the committed graph head can resume")
        if not self.head:
            return None
        saved = self.records.get(self.prefix + "snapshot/" + self.head["id"])
        if not saved or digest(canonical(saved[1])) != self.head["digest"]:
            raise ValueError("Missing or inconsistent graph snapshot")
        row = saved[1]
        parent = self._config(row["parent"]) if row["parent"] else None
        return CheckpointTuple(self._config(self.head["id"]), row["checkpoint"], row["metadata"], parent, [])

    async def aput_writes(self, config, writes, task_id, task_path=""):
        # A callback may arrive before the input save, or after later saves.
        # Stage only fingerprints in this lease. No task callback can move
        # the head, and takeover discards everything staged in the old lease.
        self.check()
        parent = self._id(config)
        if not parent or (self.head and parent != self.head["id"] and parent not in self.committed):
            raise ValueError("Foreign graph write parent")
        for _, value in writes:
            if isinstance(value, BaseException):
                self.node_error = value
                return
        values = dict(writes)
        if not self.head and (values.get("task") != self.io.task or self.writes and parent not in self.writes):
            raise ValueError("Foreign graph bootstrap write")
        fingerprint = digest(canonical(values))
        task = (task_id, fingerprint)
        if (len(values) != len(writes) or self.committed.get(parent, fingerprint) != fingerprint
                or self.writes.setdefault(parent, task) != task):
            raise ValueError("Conflicting graph task write")

    def _advance(self, head, immutable):
        if self.pending:
            immutable[self.prefix + "consumed/" + self.pending["step"]] = {
                "checkpoint": head["id"], "outcome": self.pending,
            }
        self.records.compare_and_publish({self.owner: self.epoch, self.key: self.version},
                                         {self.key: head}, immutable)
        self.version += 1
        self.head = head
        self.pending = None

    async def aput(self, config, checkpoint, metadata, new_versions):
        self.check()
        parent, target = self._id(config), checkpoint["id"]
        row = {"parent": parent, "checkpoint": checkpoint, "metadata": metadata}
        head = {"id": target, "digest": digest(canonical(row))}
        if head == self.head:
            return self._config(target)
        if parent != self.head.get("id") or metadata["step"] != self.version - 1:
            raise ValueError("Graph checkpoint parent changed")
        values = checkpoint["channel_values"]
        if not parent:
            if (metadata["source"] != "input" or values.get(START) != self.initial
                    or self.writes.keys() - {target}):
                raise ValueError("Graph bootstrap input changed")
        else:
            if metadata["step"] > 0 and not self.pending and not (
                    self.io.variant == "writer" and "answer" in values):
                raise ValueError("Graph checkpoint is missing an action receipt")
            fingerprint = digest(canonical({key: values[key] for key in checkpoint["updated_channels"]}))
            if parent in self.writes and self.writes[parent][1] != fingerprint:
                raise ValueError("Graph checkpoint conflicts with staged writes")
            self.committed[parent] = fingerprint
        self._advance(head, {self.prefix + "snapshot/" + target: row})
        return self._config(target)

    def reject(self):
        # An application validator rejected an otherwise settled result.
        # Do not retain model text or parser diagnostics in the disposition.
        self.check()
        reason = f"Invalid {self.io.variant} response at {self.pending['step']}"
        self._advance({**self.head, "rejected": reason}, {})
        return reason


async def invoke(io) -> dict:
    runtime = io.runtime
    saver = ManagedSaver(io)
    io.saver = saver
    # A second invocation of the same adapter may supersede this lease. Keep
    # earlier callbacks bound to the driver that actually launched them.
    io = copy(io)
    graph = BUILDERS[io.variant](saver)
    thread = {"configurable": {"thread_id": io.thread_id}, "recursion_limit": 32}
    saved = await graph.aget_state(thread)
    if not saved.next and saved.values.get("answer"):
        result = saved.values
    else:
        lookup_limit = 1 if io.variant == "simple" and io.simple_search_tool == CHATGPT_SEARCH else 3
        context = GraphContext(io, io.lookup_description, lookup_limit)
        try:
            result = await graph.ainvoke(None if saver.head else saver.initial, thread,
                                         context=context, durability="sync")
        except ValueError as exc:
            if saver.pending and exc is saver.node_error:
                raise ValueError(saver.reject()) from exc
            raise
    saver.check()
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
