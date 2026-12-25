"""Trusted workflows retain branch evidence, authority and one allowance per objective."""

import asyncio
from dataclasses import replace
from datetime import timedelta

import pytest

from polyinference.config import Endpoint, RuntimeConfig
from polyinference.primitives import now
from polyinference.runtime.inference import HTTPInference
from polyinference.scheduler.batch import (
    HostProgram,
    Workflow,
    WorkStep,
    open_managed_batch,
    preview_managed_batch,
)
from polyinference.scheduler.routing import RoutingConfig


@pytest.fixture
def settings(tmp_path):
    return RuntimeConfig(
        repository=str(tmp_path / "unused"), state_directory=str(tmp_path / "state"),
        local=Endpoint(model="near", inference_location="local", max_inflight=1),
        cloud=Endpoint(model="far", inference_location="cloud", max_inflight=1),
        role_bindings={"general": "local", "local": "local", "cloud": "cloud"},
        prepare_repository=False, max_workers=2, model_call_retries=0, builtin_web_search=False,
    )


def submission(**kwargs):
    return dict(id="review", agent_id="team", design="host", program="compare", task="compare notes", **kwargs)


async def combine(task, documents, answers):
    return " + ".join(answers.values())


def comparison():
    return Workflow("1", (
        WorkStep("first", role="local", prompt="Read the figures."),
        WorkStep("second", role="cloud", prompt="Check the dates."),
        WorkStep("together", after=("first", "second"), compute=combine),
    ), "together")


@pytest.mark.parametrize("cloud_first", [False, True])
async def test_host_steps_use_an_allowed_registration_role(settings, monkeypatch, cloud_first):
    sent = []

    async def generate(client, *_args, **_kwargs):
        sent.append(client.endpoint.model)
        return {"text": "notes", "model": client.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    roles = {"general": "local", "cloud": "cloud"}
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "role_bindings": dict(reversed(roles.items())) if cloud_first else roles,
        "data_policy": {"policy_ref": "grant/run", "maximum_classification": "project",
                        "allowed_inference_locations": ["cloud"], "allowed_destination_classes": ["cloud"]},
    })
    program = Workflow("1", (
        WorkStep("read", role="cloud", prompt="Read the notes."),
        WorkStep("join", after=("read",), compute=combine),
    ), "join")
    rows = [submission(budget={"max_calls": 1}),
            dict(id="summary", design="host", program="copy", task="Summarize", depends_on=["review"],
                 budget={"max_calls": 0, "allow_metered": False})]
    options = {"programs": {"compare": program, "copy": HostProgram("1", combine)}}
    assert [p["status"] for p in preview_managed_batch(config, rows, **options)] == ["eligible", "eligible"]
    async with open_managed_batch(config, rows, **options) as batch:
        results = await asyncio.wait_for(batch.wait(), 5)
        assert [r["answer"] for r in results] == ["notes", "notes"]
        for pid in ("batch-review.host-join", "batch-summary.host-run"):
            assert batch.records.get("process-spec/" + pid)[1]["role"] == "cloud"
    assert sent == ["far"]


@pytest.mark.parametrize("role", ["", "x" * 257], ids=["empty", "too-long"])
async def test_host_registration_skips_invalid_role_identifiers(settings, role):
    config = settings.model_copy(update={"role_bindings": {role: "local", "usable": "local"}})
    options = {"programs": {"compare": HostProgram("1", combine)}}
    async with open_managed_batch(config, [submission()], **options) as batch:
        result, = await asyncio.wait_for(batch.wait(), 5)
        assert result["status"] == "completed"
        assert batch.records.get("process-spec/batch-review.host-run")[1]["role"] == "usable"


