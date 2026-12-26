"""#5385: a county scope holds the county government's own records as well as its towns'."""

from __future__ import annotations

import asyncio

from api.routes import search_postgres as sp


def _names(monkeypatch, crosswalk) -> list[str]:
    async def resolve(_fips):
        return crosswalk

    monkeypatch.setattr(sp, "resolve_county_crosswalk", resolve)
    return asyncio.run(sp.resolve_county_city_names("01125"))


def test_county_scope_names_include_the_county(monkeypatch) -> None:
    assert _names(monkeypatch, (["Northport"], "Testville County")) == ["Northport", "Testville County"]


def test_county_already_listed_is_not_repeated(monkeypatch) -> None:
    assert _names(monkeypatch, (["Testville County"], "Testville County")) == ["Testville County"]


def test_unresolved_county_matches_nothing(monkeypatch) -> None:
    assert _names(monkeypatch, ([], None)) == []
