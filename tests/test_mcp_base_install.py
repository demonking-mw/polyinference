"""The base runtime starts in an environment without the optional SDK."""

import importlib.util
import sys

import pytest
from mcp_support import config

from polyinference.runtime.kernel import KernelRuntime


async def test_base_startup_omits_catalog_and_missing_extra_is_actionable(tmp_path):
    cfg = config(tmp_path, enable=False)
    assert "mcp" not in cfg.model_dump(mode="json")
    before = "mcp" in sys.modules
    runtime = KernelRuntime(cfg)
    try:
        await runtime.open()
        assert runtime.mcp is None
        assert runtime.records.get("runtime/mcp") is None
        assert ("mcp" in sys.modules) == before
    finally:
        await runtime.close()

    if importlib.util.find_spec("mcp") is not None:
        return  # The base-only CI job exercises the missing-extra branch.
    runtime = KernelRuntime(config(tmp_path / "enabled"))
    try:
        with pytest.raises(RuntimeError, match=r"pip install -e .*\[mcp\]"):
            await runtime.open()
        assert not runtime.records.scan("mcp/")
        assert runtime.clients == {}
    finally:
        await runtime.close()
