"""Endpoint clients. Raw generation and native agent jobs are distinct protocols."""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

from ..os_config import DEFAULT_TUNING, default
from .inference_stream import CompletionStream, SSEDecoder, StreamFault


async def terminal_call(awaitable, timeout):
    """Cancel a trusted adapter and retrieve its terminal evidence before settling.

    Unlike cancelling wait_for's child implicitly, this also retrieves an adapter
    exception raised while handling cancellation (including on Python 3.10).
    Ordinary HTTP/native dispatch keeps its existing invocation path.
    """
    task = asyncio.create_task(awaitable)
    try:
        return await asyncio.wait_for(asyncio.shield(task), timeout)
    except (asyncio.CancelledError, asyncio.TimeoutError) as interrupted:
        task.cancel()
        try:
            return await task
        except asyncio.CancelledError:
            raise interrupted


class EndpointError(RuntimeError):
    pass


def _exhausted_quota(detail):
    for key in ("code", "type"):
        if detail.get(key) in ("insufficient_quota", "billing_hard_limit_reached"):
            return detail[key]
    return None


def _provider_failure(detail):
    """Only supplied error fields can authorize a provider retry."""
    if exhausted := _exhausted_quota(detail):
        return "quota_exhausted", exhausted
    codes = (detail.get("code"), detail.get("type"))
    for code in codes:
        if code in ("rate_limit_error", "rate_limit_exceeded"):
            return "rate_limit", code
        if code in ("overloaded_error", "api_error", "server_error"):
            return "service_unavailable", code
    return "request_rejected", codes[0] or codes[1]


def model_unavailable(message, code=None, status=None):
    """Classify provider diagnostics, never generated model response text."""
    text = str(message or "").lower()
    if isinstance(code, dict):
        detail = next((code[key] for key in ("httpConnectionFailed", "responseStreamConnectionFailed",
            "responseStreamDisconnected", "responseTooManyFailedAttempts") if key in code), {})
        status = detail.get("httpStatusCode") if isinstance(detail, dict) else None
        if not isinstance(status, int):
            return False
        code = ""
    code = str(code or "").lower()
    if status in {401, 403} or code in {"unauthorized", "badrequest", "contextwindowexceeded",
            "sessionbudgetexceeded", "usagelimitexceeded", "cyberpolicy", "misalignmentpolicyviolation",
            "toomanydenials", "sandboxerror", "billing_hard_limit_reached"}:
        return False
    if any(word in text + " " + code for word in ("quota", "permission", "unauthorized", "authentication",
                                                  "api key", "not found", "does not exist", "access denied")):
        return False
    return (isinstance(status, int) and (status == 429 or status >= 500)) or code in {
        "model_unavailable", "modelunavailable", "model_capacity_exceeded", "model_not_available",
        "flexunavailable", "serveroverloaded", "internalservererror", "ratelimitexceeded"} or (
        "model" in text and any(word in text for word in ("at capacity", "unavailable", "not available")))


class ProviderError(EndpointError):
    """A known rejection, with bounded diagnostics kept separately from log text."""

    def __init__(self, message, *, category, status=None, provider_code=None,
                 provider_message=None, request_id=None, retry_after_ms=None, submitted=True):
        super().__init__(message)
        self.diagnostics = {
            "category": category, "http_status": status, "provider_code": provider_code,
            "provider_message": provider_message, "request_id": request_id,
            "retry_after_ms": retry_after_ms, "submitted": submitted,
            "fault_scope": ({"invalid_request": "input", "authentication": "account", "permission": "account",
                             "rate_limit": "account", "quota_exhausted": "account",
                             "service_unavailable": "endpoint", "connection": "endpoint",
                             "admission": "resource"}
                            .get(category, "operation")),
        }
        self.retryable = category in {"rate_limit", "service_unavailable", "model_unavailable", "connection", "admission"}


class ModelResponseError(EndpointError):
    """A received but unusable response; retain facts without hidden reasoning."""

    retryable = True

    def __init__(self, message, response, diagnostics):
        super().__init__(message)
        self.response = {**response, "error": message}
        self.diagnostics = diagnostics
        if diagnostics.get("reason") in {"refusal", "quota_exhausted", "request_rejected"} or diagnostics.get("stop_reason") in {
            "refusal", "content_filter", "SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "RECITATION", "cancelled",
        }:
            self.retryable = False


class UnknownExecution(EndpointError):
    """The transport ended without proof the provider stopped."""

    def __init__(self, message, *, cause=None, stage=None):
        super().__init__(message)
        self.diagnostics = {"category": "unknown_execution", "cause": cause or "unknown",
                            "stage": stage or "unknown", "submitted": True}



