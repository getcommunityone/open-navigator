"""
Database connection and session management
"""
import os
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import Depends
from loguru import logger
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from typing import Any, AsyncGenerator, Generator

from api.models import Base

# Database URL priority:
# 1. NEON_DATABASE_URL_DEV (local development with PostgreSQL)
# 2. NEON_DATABASE_URL (production Neon PostgreSQL)
# 3. DATABASE_URL (backwards compatibility)
# 4. SQLite fallback (no setup required)
DATABASE_URL = os.getenv(
    "NEON_DATABASE_URL_DEV",
    os.getenv(
        "NEON_DATABASE_URL",
        os.getenv(
            "DATABASE_URL",
            "sqlite:///./data/users.db"
        )
    )
)

def sqlalchemy_url(url: str) -> str:
    """The URL the ORM engine uses: PostgreSQL always names the psycopg2 driver.

    SQLAlchemy 2.1 changed the default driver for ``postgresql://`` from psycopg2 to
    psycopg 3, which isn't installed (only ``psycopg2-binary`` is), so an implicit
    driver made ``api.main`` fail at import (#282). ``postgres://`` and
    ``postgresql://`` get ``+psycopg2``; a URL that already names a driver, and
    SQLite, are left as they are.
    """
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url


# The asyncpg pools elsewhere read the plain URL; only the ORM engine gets the driver.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# ---------------------------------------------------------------------------
# Serving schema (gold/public split).
#
# The warehouse is split into two Postgres schemas in open_navigator:
#   * `public` — ONLY the API-served relations, as views over gold; the
#     person-graph PII is absent and `contact_official` is PII-light. This is
#     what the PUBLIC API serves (default).
#   * `gold`   — the FULL warehouse (incl. the person graph, un-redacted). A
#     PRIVATE/internal API instance reads this by setting API_DB_SCHEMA=gold.
#
# API_DB_SCHEMA names the DATA schema (default `public`). Table references in
# route SQL are UNqualified so they resolve via search_path. The data pools
# (asyncpg) use `search_path = <API_DB_SCHEMA>, public` — the data schema first,
# `public` as the fallback for the operational/ORM tables (user/social_follows/
# prefs) which ALWAYS live in public. The ORM engine below uses `public` FIRST
# so auth tables never get shadowed into gold by create_all.
# See dbt_project/macros/publish_public_serving.sql.
# ---------------------------------------------------------------------------
DB_SCHEMA = os.getenv("API_DB_SCHEMA", "public").strip() or "public"
# NOTE: no spaces in these search_path strings — they feed libpq's `-csearch_path=`
# options below, and libpq splits the options value on whitespace (a space turns
# "public, gold" into the malformed search_path "public,"). Commas only.
#: search_path for raw DATA reads (asyncpg pools): data schema first, public fallback.
DATA_SEARCH_PATH = DB_SCHEMA if DB_SCHEMA == "public" else f"{DB_SCHEMA},public"


async def create_serving_pool(dsn: str, **kwargs: Any) -> Any:
    """An asyncpg pool for serving queries: the data search path, and Postgres's JIT compiler off (#4140).

    JIT compiles a query the planner expects to be large before running it. On our search counts that cost more than
    the query: "data centers" took 22.9 s with it and 1.3 s without. Both are startup settings, so asyncpg's reset
    between uses keeps them. A connection pooler may refuse ``jit`` at startup; the pool then opens without it.
    """
    import asyncpg

    settings = {"search_path": DATA_SEARCH_PATH}
    try:
        return await asyncpg.create_pool(dsn, server_settings={**settings, "jit": "off"}, **kwargs)
    except asyncpg.exceptions.ProtocolViolationError as e:
        logger.warning("Database refused jit=off at startup; opening the pool without it: {}", type(e).__name__)
        return await asyncpg.create_pool(dsn, server_settings=settings, **kwargs)
#: search_path for the ORM/auth engine: public FIRST so operational tables stay in public.
_ORM_SEARCH_PATH = "public" if DB_SCHEMA == "public" else f"public,{DB_SCHEMA}"

def orm_connect_args(url: str) -> dict:
    """libpq connect args for the ORM/auth engine (#367).

    Pins ``search_path`` (public first) with a startup ``options`` parameter, except
    on a Neon *pooled* endpoint (host contains ``-pooler``): PgBouncer rejects
    startup ``options`` ("unsupported startup parameter in options: search_path"),
    which failed every ORM connection and took sign-in down. There the server
    default ``"$user", public`` already resolves the ORM tables to ``public``.
    """
    host = urlparse(url).hostname or ""
    if "-pooler" in host:
        if _ORM_SEARCH_PATH != "public":
            logger.warning(
                "Neon pooled host {}: search_path pin {!r} not applied (pooler rejects "
                "startup options); ORM tables resolve via the default search_path.",
                host,
                _ORM_SEARCH_PATH,
            )
        return {}
    return {"options": f"-csearch_path={_ORM_SEARCH_PATH}"}


