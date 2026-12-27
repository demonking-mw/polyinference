"""Bounded SSE framing and provider completion assembly. Never exposes partial output."""

from __future__ import annotations

import codecs
import json


class StreamFault(ValueError):
    pass


def _event_object(value, *, optional=False):
    """Malformed events cannot establish that the provider has stopped."""
    if optional and value is None:
        return {}
    if not isinstance(value, dict):
        raise StreamFault("Expected a structured stream event or field")
    return value


def _finish_reason(previous, incoming, success):
    """A redundant closing event cannot turn a refusal or cutoff into success."""
    if incoming is not None and not isinstance(incoming, str):
        raise StreamFault("Expected a textual completion reason")
    declined = ("refusal", "content_filter", "cancelled")
    if previous in declined or not incoming:
        return previous
    if incoming in declined or not previous or previous in success:
        return incoming
    return previous


class SSEDecoder:
    def __init__(self):
        self.decoder = codecs.getincrementaldecoder("utf-8-sig")("strict")
        self.buffer = ""

    def feed(self, chunk, final=False):
        self.buffer += self.decoder.decode(chunk, final=final)
        # Normalize CRLF only once both bytes arrived; a trailing CR stays buffered.
        self.buffer = self.buffer.replace("\r\n", "\n")
        if not final and self.buffer.endswith("\r"):
            self.buffer = self.buffer[:-1].replace("\r", "\n") + "\r"
        else:
            self.buffer = self.buffer.replace("\r", "\n")
        events = []
        while "\n\n" in self.buffer:
            block, self.buffer = self.buffer.split("\n\n", 1)
            data = [line[5:].lstrip(" ") for line in block.split("\n") if line.startswith("data:")]
            if data:
                events.append("\n".join(data))
        return events


class CompletionStream:
    """The adapter's wire facts; pings and lifecycle events are not token progress."""

    def __init__(self, protocol):
        self.protocol = protocol
        self.body = {}
        self.blocks = {}
        self.terminal = False
        self.finished = False
        self.refused = False
        self.error = None
        self.provider_id = None
        self.events = 0

    def accept(self, data):
        self.events += 1
        if data == "[DONE]":
            if self.protocol != "chat" or not self.finished:
                raise StreamFault("Stream ended without a completion reason")
            self.terminal = True
            return False
        item = _event_object(json.loads(data))
        kind = item.get("type")
        progress = False
        if kind == "error" or item.get("error"):
            # Some adapters send top-level error codes, others wrap them.
            detail = item.get("error")
            self.error = detail if isinstance(detail, dict) else item
            self.terminal = True
            return False
        if self.protocol == "anthropic":
            if kind == "message_start":
                self.body = _event_object(item["message"])
                self.provider_id = self.body.get("id")
            elif kind == "content_block_start":
                block = _event_object(item["content_block"])
                # Retain block type for completion validation, never hidden reasoning.
                self.blocks[item["index"]] = {"type": block["type"],
                    **({"text": block.get("text", "")} if block["type"] == "text" else {})}
                progress = bool(block.get("text") or block.get("thinking"))
            elif kind == "content_block_delta":
                delta = _event_object(item["delta"])
                progress = bool(delta.get("text") or delta.get("thinking") or delta.get("partial_json"))
                if delta.get("type") == "text_delta":
                    self.blocks[item["index"]]["text"] += delta["text"]
            elif kind == "message_delta":
                delta = _event_object(item.get("delta"), optional=True)
                reason = _finish_reason(self.body.get("stop_reason"), delta.get("stop_reason"),
                                        ("end_turn", "stop_sequence"))
                self.body.update(delta)
                self.body["stop_reason"] = reason
                if reason in ("refusal", "content_filter"):
                    self.refused = True
                self.body["usage"] = {**self.body.get("usage", {}), **item.get("usage", {})}
            elif kind == "message_stop":
                self.body["content"] = [self.blocks[i] for i in sorted(self.blocks)]
                if not self.body.get("stop_reason"):
                    raise StreamFault("Message stop is missing a completion reason")
                self.terminal = True
        elif self.protocol == "chat":
            for key in ("id", "model", "usage"):
                if item.get(key) is not None:
                    self.body[key] = item[key]
            self.provider_id = self.body.get("id")
            choices = item.get("choices")
            if choices is not None and not isinstance(choices, list):
                raise StreamFault("Expected a list of streamed choices")
            for entry in choices or ():
                choice = _event_object(entry)
                if choice.get("index", 0) != 0:
                    raise StreamFault("Multiple streamed choices are unsupported")
                delta = _event_object(choice.get("delta"), optional=True)
                content = delta.get("content")
                if content is not None and not isinstance(content, str):
                    raise StreamFault("Expected text in a chat delta")
                progress = progress or bool(content or delta.get("reasoning_content"))
                target = self.body.setdefault("choices", [{"message": {"content": ""}, "finish_reason": None}])[0]
                if content:
                    target["message"]["content"] += content
                if delta.get("refusal"):
                    target["message"]["refusal"] = True
                    self.refused = True
                if delta.get("tool_calls") or delta.get("function_call") is not None:
                    target["message"]["tool_calls"] = [True]
                if choice.get("finish_reason") is not None:
                    target["finish_reason"] = _finish_reason(
                        target["finish_reason"], choice["finish_reason"], ("stop",))
                    self.finished = bool(target["finish_reason"])
                    if target["finish_reason"] in ("content_filter", "refusal"):
                        self.refused = True
        elif self.protocol == "responses":
            response = _event_object(item.get("response"), optional=True)
            if response.get("id"):
                self.provider_id = response["id"]
            progress = kind in {"response.output_text.delta", "response.reasoning_text.delta",
                                "response.reasoning_summary_text.delta"} and bool(item.get("delta"))
            if kind in {"response.refusal.delta", "response.refusal.done"}:
                self.refused = True
            if kind in {"response.completed", "response.incomplete", "response.failed"}:
                # Both sources must permit delivery. Keep a body-level
                # refusal or failure even under a generic completion event.
                if kind != "response.completed" and response.get("status") == "completed":
                    response["status"] = kind.removeprefix("response.")
                self.body = response
                self.terminal = True
        else:
            raise StreamFault("Unsupported streaming protocol")
        return progress