@pytest.mark.parametrize("destination", ["archive", "missing"])
async def test_host_registration_uses_named_alias_without_inference_access(settings, destination):
    config = RoutingConfig.model_validate({
        **settings.model_dump(), "web_search_provider": "exa",
        "routes": {"archive": {"endpoint": {"model": "unused", "inference_location": "cloud"},
                               "account": "archive", "pool": "archive"}},
        "accounts": {"archive": {"verified": False}},
        "data_policy": {"policy_ref": "grant/run", "maximum_classification": "project",
                        "allowed_inference_locations": ["cloud"],
                        "allowed_destination_classes": ["local", destination]},
    })
    options = {"programs": {"compare": HostProgram("1", combine)}, "allow_add": 1}
    rows = [submission(budget={"max_calls": 0, "allow_metered": False})]
    preview, = preview_managed_batch(config, rows, **options)
    assert preview["status"] == ("eligible" if destination == "archive" else "rejected")
    async with open_managed_batch(config, rows, **options) as batch:
        if destination == "archive":
            batch.correct("review", expected_revision=1, task="corrected")
            batch.submit(dict(rows[0], id="another", depends_on=["review"]))
            results = await asyncio.wait_for(batch.wait(), 5)
            assert [r["status"] for r in results] == ["completed", "completed"]
            assert batch.records.get("process-spec/batch-review.host-run")[1]["role"] == "route-archive"
        else:
            result, = await asyncio.wait_for(batch.wait(), 5)
            assert result["status"] == "rejected"
            assert not batch.records.scan("process/")
        assert not batch.records.scan("effect/")
    if destination == "archive":
        async with open_managed_batch(config, rows, **options) as restored:
            assert await restored.wait() == results


async def test_predictions_preserve_location_fidelity_and_only_explicit_high_priority(settings):
    release = now() + timedelta(minutes=1)
    rows = [submission(preferences={"priority": "high", "release_at": release.isoformat()})]
    async with open_managed_batch(settings, rows, programs={"compare": comparison()}) as batch:
        gate = batch.dispatcher
        forecast, = gate.future(now())
        assert forecast.locations == ("local",) and forecast.role == "local"
        assert forecast.start == release and forecast.reserve_allowed and forecast.classification == "project"
        job = gate.jobs["review"]
        with pytest.raises(ValueError, match="location constraints"):
            job.request("conflict", "local", "first", locations=("cloud",))
        job.feedback = 1
        gate.update("review", priority="auto")
        assert job.level == 3 and not gate.future(now())
        gate.update("review", priority="top", paused=True)
        assert not gate.future(now())
        gate.update("review", paused=False)
        assert gate.future(now())[0].priority == 4
        assert not gate.future(release)


@pytest.mark.parametrize("arrival", ["top", "mid"])
async def test_partially_prepared_group_does_not_hide_ready_top(settings, monkeypatch, arrival):
    from polyinference.scheduler.batch import host as batch_host

    release, served = asyncio.Event(), asyncio.Event()
    original = batch_host.invoke
    order = []

    async def delayed(io):
        await release.wait()
        return await original(io)

    async def run(task, documents, dependencies):
        order.append(task)
        served.set()
        return task

    async def generate(client, messages, *args, **kwargs):
        order.append("delayed")
        return {"text": '{"final":"done"}', "model": "near", "usage": {"total_tokens": 5}}

    monkeypatch.setattr(batch_host, "invoke", delayed)
    monkeypatch.setattr(HTTPInference, "generate", generate)
    # Keep the preparation barrier open independently of machine speed.
    monkeypatch.setattr(batch_host, "POLL_INTERVAL", 5)
    config = settings.model_copy(update={"max_workers": 1})
    compute = dict(design="host", program="copy")
    older = dict(id="older", task="older", preferences={"priority": "top"}, **compute)
    slow = dict(id="slow", design="simple", task="slow", binding="local", preferences={"priority": "low"})
    async with open_managed_batch(config, [slow, older], programs={"copy": HostProgram("1", run)},
                                  allow_add=1) as batch:
        async def arrive():
            while not batch.dispatcher.waiting:
                await asyncio.sleep(0)
            first, = batch.dispatcher.waiting.values()
            assert first.job.id == "older" and first.job.preparing
            batch.submit(dict(id="newer", task="newer", preferences={"priority": arrival}, **compute))
            await served.wait()

        try:
            await asyncio.wait_for(arrive(), 3)
        finally:
            release.set()
        await asyncio.wait_for(batch.wait(), 10)
    assert order == ["older", "newer", "delayed"]


