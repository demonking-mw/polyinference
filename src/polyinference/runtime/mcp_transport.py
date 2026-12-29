"""Passive MCP codec and bounded I/O. The broker authorizes each possible send."""

from __future__ import annotations

import asyncio
import json
import math
import os
import re
import signal
from enum import Enum
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from mcp import types as wire
from pydantic import ValidationError

from ..mcp_contracts import FRAME_BYTES, PROTOCOL_VERSION
from ..primitives import canonical, digest

HEADERS = {
    "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
    "Accept-Encoding": "identity",
}
RESULTS = {
    "initialize": wire.InitializeResult,
    "tools/list": wire.ListToolsResult,
    "tools/call": wire.CallToolResult,
    "ping": wire.EmptyResult,
}
JSON_TOKENS = re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]]', re.DOTALL)
SSE_NEWLINE = re.compile(rb"\r\n|[\r\n]")


class WireFailure(RuntimeError):
    """Wire behavior could not establish a matching terminal response."""


class SessionExpired(WireFailure):
    """The bound HTTP exchange was rejected because its session has expired."""


class RPCError:
    """A matching JSON-RPC error. Keep provider error strings out of diagnostics."""

    def __init__(self, code: int):
        self.code = code


class InvalidToolResult:
    """A matched synchronous tool reply. Never forward the rejected payload or SDK diagnostics."""


class CancelOutcome(Enum):
    """Terminal evidence for the notification alone, independent of the tool."""

    ACKNOWLEDGED = "cancel_notification_acknowledged"
    REJECTED = "cancel_notification_rejected_400"
    NOT_SENT = "cancel_notification_connect_failed"


def bounded_json(data: bytes):
    if len(data) > FRAME_BYTES:
        raise WireFailure("MCP frame exceeds the byte limit")
    depth = 0
    for token in JSON_TOKENS.finditer(data):
        if token[0] in (b"[", b"{"):
            depth += 1
            if depth > 32:
                raise WireFailure("MCP JSON exceeds the nesting limit")
        elif token[0] in (b"]", b"}"):
            depth -= 1

    def pairs(items):
        obj = dict(items)
        if len(obj) != len(items):
            raise ValueError("duplicate key")
        return obj

    def number(value):
        parsed = float(value)
        if not math.isfinite(parsed):
            raise ValueError("nonfinite number")
        return parsed

    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_float=number, parse_constant=number)
        canonical(value)  # Reject unpaired surrogates before creating a receipt.
    except (ValueError, RecursionError, OverflowError) as exc:
        raise WireFailure("Invalid MCP JSON") from exc
    return value


def encode(method: str, request_id: int | None = None, **params) -> bytes:
    if method == "initialize":
        message = wire.InitializeRequest(params=wire.InitializeRequestParams(
            protocolVersion=PROTOCOL_VERSION, capabilities=wire.ClientCapabilities(),
            clientInfo=wire.Implementation(name="polyinference", version="1"),
        ))
    elif method == "tools/list":
        message = wire.ListToolsRequest(params=wire.PaginatedRequestParams(**params) if params else None)
    elif method == "tools/call":
        message = wire.CallToolRequest(params=wire.CallToolRequestParams(**params))
    elif method == "ping":
        message = wire.PingRequest()
    elif method == "notifications/cancelled":
        message = wire.CancelledNotification(params=wire.CancelledNotificationParams(**params))
    elif method == "notifications/initialized":
        message = wire.InitializedNotification()
    else:
        raise ValueError("Unsupported outbound MCP method")
    body = message.model_dump(mode="json", by_alias=True, exclude_none=True)
    if method.startswith("notifications/"):
        frame = wire.JSONRPCNotification(jsonrpc="2.0", **body)
    else:
        frame = wire.JSONRPCRequest(jsonrpc="2.0", id=request_id, **body)
    return frame.model_dump_json(by_alias=True, exclude_none=True).encode()


def decode(data: bytes):
    obj = bounded_json(data)
    if not isinstance(obj, dict) or obj.get("jsonrpc") != "2.0":
        raise WireFailure("Invalid MCP JSON-RPC envelope")
    is_method = "method" in obj
    is_result, is_error = "result" in obj, "error" in obj
    if sum((is_method, is_result, is_error)) != 1:
        raise WireFailure("Ambiguous MCP JSON-RPC envelope")
    if is_method and not isinstance(obj["method"], str):
        raise WireFailure("Invalid MCP JSON-RPC method")
    if ("id" in obj and type(obj["id"]) not in (int, str)) or (not is_method and "id" not in obj):
        raise WireFailure("Invalid MCP JSON-RPC ID")
    try:
        message = wire.JSONRPCMessage.model_validate(obj, strict=True).root
    except ValidationError as exc:
        raise WireFailure("Invalid MCP JSON-RPC message") from exc
    return message


def bearer(reference):
    if reference is None:
        return {}
    token = os.environ.get(reference)
    if not token or any(ord(char) < 33 or ord(char) > 126 for char in token):
        raise ValueError("Configured MCP bearer credential is unavailable or invalid")
    return {"Authorization": f"Bearer {token}"}