class IncompleteGeneration(EndpointError):
    """A confirmed output-limit stop; partial text is an observation, never an action."""

    retryable = True

    def __init__(self, response, stop_reason, max_output):
        limit = f"{max_output}-token limit" if max_output is not None else "response boundary"
        super().__init__(f"Model output reached its {limit} ({stop_reason}); "
                         "retry with a smaller response")
        self.response = {**response, "incomplete": True, "stop_reason": stop_reason,
                         "max_output_tokens": max_output, "error": str(self)}
        self.diagnostics = {"category": "output_limit", "stop_reason": stop_reason,
                            "max_output_tokens": max_output, "provider_id": response.get("provider_id")}


class CompletedBudgetExceeded(EndpointError):
    """Complete output with reported usage above a local allowance, not truncation."""

    retryable = False

    def __init__(self, response, maximum, *, scope):
        super().__init__(f"Completed inference exceeded the local {maximum}-token output budget ({scope})")
        self.response = {**response, "incomplete": False, "budget_exceeded": True,
                         "completion": {**response.get("completion", {}), "final_response_complete": True,
                                        "usage_scope": scope}}
        self.diagnostics = {"category": "budget_violation", "usage_scope": scope,
                            "max_output_tokens": maximum, "provider_id": response.get("provider_id"),
                            "final_response_complete": True}


def recovered_limit_error(response, max_output, max_bytes):
    """Validate an already completed reply without granting another call."""
    usage = response.get("usage") or {}
    emitted = usage.get("output_tokens", usage.get("completion_tokens", usage.get("outputTokens")))
    if max_output is not None and type(emitted) is int and emitted > max_output:
        return CompletedBudgetExceeded(response, max_output, scope="provider_response")
    if len(response["text"].encode()) > max_bytes:
        return IncompleteGeneration(response, "response_byte_limit", max_output)
    return None


@dataclass(eq=False)
class _AdmissionTicket:
    sequence: int
    lane: int
    tokens: int
    deadline: float | None
    bypasses: int = 0