# Create engine
if "sqlite" in DATABASE_URL:
    # SQLite needs special handling for concurrent access
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
else:
    # PostgreSQL configuration
    engine = create_engine(
        sqlalchemy_url(DATABASE_URL),
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        # Pin the ORM/auth search_path (public-first) so Base.metadata.create_all
        # always targets public even when a private instance serves data from gold.
        connect_args=orm_connect_args(DATABASE_URL),
    )

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# ---------------------------------------------------------------------------
# Admin login (#4171, step 3 of #4168).
#
# Admin routes read and write the private `ops` tables through their own login
# (`api_admin`), so a bug in a public route can't reach them. Until the roles
# exist (and always on a local machine) NEON_DATABASE_URL_ADMIN is unset and the
# admin engine uses the main URL.
# ---------------------------------------------------------------------------
def _admin_database_url() -> str:
    """The admin login's URL: NEON_DATABASE_URL_ADMIN, else the main URL."""
    url = os.getenv("NEON_DATABASE_URL_ADMIN") or DATABASE_URL
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


ADMIN_DATABASE_URL = _admin_database_url()

if ADMIN_DATABASE_URL == DATABASE_URL:
    # Same login: share the engine rather than open a second pool to one database.
    admin_engine = engine
else:
    admin_engine = create_engine(
        sqlalchemy_url(ADMIN_DATABASE_URL),
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=5,
        connect_args=orm_connect_args(ADMIN_DATABASE_URL),
    )

AdminSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=admin_engine)


def init_db():
    """Create all tables"""
    Base.metadata.create_all(bind=engine)
    print(f"✅ Database initialized at: {DATABASE_URL}")


def _is_postgres_bind(bind: Any) -> bool:
    return bool(bind is not None and getattr(getattr(bind, "dialect", None), "name", None) == "postgresql")


@event.listens_for(Session, "after_begin")
def _apply_rls_user_id_on_begin(session: Session, transaction: Any, connection: Any) -> None:
    """Re-apply transaction-local ``app.user_id`` whenever a Postgres transaction starts (#4172)."""
    uid = session.info.get("rls_user_id")
    if uid is not None and getattr(getattr(connection, "dialect", None), "name", None) == "postgresql":
        connection.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(int(uid))})


def set_rls_user_id(db: Session, user_id: int) -> None:
    """Scope a SQLAlchemy session's Postgres transactions to ``user_id`` via ``SET LOCAL app.user_id`` (#4172)."""
    uid = int(user_id)
    db.info["rls_user_id"] = uid
    if db.in_transaction() and _is_postgres_bind(db.get_bind()):
        db.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(uid)})


@asynccontextmanager
async def asyncpg_user_transaction(
    pool_or_conn: Any, user_id: int | None
) -> AsyncGenerator[Any, None]:
    """Run an asyncpg transaction scoped to ``user_id`` via ``set_config('app.user_id', ..., true)`` (#4172).

    With ``user_id=None`` no setting is applied so RLS policies fail closed (0 rows). Because
    ``is_local=true``, Postgres automatically clears the setting when the transaction ends,
    preventing carryover on pooled connections.
    """
    if hasattr(pool_or_conn, "acquire"):
        async with pool_or_conn.acquire() as conn:
            async with conn.transaction():
                if user_id is not None:
                    await conn.execute(
                        "SELECT set_config('app.user_id', $1, true)", str(int(user_id))
                    )
                yield conn
    else:
        async with pool_or_conn.transaction():
            if user_id is not None:
                await pool_or_conn.execute(
                    "SELECT set_config('app.user_id', $1, true)", str(int(user_id))
                )
            yield pool_or_conn


def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency for FastAPI
    
    Usage:
        @app.get("/users")
        def get_users(db: Session = Depends(get_db)):
            return db.query(User).all()
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.info.pop("rls_user_id", None)
        db.close()


def get_admin_db(shared: Session = Depends(get_db)) -> Generator[Session, None, None]:
    """
    Database session on the admin login (``NEON_DATABASE_URL_ADMIN``).

    Only for routes that also depend on ``require_admin``; a test enforces it.
    With no separate admin URL the admin login is the main one, so the request's
    ordinary session is reused (a session opens its connection only on first use).
    """
    if admin_engine is engine:
        yield shared
        return
    db = AdminSessionLocal()
    try:
        yield db
    finally:
        db.close()