def http_client(**headers):
    return httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=None, headers=headers)


async def body_chunks(response):
    if response.headers.get("content-encoding", "identity").lower() != "identity":
        raise WireFailure("MCP responses use identity content encoding")
    size = 0
    async for chunk in response.aiter_raw():
        size += len(chunk)
        if size > FRAME_BYTES:
            raise WireFailure("MCP response exceeds the byte limit")
        yield chunk


async def read_body(response):
    return b"".join([chunk async for chunk in body_chunks(response)])


async def sse_frames(response):
    pending = bytearray()
    data = []
    first = True
    ended_cr = False
    async for chunk in body_chunks(response):
        if ended_cr:
            chunk = chunk.removeprefix(b"\n")
        ended_cr = chunk.endswith(b"\r")
        cursor = 0
        for match in SSE_NEWLINE.finditer(chunk):
            pending.extend(chunk[cursor:match.start()])
            line = bytes(pending)
            pending.clear()
            cursor = match.end()
            if first:
                line = line.removeprefix(b"\xef\xbb\xbf")
                first = False
            if not line:
                if data and any(data):
                    yield b"\n".join(data)
                data.clear()
            elif line == b"data" or line.startswith(b"data:"):
                data.append(line[5:].removeprefix(b" "))
        pending.extend(chunk[cursor:])


