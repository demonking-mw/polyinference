"""Recover managed text replies and finish interrupted process wait updates."""

import json

from ..contracts import ArtifactRef, CapabilityCall, ModelQuery, OperationRequest, OperationResult
from ..primitives import canonical, operation_fingerprint
from ..runtime.inference import CompletedBudgetExceeded, IncompleteGeneration
from .routing.ledger import Attempt, Ledger


def _request(runtime, op, effect):
    records = runtime.records
    if (effect.get("delivery_result") or effect.get("isolated_generation")
            or records.get("inference-attempt-index/" + op) or op in runtime.inflight):
        return
    request = OperationRequest.model_validate(effect["request"])
    pid = request.scope.process_id
    if (request.causal_parent_ref or request.operation_id != op or not pid or request.limits != runtime.config.limits
            or request.scope != runtime.scope.model_copy(update={"process_id": pid})
            or request.intent_digest != effect["fingerprint"] or request.intent_digest != operation_fingerprint(request)):
        return
    process = records.get("process/" + pid)
    if (process and process[1]["owner_generation"] == request.owner_generation
            and records.get("scheduler/ready/" + pid)):
        return request


def _attempt(runtime, request):
    records = runtime.records
    query = request.payload
    pid, op = request.scope.process_id, request.operation_id
    issued = records.get(Ledger.PREFIX + "attempt/" + op)
    if (not isinstance(query, ModelQuery) or query.session_ref or query.capability_requirements
            or query.response_schema_ref != "general-agents/text/1" or not issued or "output_limit" not in issued[1]):
        return
    attempt = Attempt.model_validate(issued[1])
    pin = records.get(Ledger.PREFIX + "pin/" + pid)
    binding = runtime.config.role_bindings[query.role]
    allocation = records.get("allocation/" + op)
    reservation = records.get(f"reservation/{binding}/{op}")
    if (attempt.process_id != pid or attempt.operation_id != op or attempt.intent_digest != request.intent_digest
            or not pin or pin[1]["binding"] != binding or attempt.binding != binding
            or not allocation or allocation[1]["process_id"] != pid
            or not reservation or reservation[1]["process_id"] != pid or reservation[1]["operation_id"] != op
            or reservation[1]["state"] not in {"held", "released"}):
        return
    return attempt


def _published_wait(runtime, request, effect):
    """Verify an ordinary terminal result without changing it or its charges."""
    records = runtime.records
    pid, op = request.scope.process_id, request.operation_id
    result = OperationResult.model_validate(effect["result"])
    status = records.get("process-status/" + pid)
    if (result.record_id != "result/" + op or result.operation_id != op or result.logical_step_id != request.logical_step_id
            or result.state != effect["state"] or result.scope != request.scope or (result.state == "failed" and not result.error)
            or result.execution_termination != "confirmed_stopped" or result.effects != "known"
            or len(result.output_refs) != 1 or result.output_refs[0].scope != request.scope
            or not status or status[1]["pending_operations"] != [op] or status[1]["scope"] != effect["request"]["scope"]
            or status[1]["owner_generation"] != request.owner_generation):
        return False
    payload = request.payload
    if isinstance(payload, ModelQuery):
        attempt = _attempt(runtime, request)
        if (not attempt or not records.get("allocation/" + op)[1]["settled"]
                or status[1]["binding_ref"] != attempt.binding):
            return False
        if result.actual_backend:
            if result.binding_ref != attempt.binding or result.actual_backend.backend_id != attempt.binding:
                return False
        elif (result.state != "failed" or result.binding_ref
              or result.extensions.get("polyinference/attempted-backend", {}).get("binding_ref") != attempt.binding):
            return False
        if result.state == "succeeded":
            receipt = records.get("model-response/" + op)
            if not receipt or receipt[1]["response_ref"] != effect["result"]["output_refs"][0]:
                return False
    elif isinstance(payload, CapabilityCall):
        # Only the local document reader has this identity and no broker
        # lifecycle. A tool's saved bytes cannot settle an external action.
        owner = payload.capability_id.removeprefix("sources.lookup.")
        saved = records.get(f"general-agents/invocations/{owner}/request/{pid}")
        if (not owner or owner == payload.capability_id or payload.effect_class != "read" or payload.workspace_id
                or request.extensions.get("mcp/invocation") or records.get("mcp/call/" + op)
                or not saved or saved[1] != effect["request"] or op != "ga-effect-" + pid
                or result.binding_ref or result.actual_backend):
            return False
    else:
        return False
    runtime.artifacts.read(result.output_refs[0])
    return True


