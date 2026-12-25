"""Portable coding agent. Wire 2.0; graph state 2.1."""

__version__ = "0.1.0"


def scheduler_enabled():
    """Select the optional scheduler at application startup, never during a turn."""
    import os
    from importlib.util import find_spec

    mode = os.environ.get("POLYINFERENCE_SCHEDULER", "on").strip().lower()
    if mode not in {"on", "off"}:
        raise ValueError("POLYINFERENCE_SCHEDULER must be on or off")
    return mode == "on" and find_spec("polyinference.scheduler") is not None
