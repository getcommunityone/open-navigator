"""#400: /api/jurisdiction/{id}/meeting-documents must not return school-district docs for a colliding city geoid.

Uses a disposable database ending in ``_test`` inside the throwaway ``seeded_db``
Postgres cluster (``tests/db/conftest.py``), never touching any live warehouse database.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import psycopg2
import pytest

from api.routes.jurisdiction_meeting_documents import (
    _MEETING_DOCUMENTS_SQL,
    _normalize_jurisdiction_type,
)
from tests.test_failure_grid_800 import is_disposable_dsn


def _pg_sql() -> str:
    # Convert asyncpg $1/$2 placeholders to psycopg2 %s for sync execution against seeded_db.
    return _MEETING_DOCUMENTS_SQL.replace("$1", "%(jid)s").replace("$2", "%(jtype)s")


@pytest.fixture
def colliding_docs_conn(seeded_db: str) -> Iterator[object]:
    db_name = "meeting_docs_collision_400_test"
    test_dsn = seeded_db.replace("/postgres?", f"/{db_name}?")
    assert is_disposable_dsn(test_dsn)

    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
            cur.execute(f"CREATE DATABASE {db_name}")

        conn = psycopg2.connect(test_dsn)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE public.event_meeting_document (
                        event_meeting_document_id text PRIMARY KEY,
                        event_meeting_id integer,
                        jurisdiction_id text NOT NULL,
                        jurisdiction_type text NOT NULL,
                        census_geoid text NOT NULL,
                        doc_date date,
                        body_name text,
                        meeting_title text,
                        document_type text NOT NULL,
                        document_url text NOT NULL,
                        source text NOT NULL
                    );
                    """
                )
                cur.executemany(
                    """
                    INSERT INTO public.event_meeting_document
                        (event_meeting_document_id, event_meeting_id, jurisdiction_id, jurisdiction_type,
                         census_geoid, doc_date, body_name, document_type, document_url, source)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    [
                        (
                            "city-doc-1",
                            10,
                            "tuscaloosa_0177256",
                            "municipality",
                            "0177256",
                            date(2026, 4, 1),
                            "council",
                            "agenda",
                            "https://tuscaloosa.gov/agenda.pdf",
                            "scraped_meetings",
                        ),
                        (
                            "sd-doc-1",
                            11,
                            "colliding_isd_0177256",
                            "school_district",
                            "0177256",
                            date(2026, 4, 1),
                            "board",
                            "agenda",
                            "https://colliding-isd.edu/agenda.pdf",
                            "scraped_meetings",
                        ),
                    ],
                )
            conn.commit()
            yield conn
        finally:
            conn.close()
    finally:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
        admin.close()


@pytest.mark.db
def test_colliding_city_geoid_never_returns_school_district_documents(colliding_docs_conn) -> None:
    sql = _pg_sql()
    with colliding_docs_conn.cursor() as cur:
        # Bare 7-digit city geoid (default lookup from UI): returns ONLY the city doc.
        cur.execute(sql, {"jid": "0177256", "jtype": _normalize_jurisdiction_type(None)})
        rows = cur.fetchall()
        assert [r[4] for r in rows] == ["https://tuscaloosa.gov/agenda.pdf"]

        # Explicit ?jurisdiction_type=school_district with the same 7-digit geoid: returns ONLY the school district doc.
        cur.execute(sql, {"jid": "0177256", "jtype": _normalize_jurisdiction_type("school_district")})
        rows = cur.fetchall()
        assert [r[4] for r in rows] == ["https://colliding-isd.edu/agenda.pdf"]

        # Full canonical school district jurisdiction_id without jurisdiction_type: returns ONLY the school district doc.
        cur.execute(sql, {"jid": "colliding_isd_0177256", "jtype": _normalize_jurisdiction_type(None)})
        rows = cur.fetchall()
        assert [r[4] for r in rows] == ["https://colliding-isd.edu/agenda.pdf"]