class Admission:
    """Fit requests across alternating lanes while bounding token-fit bypasses."""

    _BYPASS_LIMIT = 3

    def __init__(self, limit, token_limit, records=None, name="local", max_queued=default("RuntimeConfig", "max_queued_operations")):
        self.limit, self.token_limit = limit, token_limit
        self.records, self.name, self.max_queued = records, name, max_queued
        self.active = self.tokens = 0
        self.queues = [deque(), deque()]
        self.next_lane = 0
        self.sequence = 0
        self.fenced = False
        self.condition = asyncio.Condition()

    def restore(self):
        """Unknown remote work still occupies capacity after coordinator restart."""
        self.active = self.tokens = 0
        if not self.records:
            return
        for key, revision, body in self.records.scan("reservation/" + self.name + "/"):
            if body["state"] == "waiting":
                self.records.compare_and_publish({key: revision}, {key: {**body, "state": "interrupted"}})
                continue
            if body["state"] != "held":
                continue
            effect = self.records.get("effect/" + body["operation_id"])
            if not effect:
                index = self.records.get("inference-attempt-index/" + body["operation_id"])
                if index:
                    effect = self.records.get(index[1]["record_ref"])
            result = effect[1].get("result") if effect else None
            settled = result and result["execution_termination"] != "unknown" and result["effects"] != "unknown"
            if effect and (settled or effect[1]["state"] == "prepared"):
                self.records.compare_and_publish({key: revision}, {key: {**body, "state": "released"}})
            else:
                self.active += 1
                self.tokens += body["tokens"]

    def snapshot(self):
        return {
            "limit": self.limit,
            "active": self.active,
            "reserved_tokens": self.tokens,
            "token_limit": self.token_limit,
            "ordinary_waiters": len(self.queues[0]),
            "finishing_waiters": len(self.queues[1]),
        }

    def _live(self, ticket):
        return ticket.deadline is None or ticket.deadline > asyncio.get_running_loop().time()

    def _fits(self, ticket):
        return self.token_limit is None or self.tokens + ticket.tokens <= self.token_limit

    def _front(self):
        if self.fenced or self.active >= self.limit:
            return None
        protected = min(
            (ticket for lane in self.queues for ticket in lane
             if ticket.bypasses >= self._BYPASS_LIMIT and self._live(ticket)),
            key=lambda ticket: ticket.sequence, default=None,
        )
        if protected is not None:
            if self._fits(protected):
                return protected
            # If protected demand does not fit, all currently free tokens
            # belong to its drain, including when multiple slots are free.
            return next((ticket for lane in (self.next_lane, 1 - self.next_lane)
                         for ticket in self.queues[lane]
                         if ticket.tokens == 0 and self.active + 1 < self.limit and self._live(ticket)), None)
        return next((ticket for lane in (self.next_lane, 1 - self.next_lane)
                     for ticket in self.queues[lane] if self._live(ticket) and self._fits(ticket)), None)

    def reservation_key(self, operation_id):
        return "reservation/" + self.name + "/" + operation_id

    def _publish(self, key, expected, body, *, release=False):
        try:
            self.records.compare_and_publish({key: expected}, {key: body})
        except Exception:
            try:
                current = self.records.get(key)
            except Exception:
                self.fenced = True
                raise
            if current == (expected + 1, body):
                return
            if release or (current[0] if current else 0) != expected:
                self.fenced = True
            raise

    def _record(self, operation_id, state, *, previous=None, **fields):
        if not self.records or not operation_id:
            return None
        key = self.reservation_key(operation_id)
        saved = self.records.get(key)
        if previous is not None and (not saved or (saved[0], saved[1]["state"]) != previous):
            self.fenced = True
            raise EndpointError("Inference reservation changed before transition")
        if state == "waiting" and saved and saved[1]["state"] in {"waiting", "held"}:
            raise EndpointError("Inference attempt already owns a reservation")
        revision = saved[0] if saved else 0
        body = {**(saved[1] if saved else {}), "operation_id": operation_id, "state": state, **fields}
        self._publish(key, revision, body, release=state == "released")
        return revision + 1

    def release_committed(self, tokens):
        self.active -= 1
        self.tokens -= tokens
        self.condition.notify_all()

    async def release_unsubmitted(self, operation_id):
        """Only the dispatcher can establish that no provider submission occurred."""
        await self.release_settled(operation_id)

    async def release_settled(self, operation_id):
        """Release one reservation after the OS establishes its disposition."""
        if not self.records:
            return
        async with self.condition:
            key = self.reservation_key(operation_id)
            saved = self.records.get(key)
            if saved and saved[1]["state"] == "held":
                self._publish(key, saved[0], {**saved[1], "state": "released"}, release=True)
                self.release_committed(saved[1]["tokens"])

    @asynccontextmanager
    async def reserve(self, tokens, finishing=False, operation_id=None, timeout=None, process_id=None,
                      *, kernel_settlement=False):
        if tokens < 0 or self.token_limit is not None and tokens > self.token_limit:
            raise EndpointError("Context cannot fit configured token reservation")
        loop = asyncio.get_running_loop()
        deadline = None if timeout is None else loop.time() + timeout
        lane = int(finishing)
        async with self.condition:
            if sum(map(len, self.queues)) >= self.max_queued:
                raise ProviderError("Inference admission queue is full", category="admission", submitted=False)
            self.sequence += 1
            ticket = _AdmissionTicket(self.sequence, lane, tokens, deadline)
            waiting = None
            try:
                waiting = self._record(
                    operation_id, "waiting", tokens=tokens, process_id=process_id,
                    lane="finishing" if finishing else "ordinary",
                    queued_at=datetime.now(timezone.utc).isoformat(),
                )
                self.queues[lane].append(ticket)
                self.condition.notify_all()
                try:
                    remaining = None if deadline is None else max(0, deadline - loop.time())
                    await asyncio.wait_for(self.condition.wait_for(lambda: self._front() is ticket), remaining)
                except asyncio.TimeoutError as exc:
                    raise EndpointError("Admission deadline expired before submission") from exc
                held = self._record(operation_id, "held", previous=(waiting, "waiting"),
                                    admitted_at=datetime.now(timezone.utc).isoformat())
                for queue in self.queues:
                    for older in queue:
                        if older.sequence < ticket.sequence and self._live(older) and not self._fits(older):
                            older.bypasses = min(older.bypasses + 1, self._BYPASS_LIMIT)
                self.queues[lane].remove(ticket)
                self.next_lane = 1 - lane
                self.active += 1
                self.tokens += tokens
                self.condition.notify_all()
            except BaseException:
                if ticket in self.queues[lane]:
                    self.queues[lane].remove(ticket)
                self.condition.notify_all()
                if waiting is not None and not self.fenced:
                    self._record(operation_id, "withdrawn", previous=(waiting, "waiting"),
                                 released_at=datetime.now(timezone.utc).isoformat())
                raise
        known_end = True
        try:
            yield
        except (UnknownExecution, asyncio.TimeoutError, asyncio.CancelledError):
            known_end = False
            raise
        finally:
            if known_end and not kernel_settlement:
                async with self.condition:
                    self._record(operation_id, "released", previous=(held, "held"),
                                 released_at=datetime.now(timezone.utc).isoformat())
                    self.release_committed(tokens)


