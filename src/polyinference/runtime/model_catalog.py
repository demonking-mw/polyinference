"""Read-only model metadata. Discovery never starts a generation or a Codex thread."""

import asyncio
import json
import re
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial

from ..os_config import NATIVE_CLIENT
from .codex import subscription_environment
from .inference import HTTPInference


@dataclass(frozen=True)
class Catalog:
    models: tuple[str, ...] = ()
    notice: str = ""


# OpenAI-compatible servers often advertise non-text endpoints on the same route.
_OTHER_TASK = re.compile(r"(^|[-/_.])(embeddings?|embed|whisper|tts|moderation|rerank|"
                         r"transcribe|image|dall-e|realtime|audio|sora)([-/_.]|$)", re.I)


def _openai(page):
    ids = [row["id"] for row in page["data"]]
    cursor = {"after": ids[-1]} if page.get("has_more") else {}
    return [value for value in ids if not _OTHER_TASK.search(value)], cursor


def _anthropic(page):
    cursor = {"after_id": page["last_id"]} if page.get("has_more") else {}
    return [row["id"] for row in page["data"]], cursor


def _gemini(page):
    cursor = {"pageToken": page["nextPageToken"]} if page.get("nextPageToken") else {}
    return [row["name"].removeprefix("models/") for row in page["models"]
            if "generateContent" in row.get("supportedGenerationMethods", [])], cursor


async def _http(endpoint, tuning, *, parse, path="/models"):
    # Use exactly the same credentials, API version, proxy and redirect policy as generation.
    transport = HTTPInference(endpoint, tuning=tuning)
    try:
        async def more(params):
            url = endpoint.base_url.rstrip("/") + path
            async with transport.client.stream("GET", url, params=params) as response:
                response.raise_for_status()
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(data) + len(chunk) > 2_000_000:
                        raise ValueError("Oversized model list")
                    data.extend(chunk)
                return parse(json.loads(data))
        return await _pages(more)
    finally:
        await transport.close()


async def _codex(endpoint, tuning):
    with tempfile.TemporaryDirectory(prefix="pi-models-") as directory:
        proc = await asyncio.create_subprocess_exec(
            *endpoint.command, cwd=directory, env=subscription_environment(),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, limit=tuning.native_line_bytes)
        serial = 0

        async def send(message):
            proc.stdin.write(json.dumps(message).encode() + b"\n")
            await proc.stdin.drain()

        async def rpc(method, params):
            nonlocal serial
            serial += 1
            await send({"id": serial, "method": method, "params": params})
            while line := await proc.stdout.readline():
                reply = json.loads(line)
                if reply.get("id") == serial and "method" not in reply:
                    return reply["result"]
            raise ValueError("Codex stopped before replying")

        async def more(params):
            page = await rpc("model/list", {"includeHidden": False, **params})
            cursor = {"cursor": page["nextCursor"]} if page.get("nextCursor") else {}
            return [row.get("model") or row["id"] for row in page["data"] if not row.get("hidden")], cursor

        try:
            await rpc("initialize", {"clientInfo": NATIVE_CLIENT, "capabilities": {"experimentalApi": True}})
            await send({"method": "initialized", "params": {}})
            account = await rpc("account/read", {"refreshToken": False})
            if (account.get("account") or {}).get("type") != "chatgpt":
                return Catalog(notice="Sign in with codex login to list subscription models.")
            return await _pages(more)
        finally:
            if proc.returncode is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), 1)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.wait()


async def _pages(more):
    ids = set()
    params = {}
    for _ in range(20):
        values, cursor = await more(params)
        for value in values:
            if (isinstance(value, str) and 0 < len(value) <= 256 and value.isprintable()
                    and value == value.strip() and not any(c in value for c in "?#\\")
                    and not set(value.split("/")) & {"", ".", ".."}):
                ids.add(value)
            if len(ids) >= 1000:
                return Catalog(tuple(sorted(ids)), "Showing the first 1,000 models.")
        if not cursor:
            return Catalog(tuple(sorted(ids)), "" if ids else "No compatible models returned.")
        if params == cursor:
            break
        params = cursor
    return Catalog(tuple(sorted(ids)), "Provider list may be incomplete.")


@dataclass(frozen=True)
class Provider:
    label: str
    query: Callable[..., Awaitable[Catalog]]


PROVIDERS = {
    "chat": Provider("Chat API", partial(_http, parse=_openai)),
    "responses": Provider("Responses API", partial(_http, parse=_openai)),
    "anthropic": Provider("Anthropic", partial(_http, parse=_anthropic)),
    "gemini": Provider("Gemini", partial(_http, parse=_gemini)),
    "codex_app_server": Provider("Codex subscription", _codex),
}


async def discover(endpoint, tuning):
    """Return independently bounded results. Never surface credential-bearing diagnostics."""
    try:
        query = PROVIDERS[endpoint.protocol].query(endpoint, tuning)
        return await asyncio.wait_for(query, min(endpoint.timeout_seconds, 8))
    except asyncio.TimeoutError:
        return Catalog(notice="Model lookup timed out. Using configured model.")
    except Exception:
        return Catalog(notice="Model list unavailable. Using configured model.")
