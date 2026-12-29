"""GET /api/organizations/{id} when the full master is not served (#1076)."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import organizations as orgs

GRANTEE = "135633307"
PROFILE = {
    "master_org_id": GRANTEE,
    "org_name": "HIAS INC",
    "org_type": "nonprofit",
    "org_subtype": None,
    "ein": "135633307",
    "city_norm": "silver spring",
    "state_code": "MD",
    "website": "https://www.hias.org",
    "first_seen_year": 2019,
    "last_seen_year": 2024,
    "name_history": json.dumps(
        [
            {
                "name": "HIAS INC",
                "sources": [
                    "bronze_organizations_nonprofits_irs",
                    "bronze_organizations_nonprofits_nccs",
                ],
            },
        ]
    ),
}


class _Conn:
    def __init__(
        self,
        tables: set[str],
        rows: dict[str, Any] | None = None,
        *,
        error: Exception | None = None,
    ):
        self.tables = tables
        self.rows = rows or {}
        self.error = error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return params[0] in self.tables if params else False

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        for phrase, row in self.rows.items():
            if phrase in sql:
                return row
        return None

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return []


class _Acquire:
    def __init__(self, conn: _Conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a: object):
        return False


class _Pool:
    def __init__(self, conn: _Conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn: _Conn, path: str) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    async def no_officials():
        return None

    monkeypatch.setattr(orgs, "get_db_pool", pool)
    monkeypatch.setattr("api.privacy_redaction.ensure_officials", no_officials)
    app = FastAPI()
    app.include_router(orgs.router)

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(path)

    return asyncio.run(go())


def test_hosted_profile_returns_the_master_row_and_years_as_strings(
    monkeypatch,
) -> None:
    conn = _Conn({"organization_profile"}, {"organization_profile": PROFILE})
    r = _get(monkeypatch, conn, f"/api/organizations/{GRANTEE}")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "HIAS INC"
    assert body["org_type"] == "nonprofit"
    assert body["ein"] == "135633307"
    assert body["city"] == "silver spring"
    assert body["state_code"] == "MD"
    assert body["website_url"] == "https://www.hias.org"
    assert body["first_seen_year"] == "2019"
    assert body["last_seen_year"] == "2024"
    assert isinstance(body["first_seen_year"], str)
    assert body["record_sources"] == [
        "bronze_organizations_nonprofits_irs",
        "bronze_organizations_nonprofits_nccs",
    ]
    assert body["mentions"] == [] and body["mentions_total"] == 0
    assert "amount" not in body and "funds_total" not in body
    queried = " ".join(sql for sql, _ in conn.calls)
    assert "organization_profile" in queried
    assert "FROM mdm_organization " not in queried


def test_missing_organization_is_404(monkeypatch) -> None:
    conn = _Conn({"organization_profile"}, {"organization_profile": None})
    r = _get(monkeypatch, conn, f"/api/organizations/{GRANTEE}")
    assert r.status_code == 404
    assert r.json()["detail"] == "Organization not found."


def test_full_master_is_used_when_it_is_served(monkeypatch) -> None:
    conn = _Conn(
        {"mdm_organization", "organization_profile"},
        {"mdm_organization": {**PROFILE, "org_name": "HIAS INC"}},
    )
    r = _get(monkeypatch, conn, f"/api/organizations/{GRANTEE}")
    assert r.status_code == 200
    assert r.json()["name"] == "HIAS INC"
    queried = " ".join(sql for sql, _ in conn.calls)
    assert "FROM mdm_organization " in queried
    assert "FROM organization_profile " not in queried


def test_company_satellite_still_loads_without_either_master(monkeypatch) -> None:
    conn = _Conn(
        {"mdm_organization_short_term_rental"},
        {
            "mdm_organization_short_term_rental": {
                "company_name": "Airbnb",
                "roles": ["short_term_rental_platform"],
                "aliases": [],
                "website_url": "https://www.airbnb.com",
                "source_url": "https://example.invalid/airbnb",
                "source_excerpt": "The platform's own site.",
                "source_kind": "seed",
            }
        },
    )
    r = _get(monkeypatch, conn, "/api/organizations/aeaba7dca853623224831df17eabb364")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Airbnb"
    assert body["org_type"] == "company"
    assert body["first_seen_year"] is None
    assert "amount" not in body


def test_no_identity_table_is_404(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(set()), f"/api/organizations/{GRANTEE}")
    assert r.status_code == 404


def test_db_error_is_503(monkeypatch) -> None:
    r = _get(
        monkeypatch,
        _Conn(set(), error=RuntimeError("down")),
        f"/api/organizations/{GRANTEE}",
    )
    assert r.status_code == 503