@pytest.mark.parametrize("last", ["near", "far"])
async def test_disjoint_fork_join_order_and_replay(settings, monkeypatch, last):
    entered, release = asyncio.Event(), asyncio.Event()
    sent = []

    async def generate(client, messages, *args, **kwargs):
        name = client.endpoint.model
        sent.append(name)
        if len(sent) == 2:
            entered.set()
        if name == last:
            await release.wait()
        return {"text": name, "model": name, "usage": {"total_tokens": 8}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    program = comparison()
    manifest = [submission(budget={"max_calls": 2})]
    options = {"programs": {"compare": program}}
    preview = preview_managed_batch(settings, manifest, **options)[0]
    assert preview["uses_model"] and set(preview["routes"]) == {"first", "second"}
    assert not sent and not settings.state_path.exists()
    async with open_managed_batch(settings, manifest, **options) as batch:
        try:
            await asyncio.wait_for(entered.wait(), 5)
            assert batch.dispatcher.jobs["review"].agent == "team"
            assert len(sent) == 2
            assert not batch.records.get("scheduler/workflow/review/together")
        finally:
            release.set()
        result, = await asyncio.wait_for(batch.wait(), 5)
        assert result["answer"] == "near + far"
        receipts = dict((k.split("/")[-1], v) for k, _, v in batch.records.scan("scheduler/workflow/review/"))
        assert receipts["together"]["parents"] == {
            name: receipts[name]["artifact"]["digest"] for name in ("first", "second")}
        assert result["artifact"]["classification"] == "project"
        assert batch.status()["objectives"][0]["inference"]["attempts"] == 2
    async with open_managed_batch(settings, manifest, **options) as restored:
        assert await restored.wait() == [result]
    assert sorted(sent) == ["far", "near"]
    with pytest.raises(ValueError, match="Saved batch changed"):
        async with open_managed_batch(settings, manifest,
                                      programs={"compare": replace(program, version="2")}):
            pytest.fail("Accepted a changed program")


async def test_parallel_model_siblings_cannot_multiply_an_objective_budget(settings, monkeypatch):
    sent = []

    async def generate(client, messages, *args, **kwargs):
        sent.append(client.endpoint.model)
        return {"text": "ok", "model": client.endpoint.model, "usage": {"total_tokens": 5}}

    monkeypatch.setattr(HTTPInference, "generate", generate)
    rows = [submission(budget={"max_calls": 1}),
            dict(id="other", design="simple", task="other", budget={"max_calls": 0})]
    async with open_managed_batch(settings, rows, programs={"compare": comparison()}) as batch:
        report, other = await asyncio.wait_for(batch.wait(), 8)
        assert report["status"] == "failed" and other["status"] == "rejected"
        assert not batch.records.get("scheduler/workflow/review/together")
    assert len(sent) == 1


def test_declaration_and_synchronous_default(settings):
    program = HostProgram("1", combine, synchronous=True)
    options = {"programs": {"compare": program}}
    assert preview_managed_batch(settings, [submission()], **options)[0]["priority"] == "top"
    assert preview_managed_batch(settings, [submission(preferences={"priority": "low"})],
                                 **options)[0]["priority"] == "low"
    for steps in [
        (WorkStep("a", ("absent",), combine),),
        (WorkStep("a", ("b",), combine), WorkStep("b", ("a",), combine)),
        (WorkStep("a", compute=combine), WorkStep("a", compute=combine)),
        (WorkStep("a", compute=combine), WorkStep("unused", compute=combine)),
    ]:
        with pytest.raises(ValueError):
            Workflow("1", steps, result="a")
    small = settings.model_copy(update={"limits": settings.limits.model_copy(update={"max_steps": 2})})
    plans = preview_managed_batch(small, [submission()], programs={"compare": comparison()})
    assert plans[0]["status"] == "rejected" and not small.state_path.exists()
