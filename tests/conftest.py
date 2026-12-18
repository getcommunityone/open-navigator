"""Shared test defaults for the root tests."""

from __future__ import annotations

import sys

import pytest


@pytest.fixture(autouse=True)
def _place_nicknames_off_by_default():
    """Place search reads nicknames only after asking the database whether ``place_nickname`` is served (#4425).

    Tests with a fake connection would see that extra query, so the answer defaults to "not served" without asking.
    A test of nickname matching turns it on itself (tests/test_api_search_place_nicknames_4425.py).

    It saves and restores the value itself rather than through ``monkeypatch``: an autouse fixture that asks for
    ``monkeypatch`` changes the order other fixtures tear down in (tests/test_telemetry_db.py broke).
    """
    sp = sys.modules.get("api.routes.search_postgres")
    if sp is None:
        yield
        return
    saved = sp._NICKNAMES_SERVED
    # Non-None ``at`` means already checked; TTL treats this as "not served, don't ask again"
    # within 300s (``now - inf`` is -inf, which is still < 300). Never use ``at: 0.0`` (#4471).
    sp._NICKNAMES_SERVED = {"ok": False, "at": float("inf")}
    try:
        yield
    finally:
        sp._NICKNAMES_SERVED = saved
