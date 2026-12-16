"""#3538: the data version leaves out the tables the API writes at runtime.

No database: the write-count test runs the version over a simulated `pg_stat_user_tables`, applying the same two
filters the SQL does with the arguments `served_data_version` actually passes. A table left out of the hash must feed no
cached answer, so the last tests read every cached GET route's module and send stance results through the real cache.
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import re
from pathlib import Path

import pytest

from api import data_version as dv

API_DIR = Path(__file__).resolve().parents[1] / "api"


def test_sql_leaves_out_the_runtime_written_tables():
    sql = " ".join(dv.DATA_VERSION_SQL.split())
    assert "schemaname = ANY($1::text[])" in sql
    assert "relname <> ALL($2::text[])" in sql
    for t in (
        "user",
        "stance_response",
        "stance_choice_response",
        "donation_action",
        "contact_submission",
        "social_follows",
        "person_claim",
        "person_profile_edit",
        "proximity_alerts",
        "user_locations",
        "user_lens_prefs",
        "user_signal_prefs",
        "contact_oauth_state",
    ):
        assert t in dv.RUNTIME_WRITTEN_TABLES, t
    # Written at runtime but read by a cached route, so they stay in the hash (#3538 review).
    for t in ("meeting_document_gap_cache", "job_application_link"):
        assert t in dv.RUNTIME_WRITTEN_SERVED_TABLES, t
        assert t not in dv.RUNTIME_WRITTEN_TABLES, t


def test_every_orm_table_is_left_out():
    from api.models import Base

    missing = (
        set(Base.metadata.tables)
        - set(dv.RUNTIME_WRITTEN_TABLES)
        - set(dv.RUNTIME_WRITTEN_SERVED_TABLES)
    )
    assert not missing, (
        f"ORM tables written at runtime but on neither list: {sorted(missing)}"
    )


def test_every_raw_public_write_in_the_api_is_left_out():
    """An `INSERT INTO public.<t>` (or a `TABLE = "public.<t>"` constant) anywhere under api/ must be listed."""
    pattern = re.compile(
        r"(?:INSERT\s+INTO|CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS)\s+public\.\"?(\w+)|_?TABLE\s*=\s*[\"']public\.(\w+)[\"']",
        re.IGNORECASE,
    )
    found: set[str] = set()
    for f in API_DIR.rglob("*.py"):
        for m in pattern.finditer(f.read_text(encoding="utf-8", errors="ignore")):
            found.add(m.group(1) or m.group(2))
    assert {
        "stance_response",
        "donation_action",
        "meeting_document_gap_cache",
    } <= found  # the scan sees them
    missing = (
        found - set(dv.RUNTIME_WRITTEN_TABLES) - set(dv.RUNTIME_WRITTEN_SERVED_TABLES)
    )
    assert not missing, (
        f"runtime-written public tables on neither list: {sorted(missing)}"
    )


class _StatsConn:
    """Answers DATA_VERSION_SQL over rows of (relid, schemaname, relname, writes), filtered as the SQL filters."""

    def __init__(self, rows):
        self.rows = rows

    async def fetchval(self, sql, schemas, excluded, timeout=None):
        assert sql == dv.DATA_VERSION_SQL
        kept = sorted(
            (r for r in self.rows if r[1] in schemas and r[2] not in excluded),
            key=lambda r: r[0],
        )
        return hashlib.md5(
            ",".join(f"{relid}:{writes}" for relid, _, _, writes in kept).encode()
        ).hexdigest()


def _version(monkeypatch, rows):
    conn = _StatsConn(rows)

    class _Pool:
        def acquire(self, timeout=None):
            class _Ctx:
                async def __aenter__(self):
                    return conn

                async def __aexit__(self, *exc):
                    return False

            return _Ctx()

    async def get_pool():
        return _Pool()

    import api.routes.search_postgres as sp

    monkeypatch.setattr(sp, "get_db_pool", get_pool)
    monkeypatch.setattr(dv, "DB_SCHEMA", "public")
    return asyncio.run(dv.served_data_version())


def test_a_runtime_write_does_not_change_the_version_but_a_served_write_does(
    monkeypatch,
):
    rows = [
        [101, "public", "event_meeting", 5000],
        [102, "public", "user", 40],
        [103, "public", "stance_response", 7],
        [104, "public", "donation_action", 2],
        [105, "bronze", "bronze_read_label_review", 9],
        [106, "public", "meeting_document_gap_cache", 3],
    ]
    before = _version(monkeypatch, rows)
    rows[1][3] += 1  # a sign-in updates user.last_login
    rows[2][3] += 3  # a visitor answers the stance game
    rows[3][3] += 1  # a donation click
    rows[4][3] += 1  # an admin review label (bronze, outside the hashed schemas)
    assert _version(monkeypatch, rows) == before
    rows[0][3] += 1  # a rebuild or load writes a served table
    after_load = _version(monkeypatch, rows)
    assert after_load != before
    rows[5][3] += (
        1  # a reader's gap check, which the Raised Eyebrows lens on /api/lenses shows
    )
    assert _version(monkeypatch, rows) != after_load


# --------------------------------------------------------------------------------------------------------------------
# A table left out of the hash must feed no cached answer (#3538 review): a HIT never checks the version, so an answer
# built from such a table would stay stale for API_RESPONSE_CACHE_VERSIONED_TTL_S (6 hours).
# --------------------------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def api_main():
    import api.main as m

    return m


def _cached_get_modules(api_main) -> dict[Path, list[str]]:
    prefixes = api_main.response_cache_config.prefixes
    out: dict[Path, list[str]] = {}
    for r in api_main.app.routes:
        path = getattr(r, "path", "")
        if "GET" not in (getattr(r, "methods", None) or ()):
            continue
        if not any(path.startswith(p) for p in prefixes):
            continue
        out.setdefault(Path(inspect.getsourcefile(r.endpoint)), []).append(path)
    return out


def _reads_patterns() -> dict[str, list[re.Pattern[str]]]:
    """Ways a module reads each left-out table: its name in SQL, or its ORM class in a query."""
    from api.models import Base

    classes = {m.local_table.name: m.class_.__name__ for m in Base.registry.mappers}
    out: dict[str, list[re.Pattern[str]]] = {}
    for t in dv.RUNTIME_WRITTEN_TABLES:
        pats = [re.compile(rf'public\."?{t}\b')]
        if "_" in t:  # distinctive enough to match bare ("{DB_SCHEMA}.stance_response")
            pats.append(re.compile(rf"\b{t}\b"))
        cls = classes.get(t)
        if cls:
            pats.append(
                re.compile(
                    rf"(?:query|get|select)\(\s*{cls}\b|\b{cls}\.\w+\s*(?:==|!=|\.)"
                )
            )
        out[t] = pats
    return out


def test_no_cached_route_reads_a_table_left_out_of_the_hash(api_main):
    modules = _cached_get_modules(api_main)
    assert modules, "no cached GET routes found"
    patterns = _reads_patterns()
    found = []
    for f, paths in modules.items():
        text = f.read_text(encoding="utf-8", errors="ignore")
        for t, pats in patterns.items():
            if any(p.search(text) for p in pats):
                found.append((f.name, t, paths[0]))
    assert not found, (
        "a cached route reads a table left out of the data version; move the table to "
        f"RUNTIME_WRITTEN_SERVED_TABLES or stop caching the route: {found}"
    )


def test_the_scan_sees_a_left_out_table_read_by_a_route():
    """The guard above would have caught the stance results (they read stance_response)."""
    text = (API_DIR / "routes" / "stance.py").read_text(encoding="utf-8")
    assert any(p.search(text) for p in _reads_patterns()["stance_response"])


def _call(mw, path, query=b""):
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg):
        sent.append(msg)

    scope = {
        "type": "http",
        "method": "GET",
        "path": path,
        "query_string": query,
        "headers": [],
    }
    asyncio.run(mw(scope, receive, send))
    start = next(m for m in sent if m["type"] == "http.response.start")
    return dict(start["headers"])


@pytest.mark.parametrize(
    "path",
    [
        "/api/stance/packs/data_centers/results",
        "/api/stance/packs/data_centers/choice-results",
        "/api/stance/packs",
    ],
)
def test_stance_answers_with_a_player_id_are_never_stored(api_main, path):
    from core_lib.http.response_cache import ResponseCacheMiddleware

    calls = []

    async def app(scope, receive, send):
        calls.append(scope["path"])
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": b'{"your": null}'})

    async def version():
        return "v1"

    from dataclasses import replace

    mw = ResponseCacheMiddleware(
        app,
        config=replace(api_main.response_cache_config, shared_dir=None),
        version=version,
    )
    q = b"player_id=00000000-0000-4000-8000-000000000001"
    for _ in range(2):
        headers = _call(mw, path, q)
        assert b"x-cache" not in headers
        assert b"cache-control" not in headers  # so a CDN won't keep it either
    assert calls == [path, path]
    assert len(mw.cache) == 0


def test_a_cached_prefix_is_still_stored(api_main):
    """Control for the test above: the same harness does store a cached route."""
    from core_lib.http.response_cache import ResponseCacheMiddleware

    async def app(scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": b"{}"})

    async def version():
        return "v1"

    from dataclasses import replace

    mw = ResponseCacheMiddleware(
        app,
        config=replace(api_main.response_cache_config, shared_dir=None),
        version=version,
    )
    assert _call(mw, "/api/topics")[b"x-cache"] == b"MISS"
    assert _call(mw, "/api/topics")[b"x-cache"] == b"HIT"