class Session:
    """One invocation-owned child or HTTP client and its serial exchange state."""

    def __init__(self, profile, *, argv, executable_digest, generation):
        self.profile = profile
        self.argv, self.executable_digest = argv, executable_digest
        self.generation = generation
        self.client = self.child = self.directory = self.reader = self.stderr = None
        self.http_id = None
        self.lock = asyncio.Lock()
        self.inbox = None
        self.received = 0
        self.failed = False
        self.initialized = False
        self.catalog = None
        self.catalog_revision = 0

    async def start(self):
        if self.profile.transport == "http":
            self.client = http_client(**bearer(self.profile.bearer_env))
            return
        executable = Path(self.argv[0])
        if digest(executable.read_bytes()) != self.executable_digest:
            raise ValueError("Installed MCP executable differs from its runtime pin")
        env = {}
        for destination, reference in self.profile.env_from.items():
            if reference not in os.environ:
                raise ValueError("Configured MCP child credential is unavailable")
            env[destination] = os.environ[reference]
        self.directory = TemporaryDirectory(prefix="polyinference-mcp-")
        root = Path(self.directory.name)
        for key in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"):
            path = root / key.lower()
            path.mkdir()
            env[key] = str(path)
        self.child = await asyncio.create_subprocess_exec(
            *self.argv, cwd=root, env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, limit=FRAME_BYTES, start_new_session=True,
        )
        self.reader = asyncio.create_task(self._stdout())
        self.stderr = asyncio.create_task(self._drain_stderr())

    async def _drain_stderr(self):
        while await self.child.stderr.read(8192):
            pass  # Child diagnostics can contain credentials and tool inputs.

    async def _stdout(self):
        try:
            while True:
                line = await self.child.stdout.readuntil(b"\n")
                if self.inbox is not None:
                    self.received += len(line)
                    if self.received > FRAME_BYTES:
                        raise WireFailure("MCP stdio response exceeds the byte limit")
                message = decode(line)
                if self._notification(message):
                    continue
                if self.inbox is None:
                    raise WireFailure("Unexpected MCP message outside a stdio exchange")
                self.inbox.put_nowait(message)
        except (WireFailure, EOFError, ValueError, asyncio.QueueFull, asyncio.LimitOverrunError):
            self.failed = True
            if self.inbox is not None and not self.inbox.full():
                self.inbox.put_nowait(None)

    def _notification(self, message):
        if isinstance(message, wire.JSONRPCNotification):
            if message.method == "notifications/tools/list_changed":
                self.catalog = None
                self.catalog_revision += 1
            return True
        return False

    def _headers(self, *, initialize=False):
        headers = dict(HEADERS)
        if not initialize:
            headers["MCP-Protocol-Version"] = PROTOCOL_VERSION
            if self.http_id:
                headers["Mcp-Session-Id"] = self.http_id
        return headers

    async def exchange(self, method, request_id, body, authorize_aux):
        if self.failed:
            raise WireFailure("MCP session unavailable")
        if self.child is not None:
            return await self._stdio_exchange(method, request_id, body, authorize_aux)
        async with self.client.stream("POST", self.profile.url, content=body,
                                      headers=self._headers(initialize=method == "initialize")) as response:
            if response.status_code == 404 and self.http_id:
                raise SessionExpired("MCP HTTP session expired")
            if request_id is None:
                if response.status_code == 202 and not await read_body(response):
                    return None
                raise WireFailure("MCP notification was not acknowledged")
            if response.status_code >= 300:
                raise WireFailure("MCP HTTP exchange was rejected without a matching reply")
            content_type = response.headers.get("content-type", "").partition(";")[0].strip().lower()
            if content_type == "application/json":
                result = await self._result(decode(await read_body(response)), method, request_id, authorize_aux)
            elif content_type == "text/event-stream":
                result = None
                async for frame in sse_frames(response):
                    result = await self._result(decode(frame), method, request_id, authorize_aux)
                    if result is not None:
                        break
            else:
                raise WireFailure("Unexpected MCP HTTP content type")
            if result is None:
                raise WireFailure("MCP response ended before the matching reply")
            if isinstance(result, InvalidToolResult) and (
                response.status_code != 200 or response.headers.get("Mcp-Session-Id", self.http_id) != self.http_id
            ):
                raise WireFailure("Unconfirmed MCP tool response")
            if method == "initialize" and not isinstance(result, RPCError):
                session_id = response.headers.get("Mcp-Session-Id")
                if session_id is not None and (not 1 <= len(session_id) <= 256
                                               or any(not 33 <= ord(char) <= 126 for char in session_id)):
                    raise WireFailure("Invalid MCP HTTP session ID")
                self.http_id = session_id
            return result

    async def _stdio_exchange(self, method, request_id, body, authorize_aux):
        if request_id is not None:
            self.received = 0
            self.inbox = asyncio.Queue(maxsize=16)
        try:
            await self._write(body)
            while self.inbox is not None:
                message = await self.inbox.get()
                if message is None:
                    raise WireFailure("MCP stdio response closed or exceeded its limit")
                result = await self._result(message, method, request_id, authorize_aux)
                if result is not None:
                    return result
        finally:
            self.inbox = None

    async def _write(self, body):
        self.child.stdin.write(body + b"\n")
        await self.child.stdin.drain()

    async def http_cancel(self, body) -> CancelOutcome:
        request = self.client.build_request("POST", self.profile.url, content=body, headers=self._headers())
        try:
            response = await self.client.send(request, stream=True)
        except httpx.ConnectError:
            # The direct, non-retrying client failed to establish the connection.
            # Read/write failures and timeouts cannot establish non-delivery.
            return CancelOutcome.NOT_SENT
        try:
            if response.headers.get("Mcp-Session-Id", self.http_id) != self.http_id:
                raise WireFailure("MCP cancellation response has a conflicting session")
            if response.status_code == 400:
                await read_body(response)  # Require a complete, bounded rejection.
                return CancelOutcome.REJECTED
            if response.status_code == 202 and not await read_body(response):
                return CancelOutcome.ACKNOWLEDGED
            raise WireFailure("MCP cancellation delivery is unresolved")
        finally:
            await response.aclose()

    async def auxiliary(self, body):
        if self.child is not None:
            await self._write(body)
        else:
            async with self.client.stream("POST", self.profile.url, content=body, headers=self._headers()) as response:
                if response.status_code != 202 or await read_body(response):
                    raise WireFailure("MCP auxiliary message was not acknowledged")

    async def _result(self, message, method, request_id, authorize_aux):
        if self._notification(message):
            return None
        if isinstance(message, wire.JSONRPCRequest):
            if message.method == "ping":
                reply = wire.JSONRPCResponse(jsonrpc="2.0", id=message.id, result={})
            else:
                reply = wire.JSONRPCError(jsonrpc="2.0", id=message.id,
                                          error=wire.ErrorData(code=-32601, message="Method not found"))
            frame = reply.model_dump_json(by_alias=True, exclude_none=True).encode()
            authorize_aux(frame)
            await self.auxiliary(frame)
            return None
        if type(message.id) is not int or message.id != request_id:
            raise WireFailure("MCP reply ID does not match the admitted request")
        if isinstance(message, wire.JSONRPCError):
            return RPCError(message.error.code)
        result = message.result
        if method == "tools/call":
            meta = result.get("_meta")
            if ("task" in result or "taskId" in result or "inputRequests" in result
                    or (isinstance(meta, dict) and "io.modelcontextprotocol/related-task" in meta)):
                raise WireFailure("Asynchronous MCP tool replies are unsupported")
        try:
            return RESULTS[method].model_validate(result, strict=True)
        except ValidationError as exc:
            # A different method's result or a continuation cannot prove that
            # the admitted tool finished. Only recognize the synchronous shape.
            if (method == "tools/call" and "content" in result
                    and result.keys() <= {"content", "structuredContent", "isError", "_meta"}):
                return InvalidToolResult()
            raise WireFailure("MCP result did not match the expected method") from exc

    async def delete(self):
        async with self.client.stream("DELETE", self.profile.url, headers=self._headers()) as response:
            if response.status_code not in {200, 202, 204, 404, 405}:
                raise WireFailure("MCP HTTP session cleanup unresolved")

    async def close(self):
        if self.client:
            await self.client.aclose()
        for task in (self.reader, self.stderr):
            if task is not None:
                task.cancel()
        if self.reader or self.stderr:
            await asyncio.gather(*(task for task in (self.reader, self.stderr) if task), return_exceptions=True)
        if self.child:
            try:
                os.killpg(self.child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            # Drain stdout/stderr during reap even if the child filled a pipe.
            try:
                await asyncio.wait_for(self.child.communicate(), 2)
            except asyncio.TimeoutError:
                # A detached descendant may own a pipe. Local reap establishes
                # no remote settlement and the kernel shutdown remains bounded.
                return
        if self.directory:
            self.directory.cleanup()
