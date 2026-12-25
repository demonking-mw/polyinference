"""Crash after a managed reply commits, before the process stops waiting."""

import asyncio
import multiprocessing
import os
from datetime import timedelta

import pytest

from polyinference.primitives import now
from polyinference.runtime import mcp_deadline
from polyinference.runtime.inference import HTTPInference, ProviderError
from polyinference.runtime.kernel import KernelRuntime
from polyinference.runtime.storage import Records
from polyinference.scheduler.batch import open_managed_batch
from polyinference.scheduler.replies import recover_replies
from polyinference.scheduler.routing import RoutingConfig, prepare_config


def _interrupt(raw, row):
    config = RoutingConfig.model_validate_json(raw, context={"resolve_environment_capacity": False})
    publish = Records.compare_and_publish
    calls = 0

    async def generate(client, messages, limit, **kwargs):
        nonlocal calls
        calls += 1
        assert client.endpoint.model == "hosted" and limit == 32
        if calls <= config.model_call_retries:
            raise ProviderError("outage", category="service_unavailable")
        return {"text": '{"final":"A17"}', "model": "hosted", "usage": {"total_tokens": 53, "output_tokens": 21}}

    def commit(records, expected, updates, immutable=None):
        result = publish(records, expected, updates, immutable)
        for key, effect in updates.items():
            if key.startswith("effect/") and effect["state"] == "succeeded":
                assert not records.db.in_transaction
                pid = effect["request"]["scope"]["process_id"]
                assert records.get("process-status/" + pid)[1]["pending_operations"] == [key.removeprefix("effect/")]
                os._exit(73)
        return result

    async def run():
        async with open_managed_batch(config, [row], allow_add=1) as batch:
            await batch.wait()

    HTTPInference.generate = generate
    Records.compare_and_publish = commit
    asyncio.run(run())


def _crash(tmp_path, retries):
    config = RoutingConfig(
        repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        prepare_repository=False, builtin_web_search=False, chatgpt_search_enrollment=str(tmp_path / "none"),
        local=dict(model="near", inference_location="local"), cloud=dict(model="far", inference_location="cloud"),
        role_bindings={"general": "cloud", "cloud": "cloud", "local": "local"},
        max_workers=1, model_call_retries=retries, model_retry_delay_ms=1,
        accounts={"lab": dict(windows=[dict(seconds=120, limit=retries + 1)])},
        routes={"desk": dict(account="lab", pool="second", verified_total_tokens=1024,
                             verification_ref="fixture", output_tokens=32,
                             endpoint=dict(model="hosted", inference_location="cloud",
                                           estimated_microusd_per_token=2))},
    )
    row = dict(id="item", design="simple", task="Read the marker", binding="desk",
               preferences={"expires_at": (now() + timedelta(seconds=60)).isoformat()},
               budget=dict(max_calls=retries + 1, max_retries=retries))
    child = multiprocessing.get_context("spawn").Process(target=_interrupt, args=(config.model_dump_json(), row))
    child.start()
    try:
        child.join(15)
        assert child.exitcode == 73
    finally:
        if child.is_alive():
            child.kill()
            child.join()
    return config, row


@pytest.mark.parametrize("retries,expired", [(0, True), (1, True), (1, False)])
async def test_published_reply_leaves_worker_available(tmp_path, monkeypatch, retries, expired):
    config, row = _crash(tmp_path, retries)
    if expired:
        clock = mcp_deadline.monotonic_ns
        monkeypatch.setattr(mcp_deadline, "monotonic_ns", lambda: clock() + 90_000_000_000)
    calls = []

    async def generate(client, messages, *args, **kwargs):
        calls.append(client.endpoint.model)
        return {"text": '{"final":"other"}', "model": client.endpoint.model, "usage": {"total_tokens": 10}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    for attempt in range(2):
        async with open_managed_batch(config, [row], allow_add=1) as batch:
            records = batch.records
            original = next(e for _, _, e in records.scan("effect/") if e["state"] == "succeeded"
                            and e["result"]["binding_ref"] == "desk")
            pid = original["request"]["scope"]["process_id"]
            assert not records.get("process-status/" + pid)[1]["pending_operations"]
            if not attempt:
                batch.submit(dict(id="other", design="simple", task="Independent question", binding="local"))
            first, other = await asyncio.wait_for(batch.wait(until_blocked=True), 6)
            assert first["status"] == ("expired" if expired else "completed")
            assert first.get("answer") == (None if expired else "A17")
            assert other["answer"] == "other" and calls == ["near"]
            assert records.get("effect/" + original["request"]["operation_id"])[1] == original
            assert records.get("process-residency/" + pid)[1]["state"] == "released"
            assert records.get("budget/run")[1]["reserved_or_used"] == 63 + retries * 1024
            assert records.get("spend/run")[1]["estimated_microusd"] == 106 + retries * 2048


async def test_published_reply_requires_original_terminal_evidence(tmp_path, monkeypatch):
    config, _ = _crash(tmp_path, 0)
    runtime = KernelRuntime(prepare_config(config))
    try:
        await runtime.open(managed_contract={"host": "batch", "version": 1})
        records = runtime.records
        key, revision, effect = records.scan("effect/")[0]
        status = "process-status/" + effect["request"]["scope"]["process_id"]
        before = records.get(status)
        for change in (dict(output_refs=[]), dict(execution_termination="unknown"), dict(state="failed"),
                       dict(binding_ref="cloud"), dict(scope={}), dict(effects="unknown")):
            with monkeypatch.context() as patch:
                altered = dict(effect, result={**effect["result"], **change})
                scan = records.scan
                patch.setattr(records, "scan",
                              lambda prefix: [(key, revision, altered)] if prefix == "effect/" else scan(prefix))
                await recover_replies(runtime)
                assert records.get(status) == before
        await recover_replies(runtime)
        assert not records.get(status)[1]["pending_operations"]
    finally:
        await runtime.close()