def _evidence(runtime, request):
    receipt = runtime.records.get("model-response/" + request.operation_id)
    attempt = _attempt(runtime, request)
    if not receipt or not attempt:
        return
    reference = ArtifactRef.model_validate(receipt[1]["response_ref"])
    if reference.scope != request.scope or reference.media_type != "application/json":
        return
    data = runtime.artifacts.read(reference)
    response = json.loads(data)
    if (not isinstance(response, dict) or not isinstance(response.get("model"), str)
            or not isinstance(response.get("text"), str) or canonical(response) != data
            or not isinstance(response.get("usage") or {}, dict)):
        return

    # The OS writes the artifact before enforcing output bounds. Check the
    # exact grant here, including caller-selected sizes on hosted providers.
    usage, limit = response.get("usage") or {}, attempt.output_limit
    emitted = usage.get("output_tokens", usage.get("completion_tokens", usage.get("outputTokens")))
    failure = None
    if limit is not None and type(emitted) is int and emitted > limit:
        failure = CompletedBudgetExceeded(response, limit, scope="provider_response")
    elif len(response["text"].encode()) > request.limits.max_output_bytes:
        failure = IncompleteGeneration(response, "response_byte_limit", limit)
    return response, failure


async def recover_replies(runtime):
    """Use the OS receipt path, without probing providers or granting a retry."""
    records = runtime.records
    # Ordinary results commit after accounting, but before clearing the
    # operation wait. Limit historical reply checks to interrupted waits.
    pending = {op for _, _, status in records.scan("process-status/") for op in status.get("pending_operations", ())}
    for key, _, effect in records.scan("effect/"):
        op = key.removeprefix("effect/")
        recovering = effect.get("reconciliation") == "retained_completed_response"
        if effect["state"] != "uncertain" and not recovering:
            if effect["state"] not in {"succeeded", "failed"} or effect.get("reconciliation") or op not in pending:
                continue
            try:
                request = _request(runtime, op, effect)
                if not request or not _published_wait(runtime, request, effect):
                    continue
            except (KeyError, TypeError, ValueError, OSError):
                continue
            runtime._effect_status(request, False)
            continue
        if recovering:
            # Do not read historical response bodies on unrelated launches.
            pid = effect["request"]["scope"]["process_id"]
            if not pid:
                continue
            status = records.get("process-status/" + pid)
            allocation = records.get("allocation/" + op)
            if (not allocation or allocation[1]["settled"]) and (not status or op not in status[1]["pending_operations"]):
                continue
        try:
            request = _request(runtime, op, effect)
            verified = request and _evidence(runtime, request)
        except (KeyError, TypeError, ValueError, OSError):
            # Missing or unreadable evidence cannot release an active hold.
            continue
        if not verified:
            continue
        response, failure = verified
        if effect["state"] == "uncertain":
            if not recovering and not effect.get("result"):
                await runtime.settle_recovered_model(request, response, failure=failure)
            continue

        # Only a second crash during recovery can leave accounting unfinished.
        result = effect.get("result") or {}
        if (result.get("operation_id") != op or result.get("execution_termination") != "confirmed_stopped"
                or result.get("effects") != "known" or result.get("state") != ("failed" if failure else "succeeded")
                or result.get("state") != effect["state"] or result.get("scope") != effect["request"]["scope"]
                or result.get("logical_step_id") != request.logical_step_id
                or result.get("output_refs") != [records.get("model-response/" + op)[1]["response_ref"]]):
            continue
        if not allocation[1]["settled"]:
            total = (response.get("usage") or {}).get("total_tokens")
            runtime._settle_budget(request, total if type(total) is int and total >= 0 else None)
        if status and op in status[1]["pending_operations"]:
            runtime._effect_status(request, False)
