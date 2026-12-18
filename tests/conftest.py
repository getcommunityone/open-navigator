"""Shared test defaults for the root tests."""

from __future__ import annotations

import sys

import pytest


@pytest.fixture(autouse=True)
def _place_nicknames_off_by_default(monkeypatch):
    """Place search reads nicknames only after asking the database whether ``place_nickname`` is served (#4425).

    Tests with a fake connection would see that extra query, so the answer defaults to "not served" without asking.
    A test of nickname matching turns it on itself (tests/test_api_search_place_nicknames_4425.py).
    """
    sp = sys.modules.get("api.routes.search_postgres")
    if sp is not None:
        monkeypatch.setattr(sp, "_NICKNAMES_SERVED", {"ok": False, "at": float("inf")})
