"""Managed input validation shared by preview, admission and live additions."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    field_validator,
)

from ...builtin_web_search import ALIAS, public_search_egress, with_search_catalog
from ...chatgpt_search import ALIAS as CHATGPT
from ...contracts import Identifier
from ...general_agents.os_v1 import BatchInvocation, _search_selection, _validate_bindings, validate_v1_input
from ...mcp_contracts import classification_max
from ...primitives import canonical, digest
from ..policy import PRIORITIES
from ..routing import Budget as Limits
from ..routing import Router, RouteRequest, prepare_config
from .workflow import Workflow

MAX_ROWS = 256
MAX_ROW_BYTES = 1024 * 1024
ID = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]


def priority(value):
    if not isinstance(value, str) or value.lower() not in PRIORITIES:
        raise ValueError("Choose Auto, Low, Mid, High or Top")
    return value.lower()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Auto(Strict):
    mode: Literal["auto"]


class Exact(Strict):
    mode: Literal["exact"]
    model: Annotated[str, Field(min_length=1, max_length=256)]


class Selection(Strict):
    mode: Literal["set"]
    models: list[Annotated[str, Field(min_length=1, max_length=256)]] = Field(min_length=1, max_length=64)

    @field_validator("models")
    @classmethod
    def unique(cls, values):
        if len(set(values)) != len(values):
            raise ValueError("Duplicate model")
        return values


Choice = Annotated[Auto | Exact | Selection, Field(discriminator="mode")]


class Window(Strict):
    target_at: AwareDatetime | None = None
    stop_sending_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None

    @field_validator("target_at", "stop_sending_at", "expires_at", "release_at", "not_before",
                     mode="before", check_fields=False)
    @classmethod
    def timestamp(cls, value):
        if isinstance(value, datetime):
            return value.astimezone(timezone.utc) if value.tzinfo else value
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Use an RFC 3339 timestamp with time zone")
        return TypeAdapter(AwareDatetime).validate_python(value).astimezone(timezone.utc)

    def validate_order(self, start, expiry):
        for end in (self.target_at, self.stop_sending_at, expiry):
            if end and ((start and end < start) or (expiry and end > expiry)):
                raise ValueError("Invalid time window")


class Preferences(Window):
    priority: str = "auto"
    release_at: AwareDatetime | None = None
    model_selection: Choice = Auto(mode="auto")
    bracket: int | None = None
    effort: str | None = None
    output_tokens: int | None = Field(default=None, gt=0)


class Step(Window):
    not_before: AwareDatetime | None = None
    model_selection: Choice = Auto(mode="auto")


class Budget(Limits):
    allow_metered: bool = Field(default=True, strict=True)


class Invocation(BatchInvocation):
    design: Literal["simple", "supervisor", "research", "writer", "host"]
    program: ID | None = None
    agent_id: ID | None = None
    binding: Annotated[str, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")] | None = None
    preferences: Preferences = Field(default_factory=Preferences)
    budget: Budget = Field(default_factory=Budget)
    depends_on: list[ID] = Field(default_factory=list, max_length=MAX_ROWS)
    dependency_revisions: dict[ID, Annotated[int, Field(gt=0, strict=True)]] = Field(default_factory=dict)
    role_selections: dict[str, Choice] = Field(default_factory=dict)
    step_preferences: dict[str, Step] = Field(default_factory=dict)


class IncompatibleRoute(ValueError):
    def __init__(self, step, decision):
        self.step = step
        self.candidates = decision.model_dump(mode="json")["candidates"]
        super().__init__("No authorized route")


def _steps(design, search):
    if design == "host":
        return {"run": None}
    if design == "simple":
        limit = 1 if search == CHATGPT else 3
        return {**{f"decide-{i}": "general" for i in range(limit + 1)},
                **{f"lookup-{i}": None for i in range(limit)}}
    if design == "research":
        return {"plan": "cloud", "plan-repair": "cloud", "report": "cloud",
                **{f"extract-{i}": "local" for i in range(3)}, **{f"evidence-{i}": None for i in range(3)}}
    if design == "supervisor":
        return {"plan": "cloud", "synthesize": "cloud", **{f"work-{i}": "local" for i in range(3)}}
    return {"brief": "cloud", **{f"draft-{i}": "local" for i in range(2)},
            **{f"evaluate-{i}": "cloud" for i in range(2)}}


def _models(*selections):
    subsets = [{choice.model} if isinstance(choice, Exact) else set(choice.models)
               for choice in selections if choice and not isinstance(choice, Auto)]
    if not subsets:
        return ()
    allowed = set.intersection(*subsets)
    if not allowed:
        raise ValueError("Conflicting model choices")
    return tuple(sorted(allowed))


def _permitted_roles(router):
    """OS roles for non-model processes, independent of provider quota."""
    policy = router.config.data_policy
    # Live additions and corrections use the original config. Include the
    # extra aliases installed by prepare_config at kernel startup.
    roles = {**router.config.role_bindings, **{node.alias: node.name for node in router.nodes.values()}}
    identifier = TypeAdapter(Identifier)
    for role, binding in roles.items():
        try:
            identifier.validate_python(role)
        except ValidationError:
            continue
        if policy:
            if binding not in policy.allowed_destination_classes:
                continue
            location = router.nodes[binding].endpoint.inference_location
            allowed = policy.allowed_inference_locations
            # The OS accepts unknown placement only when neither location is excluded.
            if location not in allowed and not (location is None and {"local", "cloud"} <= set(allowed)):
                continue
        yield role, binding


def _host_role(router):
    for role, _ in _permitted_roles(router):
        return role
    raise ValueError("No permitted process role for local computation")


def _lookup_role(router, step, decision, retained):
    # Preserve the V1 lookup principal whenever the OS admits it, including
    # on reopen. Otherwise use a qualified alias from the first decision or
    # extraction. This does not select the model for a later step.
    if not router.config.data_policy:
        return "local"
    permitted = dict(_permitted_roles(router))
    if "local" in permitted:
        return "local"
    for candidate in decision.candidates:
        alias = router.nodes[candidate.binding].alias
        if candidate.state in {"run", "wait"} and permitted.get(alias) == candidate.binding:
            return alias
    if retained:
        # A stricter dependency check may exclude every candidate on reopen.
        # Keep the original principal. Registration still enforces the policy.
        return "local"
    raise IncompatibleRoute(step, decision)


def _search(item, config):
    alias, egress = _search_selection(config, item.design, item.task_classification,
                                      "documents" in item.model_fields_set, item.simple_search_tool,
                                      item.tool_egress, mixed=True)
    if not alias:
        return None, {}
    if item.depends_on or item.design not in {"simple", "research"}:
        raise ValueError("Incompatible search")
    if alias == CHATGPT and not item.simple_search_tool:
        return alias, {}
    catalog = config.mcp
    if alias == ALIAS and not (catalog and alias in catalog.tools) and egress == public_search_egress():
        catalog = with_search_catalog(catalog)
    if not catalog or alias not in catalog.tools or set(egress) != {alias}:
        raise ValueError("Missing search profile or grant")
    tool = catalog.tools[alias]
    server = catalog.servers[tool.server]
    grant = egress[alias]
    if (tool.effect_class != "read" or tool.server != grant.server or grant.principal != server.principal
            or any(classification_max(item.task_classification, limit) != limit
                   for limit in (tool.max_classification, grant.max_classification))):
        raise ValueError("Incompatible search grant")
    return alias, egress


@dataclass
class Plan:
    item: Invocation
    search: str | None
    grants: dict
    phases: dict
    routes: dict
    host_role: str | None
    classification: str
    lookup_role: str | None

    def preview(self):
        p = self.item.preferences
        return {"id": self.item.id, "status": "eligible", "priority": p.priority,
                "preferences": p.model_dump(mode="json", exclude_none=True),
                "step_preferences": {name: step.model_dump(mode="json", exclude_none=True)
                                     for name, step in self.item.step_preferences.items()},
                "budget": self.item.budget.model_dump(exclude_none=True),
                "reserved_quota": bool(p.release_at and p.priority in {"high", "top"}),
                "depends_on": self.item.depends_on, "search_tool": self.search,
                "dependency_revisions": self.item.dependency_revisions,
                "uses_model": bool(self.routes), "routes": self.routes,
                "verification": "Configuration only. Access, capacity, quota, inputs and deadlines checked at dispatch."}


def resolve(config, row, *, programs, simulated_local, parents=None, retained=False):
    """Never open a journal, contact a provider, enroll or discover tools here."""
    if len(canonical(row)) > MAX_ROW_BYTES:
        raise ValueError("Input bound")
    item = Invocation.model_validate(row)
    p = item.preferences
    default_priority = "priority" not in p.model_fields_set
    p.priority = priority(p.priority)
    p.validate_order(p.release_at, p.expires_at)
    if len(set(item.depends_on)) != len(item.depends_on) or set(item.dependency_revisions) - set(item.depends_on):
        raise ValueError("Invalid dependency")
    validate_v1_input("simple" if item.design == "host" else item.design, item.task, item.documents)
    if item.binding and item.design != "simple":
        raise ValueError("Only Simple supports a binding")
    workflow = None
    if item.design == "host":
        program = programs.get(item.program)
        if program is None:
            raise ValueError("Unknown host program")
        if isinstance(program, Workflow):
            workflow = program
            if len(program.steps) > config.limits.max_steps or set(program.roles()).intersection(item.depends_on):
                raise ValueError("Too many steps or ambiguous prerequisite names")
        if program.synchronous and default_priority:
            p.priority = "top"
        if ((not workflow or not any(workflow.roles().values())) and (not isinstance(p.model_selection, Auto)
                or p.effort or p.bracket is not None or p.output_tokens)):
            raise ValueError("Unknown host program or unexpected model choice")
    elif item.program is not None:
        raise ValueError("Unexpected host program")
    else:
        # Live additions, corrections and their replay use the launch config.
        # Resolve named pins against the same role registry as the kernel.
        if item.binding in getattr(config, "routes", {}) and item.binding not in config.role_bindings.values():
            config = prepare_config(config)
        role = next((name for name, value in config.role_bindings.items() if value == item.binding), "general")
        _validate_bindings(item.design, config, simulated_local, role)
    alias, grants = _search(item, config)
    steps = workflow.roles() if workflow else _steps(item.design, alias)
    # A pure calculation can retain a public label. Non-search model
    # prompts also carry the agent's project instructions. Actual input
    # artifacts are still read and reclassified at dispatch.
    label = item.task_classification
    if not alias and any(steps.values()):
        label = classification_max(label, "project")
    if parents is not None:
        label = classification_max(label, *(parents[k].classification for k in item.depends_on if k in parents))
    if set(item.step_preferences) - steps.keys() or set(item.role_selections) - set(steps.values()):
        raise ValueError("Unknown step or role")
    router = Router(config)
    host_role = _host_role(router) if item.design == "host" and None in steps.values() else None
    lookup_step = {"simple": "decide-0", "research": "extract-0"}.get(item.design)
    lookup_role = None
    phases, routes = {}, {}
    for step, role in steps.items():
        override = item.step_preferences.get(step, Step())
        override.validate_order(override.not_before or p.release_at, override.expires_at or p.expires_at)
        phases[step] = override.model_dump(exclude={"model_selection"}, exclude_none=True)
        if not role:
            if "model_selection" in override.model_fields_set:
                raise ValueError("A tool or host step does not select a model")
            if item.design == "host":
                phases[step].pop("stop_sending_at", None)
            continue
        models = _models(p.model_selection, item.role_selections.get(role), override.model_selection)
        locations = () if role == "general" else ("cloud" if simulated_local else role,)
        phases[step].update(models=models, locations=locations, bracket=p.bracket, effort=p.effort,
                            output_tokens=p.output_tokens)
        if simulated_local and role in {"local", "cloud"}:
            phases[step]["bindings"] = (role,)
        start = max(filter(None, (override.not_before, p.release_at)), default=None)
        end = min(filter(None, (override.expires_at, p.expires_at)), default=None)
        stop = min(filter(None, (end, override.stop_sending_at, p.stop_sending_at)), default=None)
        request = RouteRequest(
            process_id=step, objective_id=item.id, role=role, phase=step, binding=item.binding,
            bindings=phases[step].get("bindings", ()),
            models=models, locations=locations, bracket=p.bracket, effort=p.effort, output_tokens=p.output_tokens,
            classification=label,
            priority=PRIORITIES.index(p.priority) or 2, scheduled=bool(p.release_at),
            start=start, target=override.target_at or p.target_at, cutoff=stop, expires=end,
            background=p.priority == "low", **item.budget.model_dump(exclude_none=True),
        )
        decision = router.choose(request)
        # A historical receipt may predate the dependency preflight. Keep
        # its identity so unrelated rows can resume. The process gate still
        # requires a fresh authorized route for every new model request.
        if decision.state == "reject" and not retained:
            raise IncompatibleRoute(step, decision)
        if step == lookup_step:
            lookup_role = _lookup_role(router, step, decision, retained)
        routes[step] = decision.model_dump(mode="json")["candidates"]
    return Plan(item, alias, grants, phases, routes, host_role, label, lookup_role)


def parse_manifest(raw):
    """A duplicate in one row cannot change the authority of a neighboring row."""
    class Object(dict):
        def __init__(self, pairs):
            super().__init__(pairs)
            self.pairs = pairs

    def ambiguous(value):
        if isinstance(value, Object):
            return len(value.pairs) != len(value) or any(map(ambiguous, value.values()))
        return isinstance(value, list) and any(map(ambiguous, value))

    def pairs(value):
        if isinstance(value, Object):
            return [(k, pairs(v)) for k, v in value.pairs]
        return list(map(pairs, value)) if isinstance(value, list) else value

    def reject_constant(_):
        raise ValueError("Manifest values must be valid JSON")

    rows = json.loads(raw, object_pairs_hook=Object, parse_constant=reject_constant)
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON array")
    for index, row in enumerate(rows):
        if ambiguous(row):
            rows[index] = {"duplicate_field": digest(canonical(pairs(row)))}
            if isinstance(row, Object) and sum(k == "id" for k, _ in row.pairs) == 1:
                rows[index]["id"] = row.get("id")
    return rows


def validate(config, rows, allow_add, *, programs, simulated_local, retained=()):
    if (not isinstance(rows, list) or type(allow_add) is not int or not 0 <= allow_add < MAX_ROWS
            or not 1 <= len(rows) <= MAX_ROWS - allow_add):
        raise ValueError("Use 1 to 256 rows including space for additions")
    plans, entries, seen = {}, [], {}
    for index, row in enumerate(rows):
        rejected = {"index": index, "status": "rejected"}
        try:
            key = TypeAdapter(ID).validate_python(row.get("id") if isinstance(row, dict) else None)
        except ValidationError:
            entries.append({**rejected, "error": "invalid id"})
            continue
        fingerprint = digest(canonical(row))
        if key in seen:
            previous, first = seen[key]
            if previous != fingerprint:
                entries.append({**rejected, "id": key, "error": "changed repeat"})
            else:
                entries.append(entries[first])
            continue
        seen[key] = fingerprint, index
        try:
            plans[key] = resolve(config, row, programs=programs, simulated_local=simulated_local,
                                 retained=key in retained)
            entries.append({"id": key})
        except IncompatibleRoute as exc:
            entries.append({**rejected, "id": key, "error": str(exc), "step": exc.step,
                            "routes": {exc.step: exc.candidates}})
        except ValueError as exc:
            field = "Invalid input or incompatible policy"
            if isinstance(exc, ValidationError):
                path = exc.errors(include_input=False)[0]["loc"]
                if path and path[0] in Invocation.model_fields:
                    field = "Invalid " + path[0]
            entries.append({**rejected, "id": key, "error": field})

    def valid(key, path):
        if key not in plans or key in path:
            return False
        if key not in checked:
            item = plans[key].item
            checked[key] = all(item.dependency_revisions.get(dep, 1) == 1 and valid(dep, path | {key})
                               for dep in item.depends_on)
            if checked[key] and item.depends_on:
                label = plans[key].classification
                if any(classification_max(label, plans[dep].classification) != label for dep in item.depends_on):
                    try:
                        plans[key] = resolve(config, rows[seen[key][1]], programs=programs,
                                             simulated_local=simulated_local, parents=plans, retained=key in retained)
                    except IncompatibleRoute as exc:
                        rejected_routes[key] = {"error": str(exc), "step": exc.step,
                                                "routes": {exc.step: exc.candidates}}
                        checked[key] = False
        return checked[key]

    checked, rejected_routes = {}, {}
    for key in list(plans):
        if not valid(key, set()):
            plans.pop(key)
            for index, entry in enumerate(entries):
                if entry == {"id": key}:
                    reason = rejected_routes.get(key, {"error": "invalid dependency"})
                    entries[index] = {"id": key, "index": index, "status": "rejected", **reason}
    return plans, entries
