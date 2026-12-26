"""Migration 128 enables row-level security for a reader's own rows (#4172)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from api.database import asyncpg_user_transaction, set_rls_user_id

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "packages/hosting/scripts/neon/migrations"
DB_NAME = "rls_test_4172"
PUB_ROLE = "rls_pub_4172"
ADM_ROLE = "rls_adm_4172"
M112 = "112_create_public_reader_role.sql"
M126 = "126_create_ops_schema_and_api_roles.sql"
M127 = "127_move_admin_tables_to_ops.sql"
M128 = "128_row_level_security_own_rows.sql"


def _migration(name: str) -> str:
    path = MIGRATIONS / name
    assert path.exists(), name
    return path.read_text(encoding="utf-8")


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


def _dsn_as(dsn: str, user: str) -> str:
    parts = urlsplit(dsn)
    netloc = f"{user}@"
    return urlunsplit(parts._replace(netloc=netloc))


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


async def _fetch(dsn: str, query: str, *args):
    conn = await asyncpg.connect(dsn)
    try:
        return await conn.fetch(query, *args)
    finally:
        await conn.close()


def _setup_schema_and_seed(dsn: str) -> None:
    ddl = """
    CREATE TABLE public."user" (
        user_id serial PRIMARY KEY,
        email text UNIQUE NOT NULL
    );
    CREATE TABLE public.social_follows (
        id serial PRIMARY KEY,
        follower_id int NOT NULL REFERENCES public."user"(user_id) ON DELETE CASCADE,
        target text NOT NULL
    );
    CREATE TABLE public.user_locations (
        id serial PRIMARY KEY,
        user_id int NOT NULL REFERENCES public."user"(user_id) ON DELETE CASCADE,
        city text NOT NULL
    );
    CREATE TABLE public.user_lens_prefs (
        user_id int NOT NULL REFERENCES public."user"(user_id) ON DELETE CASCADE,
        lens_slug text NOT NULL,
        PRIMARY KEY (user_id, lens_slug)
    );
    CREATE TABLE public.user_signal_prefs (
        user_id int NOT NULL REFERENCES public."user"(user_id) ON DELETE CASCADE,
        signal_slug text NOT NULL,
        PRIMARY KEY (user_id, signal_slug)
    );
    CREATE TABLE public.proximity_alerts (
        id serial PRIMARY KEY,
        user_id int NOT NULL REFERENCES public."user"(user_id) ON DELETE CASCADE,
        label text NOT NULL
    );
    CREATE TABLE public.user_email_pref (
        user_id int PRIMARY KEY REFERENCES public."user"(user_id) ON DELETE CASCADE,
        weekly_enabled boolean NOT NULL DEFAULT true
    );
    CREATE TABLE public.user_phone (
        user_id int PRIMARY KEY REFERENCES public."user"(user_id) ON DELETE CASCADE,
        phone_e164 text NOT NULL
    );
    CREATE TABLE public.email_unsubscribe_event (
        email_unsubscribe_event_id bigserial PRIMARY KEY,
        user_id int NOT NULL REFERENCES public."user"(user_id) ON DELETE CASCADE,
        reason text
    );
    CREATE TABLE public.user_neighborhood (
        user_id int PRIMARY KEY REFERENCES public."user"(user_id) ON DELETE CASCADE,
        geoid text NOT NULL
    );
    CREATE TABLE public.speaker_claim (
        speaker_claim_id serial PRIMARY KEY,
        public_comment_id text,
        user_id int REFERENCES public."user"(user_id) ON DELETE SET NULL,
        requested_action text NOT NULL,
        status text NOT NULL DEFAULT 'pending'
    );
    CREATE TABLE public.person_claim (
        person_claim_id serial PRIMARY KEY,
        person_id text NOT NULL,
        user_id int NOT NULL REFERENCES public."user"(user_id) ON DELETE CASCADE,
        status text NOT NULL DEFAULT 'pending'
    );
    CREATE TABLE public.person_profile_edit (
        person_profile_edit_id serial PRIMARY KEY,
        person_claim_id int NOT NULL REFERENCES public.person_claim(person_claim_id) ON DELETE CASCADE,
        field text NOT NULL,
        new_value text NOT NULL
    );
    CREATE TABLE public.community_site_claim (
        community_site_claim_id serial PRIMARY KEY,
        jurisdiction_id text NOT NULL,
        user_id int NOT NULL REFERENCES public."user"(user_id) ON DELETE CASCADE,
        status text NOT NULL DEFAULT 'pending'
    );
    CREATE TABLE public.contact_submission (
        contact_submission_id serial PRIMARY KEY,
        sender_name text NOT NULL,
        subject text NOT NULL
    );
    CREATE TABLE public.obituary_removal_request (
        request_id serial PRIMARY KEY,
        reason text NOT NULL
    );
    """
    seed = """
    INSERT INTO public."user" (user_id, email) VALUES (1, 'one@example.test'), (2, 'two@example.test');
    INSERT INTO public.social_follows (follower_id, target) VALUES (1, 'al'), (2, 'ga');
    INSERT INTO public.user_locations (user_id, city) VALUES (1, 'Testville'), (2, 'Othertown');
    INSERT INTO public.user_lens_prefs (user_id, lens_slug) VALUES (1, 'housing'), (2, 'roads');
    INSERT INTO public.user_signal_prefs (user_id, signal_slug) VALUES (1, 'votes'), (2, 'news');
    INSERT INTO public.proximity_alerts (user_id, label) VALUES (1, 'a1'), (2, 'a2');
    INSERT INTO public.user_email_pref (user_id, weekly_enabled) VALUES (1, true), (2, false);
    INSERT INTO public.user_phone (user_id, phone_e164) VALUES (1, '+15550000001'), (2, '+15550000002');
    INSERT INTO public.email_unsubscribe_event (user_id, reason) VALUES (1, 'r1'), (2, 'r2');
    INSERT INTO public.user_neighborhood (user_id, geoid) VALUES (1, '010730001001'), (2, '011010002002');
    INSERT INTO public.speaker_claim (public_comment_id, user_id, requested_action, status) VALUES
        ('c1', 1, 'claim', 'pending'),
        ('c2', 2, 'correct', 'pending'),
        ('c3', NULL, 'hide', 'approved');
    INSERT INTO public.person_claim (person_claim_id, person_id, user_id, status) VALUES
        (10, 'p1', 1, 'pending'),
        (20, 'p2', 2, 'pending');
    INSERT INTO public.person_profile_edit (person_claim_id, field, new_value) VALUES
        (10, 'title', 'Member'),
        (20, 'title', 'Chair');
    INSERT INTO public.community_site_claim (jurisdiction_id, user_id, status) VALUES
        ('j1', 1, 'pending'),
        ('j2', 2, 'pending');
    INSERT INTO public.contact_submission (sender_name, subject) VALUES ('Alice', 'Hello');
    INSERT INTO public.obituary_removal_request (reason) VALUES ('family request');
    """
    asyncio.run(_run(dsn, ddl, seed))


@pytest.fixture()
def rls_db(seeded_db):
    asyncio.run(
        _run(
            seeded_db,
            f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)",
            f"CREATE DATABASE {DB_NAME}",
        )
    )
    dsn = _dsn_for(seeded_db, DB_NAME)
    _setup_schema_and_seed(dsn)
    asyncio.run(
        _run(
            dsn,
            _migration(M112),
            _migration(M126),
            _migration(M127),
            _migration(M128),
            _migration(M128),  # idempotent second run
            f"DROP ROLE IF EXISTS {PUB_ROLE}",
            f"DROP ROLE IF EXISTS {ADM_ROLE}",
            f"CREATE ROLE {PUB_ROLE} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE IN ROLE api_public",
            f"CREATE ROLE {ADM_ROLE} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE IN ROLE api_admin",
        )
    )
    try:
        yield dsn
    finally:
        asyncio.run(
            _run(
                seeded_db,
                f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)",
                f"DROP ROLE IF EXISTS {PUB_ROLE}",
                f"DROP ROLE IF EXISTS {ADM_ROLE}",
            )
        )


def test_rls_own_rows_missing_id_and_admin_all(rls_db):
    pub_dsn = _dsn_as(rls_db, PUB_ROLE)
    adm_dsn = _dsn_as(rls_db, ADM_ROLE)

    async def check():
        # 1. Reader 1 sees ONLY reader 1's rows (and NOT reader 2 or orphaned speaker_claim).
        c1 = await asyncpg.connect(pub_dsn)
        try:
            async with asyncpg_user_transaction(c1, 1) as conn:
                assert [r["user_id"] for r in await conn.fetch('SELECT user_id FROM public."user"')] == [1]
                assert [r["follower_id"] for r in await conn.fetch("SELECT follower_id FROM public.social_follows")] == [1]
                assert [r["user_id"] for r in await conn.fetch("SELECT user_id FROM public.user_locations")] == [1]
                assert [r["user_id"] for r in await conn.fetch("SELECT user_id FROM public.user_lens_prefs")] == [1]
                assert [r["user_id"] for r in await conn.fetch("SELECT user_id FROM public.user_signal_prefs")] == [1]
                assert [r["user_id"] for r in await conn.fetch("SELECT user_id FROM public.proximity_alerts")] == [1]
                assert [r["user_id"] for r in await conn.fetch("SELECT user_id FROM public.user_email_pref")] == [1]
                assert [r["user_id"] for r in await conn.fetch("SELECT user_id FROM public.user_phone")] == [1]
                assert [r["user_id"] for r in await conn.fetch("SELECT user_id FROM public.email_unsubscribe_event")] == [1]
                assert [r["user_id"] for r in await conn.fetch("SELECT user_id FROM public.user_neighborhood")] == [1]
                assert [r["public_comment_id"] for r in await conn.fetch("SELECT public_comment_id FROM ops.speaker_claim")] == ["c1"]
                assert [r["person_claim_id"] for r in await conn.fetch("SELECT person_claim_id FROM ops.person_claim")] == [10]
                assert [r["person_claim_id"] for r in await conn.fetch("SELECT person_claim_id FROM ops.person_profile_edit")] == [10]
                assert [r["jurisdiction_id"] for r in await conn.fetch("SELECT jurisdiction_id FROM ops.community_site_claim")] == ["j1"]

                # Writing another user's row is blocked by WITH CHECK.
                with pytest.raises(asyncpg.InsufficientPrivilegeError):
                    async with conn.transaction():
                        await conn.execute("INSERT INTO public.user_locations (user_id, city) VALUES (2, 'Spoof')")
        finally:
            await c1.close()

        # 2. Missing app.user_id and empty-string app.user_id both fail closed with 0 rows and no cast error.
        conn = await asyncpg.connect(pub_dsn)
        try:
            for setting in (None, ""):
                async with conn.transaction():
                    if setting is not None:
                        await conn.execute("SELECT set_config('app.user_id', $1, true)", setting)
                    for tbl in (
                        'public."user"',
                        "public.social_follows",
                        "public.user_locations",
                        "public.user_email_pref",
                        "public.user_neighborhood",
                        "ops.speaker_claim",
                        "ops.person_claim",
                        "ops.person_profile_edit",
                        "ops.community_site_claim",
                    ):
                        assert await conn.fetchval(f"SELECT count(*) FROM {tbl}") == 0, (setting, tbl)

            # 3. Anonymous insert-only ops tables: INSERT works, SELECT is denied.
            async with conn.transaction():
                await conn.execute("INSERT INTO ops.contact_submission (sender_name, subject) VALUES ('Bob', 'Hi')")
                await conn.execute("INSERT INTO ops.obituary_removal_request (reason) VALUES ('remove me')")
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await conn.fetch("SELECT * FROM ops.contact_submission")
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await conn.fetch("SELECT * FROM ops.obituary_removal_request")
        finally:
            await conn.close()

        # 4. Admin sees all rows across public and ops tables.
        adm = await asyncpg.connect(adm_dsn)
        try:
            assert await adm.fetchval('SELECT count(*) FROM public."user"') == 2
            assert await adm.fetchval("SELECT count(*) FROM public.social_follows") == 2
            assert await adm.fetchval("SELECT count(*) FROM ops.speaker_claim") == 3
            assert await adm.fetchval("SELECT count(*) FROM ops.person_profile_edit") == 2
            assert await adm.fetchval("SELECT count(*) FROM ops.contact_submission") == 2
            assert await adm.fetchval("SELECT count(*) FROM ops.obituary_removal_request") == 2
        finally:
            await adm.close()

    asyncio.run(check())


def test_rls_pooled_connection_never_carries_over_asyncpg(rls_db):
    pub_dsn = _dsn_as(rls_db, PUB_ROLE)

    async def check():
        pool = await asyncpg.create_pool(pub_dsn, min_size=1, max_size=1)
        try:
            async with asyncpg_user_transaction(pool, 1) as c1:
                assert [r["city"] for r in await c1.fetch("SELECT city FROM public.user_locations")] == ["Testville"]
                pid1 = await c1.fetchval("SELECT pg_backend_pid()")

            async with asyncpg_user_transaction(pool, None) as c_none:
                assert await c_none.fetchval("SELECT pg_backend_pid()") == pid1
                assert await c_none.fetchval("SELECT count(*) FROM public.user_locations") == 0

            async with asyncpg_user_transaction(pool, 2) as c2:
                assert await c2.fetchval("SELECT pg_backend_pid()") == pid1
                assert [r["city"] for r in await c2.fetch("SELECT city FROM public.user_locations")] == ["Othertown"]
        finally:
            await pool.close()

    asyncio.run(check())


def test_rls_pooled_connection_sqlalchemy_after_begin_and_isolation(rls_db):
    parts = urlsplit(rls_db)
    sa_url = f"postgresql+psycopg2://{PUB_ROLE}@/{parts.path.lstrip('/')}?{parts.query}"
    engine = create_engine(sa_url, pool_size=1, max_overflow=0)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        s1 = factory()
        try:
            set_rls_user_id(s1, 1)
            assert s1.execute(text("SELECT city FROM public.user_locations")).scalars().all() == ["Testville"]
            pid1 = s1.execute(text("SELECT pg_backend_pid()")).scalar_one()
            s1.commit()
            # After commit, a second query starts a new transaction; after_begin re-applies app.user_id.
            assert s1.execute(text("SELECT city FROM public.user_locations")).scalars().all() == ["Testville"]
            s1.commit()
        finally:
            s1.info.pop("rls_user_id", None)
            s1.close()

        # Next session reusing the exact same pooled connection sees 0 rows.
        s2 = factory()
        try:
            assert s2.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid1
            assert s2.execute(text("SELECT count(*) FROM public.user_locations")).scalar_one() == 0
        finally:
            s2.close()
    finally:
        engine.dispose()
