"""Resolve opt-in named endpoints into the OS's static role registry."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from pydantic import Field, model_validator

from ...system_settings import Endpoint, RuntimeConfig
from .codex_plan import Plan
from .contracts import Account, Billing, Budget, Route

Name = Annotated[str, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")]


class RoutingConfig(RuntimeConfig):
    routes: dict[Name, Route] = Field(default_factory=dict, exclude_if=lambda v: not v)
    accounts: dict[str, Account] = Field(default_factory=dict, exclude_if=lambda v: not v)
    background_budget: Budget | None = Field(default=None, exclude_if=lambda v: v is None)
    role_bindings: dict[str, Name] = Field(default_factory=RuntimeConfig.model_fields["role_bindings"].default_factory)

    def __getattr__(self, name):
        # Preserve the OS endpoint lookup interface, including recovery and retry.
        route = self.__dict__.get("routes", {}).get(name)
        if route and route.endpoint is not None:
            return route.endpoint
        return super().__getattr__(name)

    @model_validator(mode="after")
    def validate_routes(self):
        for name, route in self.routes.items():
            if name.casefold() == "auto":
                raise ValueError("Auto is reserved for automatic model selection")
            if name in ("local", "cloud"):
                if route.endpoint:
                    raise ValueError("Configure local/cloud endpoints only in their original fields")
            elif hasattr(type(self), name) or name in type(self).model_fields or not route.endpoint:
                raise ValueError("A named route needs a distinct endpoint name and definition")
            elif not route.endpoint.inference_location or not route.account or not route.pool:
                raise ValueError("Declare the named endpoint's location, account and physical pool")
            if route.account and route.account not in self.accounts:
                raise ValueError("Unknown routing account")
        if set(self.role_bindings.values()) - {"local", "cloud"} - self.routes.keys():
            raise ValueError("Role binding has no configured route")
        # Resolve omitted brackets on the validated route itself. Otherwise
        # dumping a profile writes Route's default 1 and turns that value
        # into an explicit downgrade on the next load or configuration pin.
        for node in catalog(self):
            if node.name in self.routes and node.route is not self.routes[node.name]:
                self.routes[node.name] = node.route
        return self

    def token_limits_for_binding(self, binding):
        if binding in ("local", "cloud"):
            return super().token_limits_for_binding(binding)
        return self.local_token_limits if getattr(self, binding).inference_location == "local" else None


@dataclass(frozen=True)
class Node:
    name: str
    endpoint: Endpoint
    route: Route
    account: str
    pool: str
    limits: Account
    billing: Billing
    alias: str
    unavailable: bool = False
    observation_revision: int = 0
    plan: Plan | None = None


TIERS = {1: "Small worker", 2: "Solid worker", 3: "Frontier"}


def model_tier(endpoint):
    if endpoint.inference_location == "local":
        return 1
    return {"astra": 3, "sol": 2, "luna": 1, "terra": 0}.get(endpoint.model.lower().rsplit("-", 1)[-1])


def catalog(config) -> tuple[Node, ...]:
    routes = getattr(config, "routes", {})
    accounts = getattr(config, "accounts", {})
    nodes = []
    pools, devices, credentials = {}, {}, {}
    for name in sorted(set(config.role_bindings.values()) | routes.keys()):
        route = routes.get(name, Route())
        endpoint = getattr(config, name)
        tier = model_tier(endpoint)
        if tier is not None and "bracket" not in route.model_fields_set:
            route = route.model_copy(update={"bracket": tier})
        if endpoint.estimated_microusd_per_token:
            default = "metered"
        elif endpoint.protocol == "codex_app_server":
            default = "subscription"
        elif endpoint.inference_location == "local":
            default = "local"
        else:
            default = "metered"
        billing = route.billing or default
        if billing == "local" and endpoint.inference_location != "local":
            raise ValueError("Local billing requires declared local placement")
        if billing != "metered" and endpoint.estimated_microusd_per_token:
            raise ValueError("A priced endpoint must declare metered billing")
        account = route.account or name
        if accounts.get(account) and accounts[account].codex_plan and (
                billing != "subscription" or endpoint.protocol != "codex_app_server"
                or not endpoint.command or tuple(endpoint.command[1:]) != ("app-server",)
                or Path(endpoint.command[0]).name != "codex"):
            raise ValueError("Codex plan reads require the native codex app-server subscription")
        pool = route.pool or name
        if endpoint.inference_location == "local":
            # Plain profiles can bind multiple models to the same local
            # server. Keep each role, but count all sends against one pool.
            identity = endpoint.base_url.rstrip("/")
            shared = devices.setdefault(identity, pool)
            if (routes or accounts) and shared != pool:
                raise ValueError("Local endpoint aliases must use one physical pool")
            pool = shared
        if pools.setdefault(pool, endpoint.max_inflight) != endpoint.max_inflight:
            raise ValueError("Aliases must agree on physical pool capacity")
        if routes or accounts:
            if endpoint.api_key_env or endpoint.protocol == "codex_app_server":
                identity = endpoint.api_key_env or ("native", tuple(endpoint.command))
                if credentials.setdefault(identity, account) != account:
                    raise ValueError("Credential aliases must use one account")
        roles = [key for key, value in config.role_bindings.items() if value == name]
        alias = min(roles) if roles else "route-" + name
        if config.role_bindings.get(alias, name) != name:
            raise ValueError("Named route conflicts with a configured role")
        nodes.append(Node(name, endpoint, route, account, pool, accounts.get(account, Account()), billing, alias))
    return tuple(nodes)


def prepare_config(config: RuntimeConfig) -> RuntimeConfig:
    """Freeze all selectable roles before kernel open. Keep direct-mode objects intact."""
    aliases = dict(config.role_bindings)
    routes = dict(getattr(config, "routes", {}))
    changes = {"role_bindings": aliases}
    for node in catalog(config):
        aliases[node.alias] = node.name
        endpoint = node.endpoint
        # Managed attempts keep a single selected model. No counter egress before dispatch.
        if endpoint.retry_model or endpoint.input_token_count_path:
            endpoint = endpoint.model_copy(update={"retry_model": None, "input_token_count_path": None})
        if node.name in ("local", "cloud"):
            changes[node.name] = endpoint
        else:
            if pair := config.token_limits_for_binding(node.name):
                endpoint = endpoint.model_copy(update={
                    "max_context_tokens": pair.context_tokens,
                    "reserved_context_tokens": pair.context_tokens * endpoint.max_inflight,
                })
            routes[node.name] = node.route.model_copy(update={"endpoint": endpoint})
    if routes:
        changes["routes"] = routes
    return type(config).model_validate({**config.model_dump(), **changes},
                                       context={"resolve_environment_capacity": False})


def load_config(path) -> RoutingConfig:
    from ...cli import _config_text

    source = Path(path).resolve()
    config = RoutingConfig.model_validate_json(_config_text(source))
    return config.model_copy(update={
        "repository": str((source.parent / config.repository).resolve()),
        "state_directory": str((source.parent / config.state_directory).resolve()),
    })
