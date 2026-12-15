"""Every numbered Gemini key is in the pool, not just 1..10 (#3592). Fake key values; no API call."""

from __future__ import annotations

import re

import pytest
from llm.gemini import genai_text_client as gtc
from llm.gemini import keys

_NUMBERED = re.compile(r"^GEMINI_(API_KEY|KEY_TIER)_\d+$")


@pytest.fixture(autouse=True)
def only_these_keys(monkeypatch):
    import os

    for name in list(os.environ):
        if _NUMBERED.match(name) or name in (
            "GEMINI_API_KEYS",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "GEMINI_KEY_TIER",
            "GEMINI_USE_TIER",
        ):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(gtc, "_KEY_POOL", None)
    monkeypatch.setattr(gtc, "_KEY_POOL_TIER", None)
    monkeypatch.setattr(gtc, "_KEY_IDX", None)
    monkeypatch.setenv("GEMINI_API_KEY_1", "fake-one")
    monkeypatch.setenv("GEMINI_API_KEY_2", "fake-two")
    monkeypatch.setenv("GEMINI_API_KEY_11", "fake-eleven")
    monkeypatch.setenv("GEMINI_KEY_TIER_11", "free")
    monkeypatch.setenv("GEMINI_API_KEY_12", "fake-twelve")
    monkeypatch.setenv("GEMINI_API_KEY_13", "   ")  # blank: not a key
    return monkeypatch


def test_configured_key_numbers_has_no_upper_limit():
    assert keys.configured_key_numbers() == [1, 2, 11, 12]


def test_ordered_keys_puts_free_key_11_first_and_12_with_paid():
    names = [(k.name, k.tier) for k in keys.ordered_keys()]
    assert names == [
        ("GEMINI_API_KEY_11", "free"),
        ("GEMINI_API_KEY_1", "paid"),
        ("GEMINI_API_KEY_2", "paid"),
        ("GEMINI_API_KEY_12", "paid"),
    ]


def test_text_client_pool_includes_keys_past_10():
    pool = gtc.resolve_gemini_api_keys(tier="all")
    assert "fake-eleven" in pool and "fake-twelve" in pool
    assert pool.index("fake-eleven") < pool.index("fake-one")


def test_text_client_free_filter_keeps_key_11():
    assert gtc.resolve_gemini_api_keys(tier="free") == ["fake-eleven"]
