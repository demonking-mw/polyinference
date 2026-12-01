"""Pinned schema for the browser-session ChatGPT conversation request."""

PREFIX = ""
INPUT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object", "additionalProperties": False,
    "properties": {"query": {"type": "string", "minLength": 1},
                   "write_key": {"type": "string", "pattern": "^[0-9a-f]{64}$"}},
    "required": ["query", "write_key"],
}
OUTPUT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["receipt_id", "ok", "session_status", "access_token_source", "models_status", "model",
                 "prepare_status", "finalize_status", "proof_token_present",
                 "chat_requirements_token_present", "post_status", "stream_event_count",
                 "after_detail_status", "posted_user_found",
                 "assistant_tail_text", "conversation_id", "code"],
    "properties": {
        "receipt_id": {"type": "string", "pattern": "^[0-9a-f]{64}$"}, "ok": {"type": "boolean"},
        "session_status": {"type": ["integer", "null"]},
        "access_token_source": {"type": ["string", "null"]},
        "models_status": {"type": ["integer", "null"]}, "model": {"type": ["string", "null"]},
        "prepare_status": {"type": ["integer", "null"]},
        "finalize_status": {"type": ["integer", "null"]},
        "proof_token_present": {"type": "boolean"},
        "chat_requirements_token_present": {"type": "boolean"},
        "post_status": {"type": ["integer", "null"]},
        "stream_event_count": {"type": "integer", "minimum": 0},
        "after_detail_status": {"type": ["integer", "null"]},
        "posted_user_found": {"type": "boolean"}, "assistant_tail_text": {"type": "string"},
        "conversation_id": {"type": ["string", "null"]},
        "code": {"enum": [None, "login_required", "browser_unavailable", "session_request_failed",
            "no_access_token", "models_request_failed", "models_unavailable",
            "prepare_request_failed", "finalize_request_failed",
            "post_request_failed", "conversation_id_missing", "verification_request_failed",
            "send_unresolved", "deadline", "invalid_query"]},
    },
}


def prompt(query):
    """Return the exact user-supplied query accepted by the standalone CLI."""
    if not isinstance(query, str) or not query:
        raise ValueError("invalid_query")
    return query