class HTTPInference:
    def __init__(self, endpoint, client=None, *, tuning=None):
        self.tuning = tuning or DEFAULT_TUNING
        self.endpoint = endpoint
        self.secrets = []
        self.output_cap = default("RuntimeConfig", "max_model_response_bytes")
        self.output_token_limit = default("Limits", "max_output_tokens_per_call")
        self.require_completion_metadata = default("InferenceSafety", "require_completion_metadata")
        headers = {"anthropic-version": self.tuning.anthropic_version} if endpoint.protocol == "anthropic" else {}
        if endpoint.api_key_env:
            key = os.environ.get(endpoint.api_key_env)
            if not key:
                raise EndpointError(f"Missing credential environment variable: {endpoint.api_key_env}")
            self.secrets.append(key)
            if endpoint.protocol == "anthropic":
                headers["x-api-key"] = key
            elif endpoint.protocol == "gemini":
                headers["x-goog-api-key"] = key
            else:
                headers["Authorization"] = f"Bearer {key}"
        self.client = client or httpx.AsyncClient(
            timeout=endpoint.timeout_seconds,
            headers=headers,
            follow_redirects=False,
            trust_env=self.tuning.http_trust_environment,
            # HTTPX's default transport has zero retries. Let the client build
            # transports so trust_env also controls environment proxy routing.
            limits=httpx.Limits(max_connections=self.tuning.http_max_connections,
                               max_keepalive_connections=self.tuning.http_max_keepalive_connections,
                               keepalive_expiry=self.tuning.http_keepalive_expiry_seconds),
        )

    def validate_messages(self, messages):
        if self.endpoint.protocol == "anthropic":
            turns = [m for m in messages if m["role"] != "system"]
            if turns and turns[-1]["role"] != "user":
                raise ProviderError(
                    "Anthropic model queries require a final user turn; assistant prefill is not supported",
                    category="invalid_request", provider_code="assistant_prefill", submitted=False,
                )

    def sanitize(self, value):
        if not isinstance(value, str):
            return None
        for secret in self.secrets:
            value = value.replace(secret, "[redacted]")
        value = re.sub(r"(?i)(bearer\s+|sk-)[A-Za-z0-9._-]+", "[redacted]", value)
        value = re.sub(r"(?i)((?:api[_-]?key|authorization|token|password)\s*[=:]\s*)\S+", r"\1[redacted]", value)
        return " ".join(value.split())[:self.tuning.http_error_chars]

    async def rejected(self, response):
        chunks, size = [], 0
        async for chunk in response.aiter_bytes():
            size += len(chunk)
            if size > self.tuning.http_error_body_bytes:
                break
            chunks.append(chunk)
        try:
            body = json.loads(b"".join(chunks))
            detail = body.get("error", {}) if isinstance(body, dict) else {}
            if not isinstance(detail, dict):
                detail = {}
        except (ValueError, UnicodeError):
            detail = {}
        status = response.status_code
        detail_message = str(detail.get("message", "")).lower()
        category = ({400: "invalid_request", 401: "authentication", 403: "permission", 429: "rate_limit"}
                    .get(status, "service_unavailable" if status >= 500 else "request_rejected"))
        if status not in {401,403} and model_unavailable(detail_message, detail.get("code") or detail.get("type")):
            category = "model_unavailable"
        code = detail.get("type") or detail.get("code")
        if status == 429 and (exhausted := _exhausted_quota(detail)):
            category, code = "quota_exhausted", exhausted
        if status in {400, 413, 422} and any(t in detail_message for t in ("context length", "context window", "too many tokens", "prompt is too long")):
            category = "input_overflow"
        retry_after = None
        try:
            retry_after = max(0, min(int(float(response.headers.get("retry-after", "")) * 1000), self.tuning.http_retry_after_max_ms))
        except (ValueError, OverflowError):
            try:
                retry_after = max(0, min(int((parsedate_to_datetime(response.headers["retry-after"])
                                             - datetime.now(timezone.utc)).total_seconds() * 1000), self.tuning.http_retry_after_max_ms))
            except (KeyError, ValueError, TypeError, OverflowError):
                pass
        return ProviderError(
            f"Endpoint HTTP {status}", category=category, status=status,
            provider_code=self.sanitize(code),
            provider_message=self.sanitize(detail.get("message")),
            request_id=self.sanitize(response.headers.get("request-id") or response.headers.get("x-request-id")),
            retry_after_ms=retry_after,
        )

    def prepare(self, messages, max_output, response_schema=None, *, temperature=None):
        self.validate_messages(messages)
        endpoint = self.endpoint
        if endpoint.protocol == "gemini":
            path = "/models/" + endpoint.model.removeprefix("models/") + ":generateContent"
            payload = {
                "contents": [
                    {
                        "role": "model" if m["role"] == "assistant" else "user",
                        "parts": [{"text": m["content"]}],
                    }
                    for m in messages
                    if m["role"] != "system"
                ],
                "systemInstruction": {
                    "parts": [{"text": m["content"]} for m in messages if m["role"] == "system"]
                },
                "generationConfig": {"maxOutputTokens": max_output, "responseMimeType": "application/json"},
            }
            if not payload["contents"]:
                payload["contents"] = [
                    {"role": "user", "parts": [{"text": "Follow the application instructions."}]}
                ]
        elif endpoint.protocol == "anthropic":
            path = "/messages"
            payload = {
                "model": endpoint.model,
                "max_tokens": max_output,
                "system": "\n\n".join(m["content"] for m in messages if m["role"] == "system"),
                "messages": [m for m in messages if m["role"] != "system"],
                "stream": False,
            }
            if not payload["messages"]:
                payload["messages"] = [{"role": "user", "content": "Follow the application instructions."}]
        elif endpoint.protocol == "responses":
            path = "/responses"
            payload = {"model": endpoint.model, "input": messages, "max_output_tokens": max_output}
        else:
            path = "/chat/completions"
            payload = {
                "model": endpoint.model,
                "messages": messages,
                "max_tokens": max_output,
                "stream": False,
            }
        if budget := endpoint.reasoning_budget_for(max_output):
            payload["reasoning_budget_tokens"] = budget
        if max_output is None:
            # Native/cloud callers delegate per-call token policy to the provider.
            payload.pop("max_tokens", None)
            payload.pop("max_output_tokens", None)
            if endpoint.protocol == "gemini":
                payload["generationConfig"].pop("maxOutputTokens", None)
        if temperature is not None:
            if not endpoint.supports_temperature:
                raise EndpointError("Endpoint does not support the requested temperature")
            if endpoint.protocol == "gemini":
                payload["generationConfig"]["temperature"] = temperature
            else:
                payload["temperature"] = temperature
        lifecycle = endpoint.lifecycle
        if lifecycle and lifecycle.transport == "sse":
            if endpoint.protocol not in {"anthropic", "chat", "responses"}:
                raise ProviderError("This adapter has no SSE support; select buffered transport explicitly",
                                    category="invalid_request", submitted=False)
            payload["stream"] = True
            if endpoint.protocol == "chat":
                payload["stream_options"] = {"include_usage": True}
        return {"path": path, "payload": payload}

    async def count_input(self, prepared):
        """Opt-in same-provider counting route; no generation or tool invocation."""
        path = self.endpoint.input_token_count_path
        if not path:
            return None
        async with self.client.stream("POST", self.endpoint.base_url.rstrip("/") + path,
                                      json=prepared["payload"]) as response:
            if response.status_code != 200:
                raise EndpointError(f"Input counter HTTP {response.status_code}")
            raw = bytearray()
            async for chunk in response.aiter_bytes():
                raw.extend(chunk)
                if len(raw) > min(self.output_cap, self.tuning.http_counter_body_bytes):
                    raise EndpointError("Input counter response exceeds its byte bound")
            count = json.loads(raw).get("input_tokens")
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise EndpointError("Input counter must return a nonnegative integer input_tokens")
            return {"tokens": count, "provenance": "provider_reported",
                    "tokenizer_ref": self.endpoint.model + ":" + path}

    async def recover_operation(self, request, retained):
        """Retrieve a Responses operation only when its actual response ID survived."""
        provider = retained.get("provider") or {}
        response_id = provider.get("response_id")
        if self.endpoint.protocol != "responses" or not isinstance(response_id, str):
            return None
        from urllib.parse import quote

        url = self.endpoint.base_url.rstrip("/") + "/responses/" + quote(response_id, safe="")
        while True:
            async with self.client.stream("GET", url) as response:
                if response.status_code >= 400:
                    # A failed status lookup says nothing about the original work.
                    raise EndpointError("The provider could not retrieve the previous response")
                chunks, size = [], 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > self.output_cap:
                        raise EndpointError("The recovered response exceeds the transport limit")
                    chunks.append(chunk)
            body = json.loads(b"".join(chunks))
            if not isinstance(body, dict) or body.get("id") != response_id:
                raise EndpointError("The recovered response identity does not match")
            if body.get("status") in {"queued", "in_progress"}:
                await asyncio.sleep(self.tuning.http_recovery_poll_seconds)
                continue
            if body.get("status") not in {"completed", "failed", "cancelled", "incomplete"}:
                raise EndpointError("The provider did not establish the previous response's final state")
            return self.normalize(body, self.output_token_limit, response)

    async def generate(self, messages, max_output, response_schema=None, *, prepared=None,
                       observer=None, progress=None, temperature=None, enforce_timeout=True):
        endpoint = self.endpoint
        wire = prepared or self.prepare(messages, max_output, response_schema, temperature=temperature)
        lifecycle = endpoint.lifecycle if enforce_timeout else None
        streaming = bool(wire["payload"].get("stream"))
        started = time.monotonic()
        last_output = None
        last_report = None
        observed_id = None
        stage = "first_output" if streaming else "buffered"
        stream = CompletionStream(endpoint.protocol) if streaming else None

        async def report(state, **facts):
            nonlocal last_report
            current = time.monotonic()
            if state == "receiving" and last_report is not None and current - last_report < self.tuning.http_progress_interval_seconds:
                return
            last_report = current
            if progress:
                try:
                    await progress({"state": state, "elapsed_seconds": round(time.monotonic() - started, self.tuning.progress_time_decimals),
                                    "last_output_seconds": round(last_output - started, self.tuning.progress_time_decimals) if last_output else None,
                                    **facts})
                except Exception:
                    pass  # Diagnostic observers cannot alter execution certainty.

        async def remember_provider(response_id):
            nonlocal observed_id
            if observer and endpoint.protocol == "responses" and response_id and response_id != observed_id:
                try:
                    await observer({"response_id": response_id})
                    observed_id = response_id
                except Exception:
                    pass  # Losing the handle is not evidence of a stopped provider.

        async def read_body(response):
            nonlocal last_output, stage
            chunks, size = [], 0
            decoder = SSEDecoder() if streaming else None
            iterator = response.aiter_bytes().__aiter__()
            while True:
                total_remaining = lifecycle.total_seconds - (time.monotonic() - started) if lifecycle else None
                if total_remaining is not None and total_remaining <= 0:
                    stage = "total"
                    raise asyncio.TimeoutError()
                if streaming and lifecycle:
                    cutoff = ((last_output + lifecycle.idle_seconds) if last_output is not None
                              else started + lifecycle.first_output_seconds)
                    stage = "output_idle" if last_output is not None else "first_output"
                    remaining = min(cutoff - time.monotonic(), total_remaining)
                    if remaining <= 0:
                        raise asyncio.TimeoutError()
                else:
                    remaining = total_remaining
                try:
                    chunk = await asyncio.wait_for(iterator.__anext__(), remaining)
                except StopAsyncIteration:
                    break
                size += len(chunk)
                if size > self.output_cap:
                    raise UnknownExecution("Endpoint response exceeded transport output cap",
                                           cause="output_cap", stage=stage)
                if not streaming:
                    chunks.append(chunk)
                    continue
                for data in decoder.feed(chunk):
                    meaningful = stream.accept(data)
                    if meaningful:
                        last_output = time.monotonic()
                    await remember_provider(stream.provider_id)
                    if meaningful or stream.terminal:
                        await report("receiving" if meaningful else "terminal", bytes_received=size,
                                     provider_id=self.sanitize(stream.provider_id))
                    if stream.terminal:
                        break
                if stream.terminal:
                    break
            if streaming:
                decoder.feed(b"", final=True)
                if not stream.terminal:
                    raise UnknownExecution("Stream ended without a terminal event",
                                           cause="missing_terminal", stage=stage)
                if stream.refused:
                    raise self.response_error("Provider declined the request", stream.body, response, "refusal")
                if stream.error is not None:
                    category, code = _provider_failure(stream.error)
                    raise ProviderError("Provider stream ended with an error", category=category,
                                        provider_code=self.sanitize(code),
                                        provider_message=self.sanitize(stream.error.get("message")))
                return stream.body
            try:
                return json.loads(b"".join(chunks))
            except (ValueError, UnicodeError) as exc:
                raise self.response_error("Endpoint returned invalid JSON", {}, response, "invalid_json") from exc

        try:
            await report("waiting_first_output" if streaming else "waiting_buffered_response")
            options = {} if enforce_timeout else {"timeout": None}
            if lifecycle:
                options["timeout"] = httpx.Timeout(connect=lifecycle.connect_seconds,
                    pool=lifecycle.connect_seconds, write=lifecycle.connect_seconds,
                    read=None if streaming else lifecycle.total_seconds)
            manager = self.client.stream("POST", endpoint.base_url.rstrip("/") + wire["path"],
                                         json=wire["payload"], **options)
            header_timeout = min(lifecycle.first_output_seconds, lifecycle.total_seconds) if lifecycle and streaming else (
                lifecycle.total_seconds if lifecycle else None)
            response = await asyncio.wait_for(manager.__aenter__(), header_timeout)
            try:
                if response.status_code >= 400:
                    raise await self.rejected(response)
                if streaming and "text/event-stream" not in response.headers.get("content-type", ""):
                    raise UnknownExecution("Requested SSE but received a different content type",
                                           cause="stream_protocol", stage=stage)
                body = await read_body(response)
            finally:
                await manager.__aexit__(None, None, None)

        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as exc:
            raise ProviderError("Endpoint connection failed before submission", category="connection",
                                submitted=False) from exc
        except (StreamFault, ValueError, UnicodeError, KeyError, TypeError, IndexError) as exc:
            raise UnknownExecution("Malformed provider stream", cause=type(exc).__name__, stage=stage) from exc
        except (httpx.TransportError, asyncio.TimeoutError, asyncio.CancelledError) as exc:
            cause = type(exc).__name__
            await report("uncertain", cause=cause, stage=stage)
            raise UnknownExecution("Endpoint transport ended without termination evidence: " + cause,
                                   cause=cause, stage=stage) from exc
        if not isinstance(body, dict):
            raise self.response_error("Endpoint returned a non-object response", {}, response, "invalid_shape")
        if isinstance(body.get("id"), str):
            await remember_provider(body["id"])
        try:
            result = self.normalize(body, max_output, response)
            sent = wire["payload"].get("generationConfig", {}).get("temperature") if endpoint.protocol == "gemini" else wire["payload"].get("temperature")
            settings = {} if sent is None else {"temperature": sent}
            return {**result, "generation_settings": {"requested": settings, "sent": settings, "effective": None}}
        except (KeyError, TypeError, IndexError, AttributeError) as exc:
            raise self.response_error("Endpoint returned a malformed response", body, response, "invalid_shape") from exc

    def response_error(self, message, body, http_response, reason):
        endpoint = self.endpoint
        usage = body.get("usage")
        usage = dict(usage) if isinstance(usage, dict) else None
        if endpoint.protocol == "anthropic" and usage is not None:
            names = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
            counts = [usage.get(name, 0) for name in names]
            if all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in counts):
                usage["total_tokens"] = sum(counts)
        blocks = body.get("content", body.get("output", []))
        stop_reason = body.get("stop_reason", body.get("status"))
        if endpoint.protocol == "gemini":
            candidates = body.get("candidates")
            candidate = candidates[0] if isinstance(candidates, list) and candidates else {}
            candidate = candidate if isinstance(candidate, dict) else {}
            content = candidate.get("content") or {}
            blocks = content.get("parts", []) if isinstance(content, dict) else []
            stop_reason = candidate.get("finishReason")
            feedback = body.get("promptFeedback")
            if isinstance(feedback, dict) and feedback.get("blockReason"):
                reason = "refusal"
            metadata = body.get("usageMetadata") or {}
            if isinstance(metadata, dict) and isinstance(metadata.get("totalTokenCount"), int):
                usage = {"total_tokens": metadata["totalTokenCount"]}
        elif endpoint.protocol == "chat":
            choices = body.get("choices")
            choice = choices[0] if isinstance(choices, list) and choices else {}
            stop_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
        blocks = blocks if isinstance(blocks, list) else []
        block_types = [self.sanitize(p.get("type")) for p in blocks[:self.tuning.http_content_type_items] if isinstance(p, dict)]
        request_id = self.sanitize(http_response.headers.get("request-id")
                                   or http_response.headers.get("x-request-id"))
        response = {"text": "", "usage": usage, "provider_id": self.sanitize(body.get("id")),
                    "model": self.sanitize(body.get("model")) or endpoint.model, "events": []}
        diagnostics = {"category": "model_output", "fault_scope": "response", "reason": reason,
                       "http_status": http_response.status_code, "request_id": request_id,
                       "provider_id": response["provider_id"], "stop_reason": self.sanitize(stop_reason),
                       "content_types": block_types, "submitted": True}
        return ModelResponseError(message, response, diagnostics)

    def normalize(self, body, max_output, http_response):
        endpoint = self.endpoint
        incomplete_reason = None
        if body.get("error") and isinstance(body["error"], dict):
            # Some compatible providers report a failed job inside HTTP
            # 200. Preserve reported usage without delivering partial text.
            reason, _ = _provider_failure(body["error"])
            raise self.response_error("Provider reported a failed request", body, http_response, reason)
        if endpoint.protocol == "gemini":
            candidate = body.get("candidates", [{}])[0]
            if candidate.get("finishReason") == "MAX_TOKENS":
                incomplete_reason = "MAX_TOKENS"
            elif candidate.get("finishReason") != "STOP":
                raise self.response_error(
                    "Gemini did not complete: "
                    + self.sanitize(str(candidate.get("finishReason", body.get("promptFeedback")))),
                    body, http_response, "stop_reason",
                )
            parts = candidate.get("content", {}).get("parts", [])
            if any(p.get("functionCall") is not None for p in parts):
                raise self.response_error("Unexpected client tool calls: use the agent's typed action grammar",
                                          body, http_response, "unexpected_content")
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            metadata = body.get("usageMetadata")
            body["usage"] = (
                {"total_tokens": metadata["totalTokenCount"],
                 "output_tokens": metadata.get("candidatesTokenCount", 0) + metadata.get("thoughtsTokenCount", 0)}
                if metadata and "totalTokenCount" in metadata
                else None
            )
        elif endpoint.protocol == "anthropic":
            if body.get("stop_reason") == "max_tokens":
                incomplete_reason = "max_tokens"
            elif body.get("stop_reason") == "model_context_window_exceeded":
                raise ProviderError("Provider context window exceeded", category="input_overflow",
                                    provider_code="model_context_window_exceeded")
            elif body.get("stop_reason") not in {"end_turn", "stop_sequence"}:
                raise self.response_error("Anthropic did not complete: " + str(self.sanitize(body.get("stop_reason"))),
                                          body, http_response, "stop_reason")
            blocks = body.get("content", [])
            if any(p.get("type") not in {"text", "thinking", "redacted_thinking"} for p in blocks):
                raise self.response_error("Unexpected Anthropic tool/content block: use the typed action grammar",
                                          body, http_response, "unexpected_content")
            text = "".join(p.get("text", "") for p in blocks if p.get("type") == "text")
            usage = body.get("usage")
            if usage is not None:
                # Anthropic input_tokens excludes cache creation/read tokens.
                usage["total_tokens"] = sum(
                    usage.get(name, 0)
                    for name in (
                        "input_tokens",
                        "output_tokens",
                        "cache_creation_input_tokens",
                        "cache_read_input_tokens",
                    )
                )
        elif endpoint.protocol == "responses":
            # Compatible endpoints can wrap a truncated message in a
            # completed envelope. Require agreement before delivering text.
            status = body.get("status")
            details = body.get("incomplete_details") or {}
            if details.get("reason") == "content_filter":
                raise self.response_error("Provider declined the request", body, http_response, "refusal")
            if status in ("completed", "incomplete") and details.get("reason") == "max_output_tokens":
                incomplete_reason = "max_output_tokens"
            elif status != "completed" or details:
                raise self.response_error("Non-complete response: " + str(self.sanitize(status)),
                                          body, http_response, "stop_reason")
            output = body.get("output", [])
            if any(part.get("type") == "refusal" for item in output if item.get("type") == "message"
                   for part in item.get("content", [])):
                raise self.response_error("Provider declined the request", body, http_response, "refusal")
            if any(item.get("type") in {"function_call", "custom_tool_call"} for item in output):
                raise self.response_error("Unexpected client tool calls: use the agent's typed action grammar",
                                          body, http_response, "unexpected_content")
            if not incomplete_reason and any(item.get("type") == "message" and item.get("status", "completed") != "completed"
                                             for item in output):
                raise self.response_error("Provider returned an unfinished message", body, http_response, "stop_reason")
            text = "".join(
                part.get("text", "")
                for item in output
                if item.get("type") == "message"
                for part in item.get("content", [])
                if part.get("type") == "output_text"
            )
        else:
            choice = body["choices"][0]
            if choice.get("finish_reason") == "length":
                incomplete_reason = "length"
            elif (choice.get("finish_reason") != "stop"
                  and (self.require_completion_metadata or choice.get("finish_reason") is not None)):
                raise self.response_error("Non-complete generation: " + str(self.sanitize(choice.get("finish_reason"))),
                                          body, http_response, "stop_reason")
            if choice["message"].get("refusal"):
                raise self.response_error("Provider declined the request", body, http_response, "refusal")
            if choice["message"].get("tool_calls") or choice["message"].get("function_call") is not None:
                raise self.response_error("Client tool calls are not native completed jobs",
                                          body, http_response, "unexpected_content")
            text = choice["message"].get("content")
        response = {
            "text": text if isinstance(text, str) else "",
            "usage": body.get("usage"),
            "provider_id": body.get("id"),
            "model": body.get("model", endpoint.model),
            "events": [],
        }
        if incomplete_reason:
            raise IncompleteGeneration(response, incomplete_reason, max_output)
        usage = response.get("usage") or {}
        emitted = usage.get("output_tokens", usage.get("completion_tokens"))
        if max_output is not None and isinstance(emitted, int) and emitted > max_output:
            raise CompletedBudgetExceeded(response, max_output, scope="provider_response")
        if not isinstance(text, str) or not text.strip():
            raise self.response_error("Endpoint returned no text", body, http_response, "empty_text")
        return response

    async def close(self):
        await self.client.aclose()
