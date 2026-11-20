"""Configuration and agent-visible values for the optional MCP tools feature."""

from __future__ import annotations

import ipaddress
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, JsonValue, model_validator

from .contracts import ArtifactRef, Identifier, OperationResult, Wire

MCP_FEATURE = "runtime/mcp-tools"
PROTOCOL_VERSION = "2025-11-25"
ARGUMENT_BYTES = 64 * 1024
FRAME_BYTES = 1024 * 1024
EXCERPT_BYTES = 8192
CHUNK_BYTES = 32 * 1024
CLASSIFICATION_RANK = {"public": 0, "project": 1, "restricted": 2}

Classification = Literal["public", "project", "restricted"]
ToolName = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")]
EnvironmentName = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")]
RESERVED_TOOLS = frozenset({
    "operations.status", "operations.wait", "operations.cancel",
    "artifacts.put", "artifacts.read", "repository.select_branch",
    "workspace.commit", "workspace.retain", "records.publish",
})


def classification_max(*labels: Classification) -> Classification:
    return max(labels, key=CLASSIFICATION_RANK.__getitem__, default="restricted")


def excerpt(text: str, limit: int = EXCERPT_BYTES) -> str:
    raw = text.encode()
    if len(raw) <= limit:
        return text
    marker = b"\n[truncated]"[:limit]
    return raw[:limit - len(marker)].decode(errors="ignore") + marker.decode()


def destination(url: str, *, loopback: bool = False) -> None:
    value = urlsplit(url)
    # Reject URL components that could inject credentials or change request routing.
    if (not value.hostname or value.username is not None or value.password is not None
            or value.fragment or value.query or value.port == 0 or "\\" in url
            or any(char.isspace() or ord(char) < 32 for char in url)):
        raise ValueError("MCP endpoint must be a fixed URL without credentials, query or fragment")
    if value.scheme == "https":
        return
    if loopback and value.scheme == "http":
        try:
            if ipaddress.ip_address(value.hostname).is_loopback:
                return
        except ValueError:
            pass
    raise ValueError("MCP HTTP endpoints require HTTPS or explicit fixture loopback")


class StatusEndpoint(Wire):
    url: str
    pool: ToolName
    capacity: Annotated[int, Field(ge=1, le=32, strict=True)] = 1
    principal: Identifier
    bearer_env: EnvironmentName | None = None


class MCPServer(Wire):
    transport: Literal["stdio", "http"]
    argv: list[str] = Field(default_factory=list, max_length=128)
    env_from: dict[EnvironmentName, EnvironmentName] = Field(default_factory=dict)
    url: str | None = None
    bearer_env: EnvironmentName | None = None
    pool: ToolName
    capacity: Annotated[int, Field(ge=1, le=32, strict=True)] = 1
    principal: Identifier
    status: StatusEndpoint | None = None

    @model_validator(mode="after")
    def transport_shape(self):
        if self.transport == "stdio":
            if not self.argv or self.url is not None or self.bearer_env is not None:
                raise ValueError("A stdio MCP profile requires argv and uses env_from")
            if any(not arg or "\x00" in arg for arg in self.argv):
                raise ValueError("Invalid MCP argv")
            if self.env_from.keys() & {"HOME", "TMPDIR", "TEMP", "TMP", "XDG_CACHE_HOME", "XDG_CONFIG_HOME",
                                      "XDG_DATA_HOME", "XDG_STATE_HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"}:
                raise ValueError("The MCP broker owns private child directories")
        elif not self.url or self.argv or self.env_from:
            raise ValueError("An HTTP MCP profile requires url and uses bearer_env")
        return self


class MCPTool(Wire):
    server: ToolName
    remote: Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,128}$")]
    version: Annotated[int, Field(ge=1, strict=True)]
    description: str = Field(default="", max_length=2048)
    effect_class: Literal["read", "external_write"]
    max_classification: Classification
    result_classification: Classification = "public"
    input_schema: dict[str, JsonValue]
    output_schema: dict[str, JsonValue] | None = None
    idempotency_field: Identifier | None = None

    @model_validator(mode="after")
    def write_identity(self):
        if (self.effect_class == "external_write") != (self.idempotency_field is not None):
            raise ValueError("Exactly external writes require an idempotency_field")
        return self


class MCPConfig(Wire):
    servers: dict[ToolName, MCPServer] = Field(default_factory=dict)
    tools: dict[ToolName, MCPTool] = Field(default_factory=dict)
    fixture_loopback: bool = False

    @model_validator(mode="after")
    def topology(self):
        if self.tools.keys() & RESERVED_TOOLS:
            raise ValueError("MCP alias collides with a reserved OS capability")
        capacities = {}
        endpoints = {}
        for profile in self.servers.values():
            for target in (profile, profile.status):
                if target is None:
                    continue
                if capacities.setdefault(target.pool, target.capacity) != target.capacity:
                    raise ValueError("MCP profiles sharing a pool must use the same capacity")
                if target.url:
                    destination(target.url, loopback=self.fixture_loopback)
                    if endpoints.setdefault(target.url, target.pool) != target.pool:
                        raise ValueError("One MCP endpoint URL must use one physical pool")
            if self.fixture_loopback:
                for target in (profile, profile.status):
                    if target and getattr(target, "bearer_env", None) and urlsplit(target.url).scheme == "http":
                        raise ValueError("Fixture loopback uses no bearer credentials")
        if any(tool.server not in self.servers for tool in self.tools.values()):
            raise ValueError("MCP tool references an unknown server")
        return self


class ToolEgress(Wire):
    server: ToolName
    principal: Identifier
    max_classification: Classification


class VerifiedToolEvidence(Wire):
    """Only a trusted reconciliation adapter may construct this conclusion."""

    effects: Literal["none", "known", "unknown"]
    result: dict[str, JsonValue] | None = None
    remote_ref: Identifier | None = None
    failure_code: Identifier | None = None


class ObservationRef(Wire):
    operation_id: Identifier
    receipt_ref: Identifier
    full_ref: ArtifactRef
    excerpt_ref: ArtifactRef
    classification: Classification


class ToolFailure(RuntimeError):
    pass


class ToolObservation(Wire):
    operation_id: Identifier
    state: Literal["prepared", "submitting", "active", "uncertain", "succeeded", "failed", "cancelled", "denied"]
    execution_termination: Literal["not_started", "active", "confirmed_stopped", "unknown"]
    effects: Literal["none", "known", "unknown"]
    structured: JsonValue = None
    text: list[str] = Field(default_factory=list)
    artifact_refs: list[ArtifactRef] = Field(default_factory=list)
    classification: Classification
    receipt_ref: Identifier | None = None
    error_code: Identifier | None = None
    observation: ObservationRef | None = None

    @classmethod
    def from_result(cls, result: OperationResult, classification: Classification, **values):
        return cls(operation_id=result.operation_id, state=result.state, effects=result.effects,
                   execution_termination=result.execution_termination, classification=classification,
                   receipt_ref=result.record_id, error_code=result.error.code if result.error else None,
                   artifact_refs=result.output_refs, **values)

    def raise_for_failure(self):
        if self.state != "succeeded" or self.error_code:
            raise ToolFailure(f"{self.operation_id}: {self.state} ({self.error_code or 'incomplete'})")

    def as_observation_ref(self, max_bytes: int = EXCERPT_BYTES) -> ObservationRef:
        self.raise_for_failure()
        if not self.observation or self.observation.excerpt_ref.size_bytes > max_bytes:
            raise ValueError("No retained tool excerpt within the requested limit")
        return self.observation
