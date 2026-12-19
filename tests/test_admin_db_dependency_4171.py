"""#4171: a route that uses the admin database login must also require an admin."""
from __future__ import annotations

from fastapi.routing import APIRoute

from api import database
from api.auth import require_admin
from api.database import get_admin_db
from api.routes.search_postgres import get_admin_db_pool


def _walk(dependant):
    for sub in dependant.dependencies:
        yield sub.call
        yield from _walk(sub)


def _all_calls(route: APIRoute) -> set:
    return set(_walk(route.dependant))


def test_admin_db_only_behind_require_admin():
    from api.app import app  # noqa: PLC0415

    admin_db_routes = []
    offenders = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        calls = _all_calls(route)
        if get_admin_db in calls or get_admin_db_pool in calls:
            admin_db_routes.append(route.path)
            if require_admin not in calls:
                offenders.append(f"{sorted(route.methods)} {route.path}")
    assert admin_db_routes, "expected admin routes to use get_admin_db"
    assert not offenders, f"routes use the admin database login without require_admin: {offenders}"


def test_admin_url_falls_back_to_main_url(monkeypatch):
    monkeypatch.delenv("NEON_DATABASE_URL_ADMIN", raising=False)
    assert database._admin_database_url() == database.DATABASE_URL


def test_admin_url_read_from_env(monkeypatch):
    monkeypatch.setenv("NEON_DATABASE_URL_ADMIN", "postgres://admin@h/db")
    assert database._admin_database_url() == "postgresql://admin@h/db"
