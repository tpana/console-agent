"""Prompt caching: a second call with the same prefix reports cache-read tokens (live API, a fraction of a cent)."""
import os

import pytest

from agent import llm
from harness.config import env


@pytest.mark.skipif(not env("CONSOLE_ANTHROPIC_API_KEY") or os.environ.get("SKIP_LIVE_API") == "1", reason="no API key")
@pytest.mark.parametrize("key", ["H", "S"])
def test_second_call_reads_prefix_from_cache(key):
    system = "You answer questions about Minecraft blocks in one word.\n" + "\n".join(
        f"Reference line {i}: block id minecraft:stone_{i} is a test block." for i in range(160))  # well over 512 tokens
    tools = [{"name": "submit", "description": "Submit a one-word answer.",
              "input_schema": {"type": "object", "properties": {"word": {"type": "string"}}, "required": ["word"]}}]
    first = llm.call("cachetest", key, system, [{"role": "user", "content": "What colour is stone? (a)"}], tools,
                     purpose="test", max_tokens=50)
    second = llm.call("cachetest", key, system, [{"role": "user", "content": "What colour is stone? (b)"}], tools,
                      purpose="test", max_tokens=50)
    if first["cached"] and second["cached"]:
        pytest.skip("both answers came from the disk cache; the live check ran earlier")
    assert second["usage"]["cache_read_input_tokens"] > 0, (first["usage"], second["usage"])
