---
sidebar_position: 69
title: agile_navigator build plan, part 1 (database and keys)
description: Task-by-task plan for #2909, the agile_navigator database, its migrations, the key inventory, its admin page and the publish command.
---

# agile_navigator build plan, part 1: the database and keys

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a private `agile_navigator` database with a `credential` table, kept current from `.env` names, shown on
`/admin/credentials`, and a guarded command that can copy it to Lakebase.

**Architecture:** a new uv workspace library, `packages/agile` (import name `agile`), owns the database. It holds
versioned SQL migrations, a small psycopg2 store, the CLIs (`agile.migrate`, `agile.credentials`, `agile.publish`) and
their tests. The API adds one admin-only router that calls the store in a thread pool. The web app adds one admin page.
Design: [agile_navigator](./agile-navigator.md). Issue:
[#2909](https://github.com/getcommunityone/open-navigator/issues/2909).

**Tech stack:** Python 3.11, psycopg2 (already pinned in `requirements.txt`), httpx, loguru, FastAPI, React +
TanStack Query, pytest, vitest.

## Global constraints

- The database name is exactly `agile_navigator`. Tests use `agile_navigator_test` only, and the test fixture refuses
  any other name.
- Never set `TEST_PG_DSN` or any test DSN to `open_navigator` or `agile_navigator`.
- No column, log line, API field or test fixture may hold a key's value. Only `.env` **names** are read.
- New code goes in `packages/`, never `scripts/`. CLIs are `python -m agile.<module>` with argparse `main()`.
- Logging uses `from loguru import logger`.
- `agile.publish` is never run against Lakebase while building this. Its tests use a fake connection.
- Conventional Commits; branch `feat/2909-agile-credentials`; the PR says `Closes #2909`.

## Files

| File | Responsibility |
|---|---|
| `packages/agile/pyproject.toml` | Package metadata |
| `packages/agile/src/agile/__init__.py` | Version only |
| `packages/agile/src/agile/db.py` | Connection settings and the database-name guard |
| `packages/agile/src/agile/migrations/0001_credential.sql` | The `credential` table |
| `packages/agile/src/agile/migrate.py` | Creates the database if needed and applies migrations in order |
| `packages/agile/src/agile/credentials.py` | The store (list, update), the `.env` sync and expiry lookups, and its CLI |
| `packages/agile/src/agile/publish.py` | Copy to Lakebase, with the target guard |
| `packages/agile/tests/conftest.py` | The throwaway `agile_navigator_test` database |
| `packages/agile/tests/test_*.py` | Tests per module |
| `api/routes/admin_credentials.py` | `GET/PUT /api/admin/credentials` |
| `api/main.py`, `api/app.py` | Register the router |
| `tests/test_api_admin_credentials.py` | Route tests |
| `web_app/src/api/credentials.ts`, `web_app/src/pages/CredentialsAdminPage.tsx` (+ test) | Client and page |
| `web_app/src/App.tsx`, `web_app/src/components/AdminLayout.tsx` | Route and nav tab |
| `.github/workflows/ci-build-test.yml` | Install `packages/agile` where the API is installed |
| `.env.example` | `AGILE_DATABASE_URL`, `AGILE_LAKEBASE_DATABASE_URL` |

---

### Task 1: Package, connection guard and migrations

**Files:**
- Create: `packages/agile/pyproject.toml`, `packages/agile/src/agile/__init__.py`, `packages/agile/src/agile/db.py`,
  `packages/agile/src/agile/migrations/0001_credential.sql`, `packages/agile/src/agile/migrate.py`,
  `packages/agile/tests/conftest.py`, `packages/agile/tests/test_migrate.py`

**Interfaces:**
- Produces: `agile.db.database_name(dsn: str) -> str`; `agile.db.require_database(dsn: str, allowed: set[str]) -> None`
  (raises `ValueError`); `agile.db.local_dsn() -> str` (reads `AGILE_DATABASE_URL`, raises `RuntimeError` when unset);
  `agile.migrate.apply(dsn: str) -> list[str]` (the versions applied now); the pytest fixture `agile_dsn` (a migrated
  `agile_navigator_test` DSN, emptied per test).

- [ ] **Step 1: Write the package metadata**

```toml
# packages/agile/pyproject.toml
[build-system]
requires = ["setuptools>=84.1.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "communityone-agile"
version = "0.1.0"
description = "agile_navigator: the private operations database (key inventory, data requests, donations), #2908."
requires-python = ">=3.11.5"
dependencies = ["psycopg2-binary>=2.9", "httpx>=0.25", "loguru>=0.7", "python-dotenv>=1.0"]

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
agile = ["migrations/*.sql"]
```

```python
# packages/agile/src/agile/__init__.py
"""agile_navigator, the private operations database (#2908)."""

__version__ = "0.1.0"
```

- [ ] **Step 2: Write the failing tests**

```python
# packages/agile/tests/conftest.py
"""A throwaway agile_navigator_test database. Refuses any other name (never the live databases)."""
from __future__ import annotations

import os

import psycopg2
import pytest

from agile import migrate
from agile.db import require_database

ADMIN_DSN = os.getenv("AGILE_TEST_ADMIN_DSN", "postgresql://postgres:<your-local-password>@localhost:5433/postgres")
TEST_DSN = os.getenv("AGILE_TEST_DSN", "postgresql://postgres:<your-local-password>@localhost:5433/agile_navigator_test")


@pytest.fixture(scope="session")
def _migrated() -> str:
    require_database(TEST_DSN, {"agile_navigator_test"})
    try:
        migrate.ensure_database(TEST_DSN, admin_dsn=ADMIN_DSN)
    except psycopg2.OperationalError as e:
        pytest.skip(f"no local Postgres for agile tests: {e}")
    migrate.apply(TEST_DSN)
    return TEST_DSN


@pytest.fixture()
def agile_dsn(_migrated: str) -> str:
    with psycopg2.connect(_migrated) as conn, conn.cursor() as cur:
        cur.execute("TRUNCATE credential RESTART IDENTITY")
    return _migrated
```

```python
# packages/agile/tests/test_migrate.py
import psycopg2
import pytest

from agile import migrate
from agile.db import database_name, require_database


def test_database_name_reads_the_path():
    assert database_name("postgresql://u:p@h:5433/agile_navigator") == "agile_navigator"
    assert database_name("postgresql://u:p@h/agile_navigator?sslmode=require") == "agile_navigator"


def test_require_database_refuses_others():
    with pytest.raises(ValueError, match="open_navigator"):
        require_database("postgresql://u:p@h/open_navigator", {"agile_navigator"})


def test_apply_is_idempotent(agile_dsn):
    assert migrate.apply(agile_dsn) == []  # already applied by the fixture


def test_credential_has_no_value_column(agile_dsn):
    with psycopg2.connect(agile_dsn) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'credential'"
        )
        cols = {r[0] for r in cur.fetchall()}
    assert "env_var" in cols and "expires_on" in cols
    assert not cols & {"value", "secret", "token", "api_key", "key_value", "password"}
```

- [ ] **Step 3: Run them to see them fail**

Run: `cd packages/agile && ../../.venv/bin/python -m pytest -q tests/test_migrate.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'agile'` (install first:
`../../.venv/bin/pip install --no-deps -e .`, then the failure is `cannot import name 'migrate'`).

- [ ] **Step 4: Write the connection guard**

```python
# packages/agile/src/agile/db.py
"""Connection settings for agile_navigator and the guard that keeps it apart from the warehouse."""
from __future__ import annotations

import os
from urllib.parse import urlparse

DATABASE = "agile_navigator"


def database_name(dsn: str) -> str:
    """The database a Postgres URL points at (its path, without query)."""
    return urlparse(dsn).path.lstrip("/").split("?")[0]


def require_database(dsn: str, allowed: set[str]) -> None:
    """Raise ValueError unless the URL's database is one of ``allowed``."""
    name = database_name(dsn)
    if name not in allowed:
        raise ValueError(f"refusing database {name!r}: only {sorted(allowed)} allowed")


def local_dsn() -> str:
    """The local agile_navigator URL from AGILE_DATABASE_URL (guarded)."""
    dsn = os.getenv("AGILE_DATABASE_URL")
    if not dsn:
        raise RuntimeError("AGILE_DATABASE_URL is not set")
    require_database(dsn, {DATABASE, f"{DATABASE}_test"})
    return dsn
```

- [ ] **Step 5: Write the migration and the runner**

```sql
-- packages/agile/src/agile/migrations/0001_credential.sql
-- #2909: one row per .env setting that holds a secret. The value itself is never stored.
CREATE TABLE credential (
    credential_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    env_var         text NOT NULL UNIQUE CHECK (env_var ~ '^[A-Z][A-Z0-9_]*$'),
    provider        text NOT NULL,
    account         text,
    purpose         text,
    obtained_on     date,
    expires_on      date,
    expiry_source   text NOT NULL DEFAULT 'none' CHECK (expiry_source IN ('provider', 'manual', 'none')),
    renew_url       text,
    plan_tier       text,
    status          text NOT NULL DEFAULT 'unknown'
                    CHECK (status IN ('active', 'out_of_credit', 'revoked', 'unknown')),
    notes           text,
    last_checked_at timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
```

```python
# packages/agile/src/agile/migrate.py
"""Create agile_navigator if needed and apply its SQL migrations in order.

    python -m agile.migrate            # uses AGILE_DATABASE_URL
"""
from __future__ import annotations

import argparse
from importlib.resources import files

import psycopg2
from loguru import logger
from psycopg2 import sql

from agile.db import database_name, local_dsn, require_database

_ALLOWED = {"agile_navigator", "agile_navigator_test"}


def ensure_database(dsn: str, admin_dsn: str) -> None:
    """CREATE DATABASE when it doesn't exist (connects to ``admin_dsn``, normally the postgres database)."""
    require_database(dsn, _ALLOWED)
    name = database_name(dsn)
    conn = psycopg2.connect(admin_dsn)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
            if cur.fetchone() is None:
                cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
                logger.success("Created database {}", name)
    finally:
        conn.close()


def _migrations() -> list[tuple[str, str]]:
    folder = files("agile") / "migrations"
    return sorted((p.name.removesuffix(".sql"), p.read_text()) for p in folder.iterdir() if p.name.endswith(".sql"))


def apply(dsn: str) -> list[str]:
    """Apply every migration not yet recorded in schema_migration; return the versions applied now."""
    require_database(dsn, _ALLOWED)
    applied: list[str] = []
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            "CREATE TABLE IF NOT EXISTS schema_migration ("
            "version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        cur.execute("SELECT version FROM schema_migration")
        done = {r[0] for r in cur.fetchall()}
        for version, body in _migrations():
            if version in done:
                continue
            cur.execute(body)
            cur.execute("INSERT INTO schema_migration (version) VALUES (%s)", (version,))
            applied.append(version)
            logger.info("Applied migration {}", version)
    return applied


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Create agile_navigator and apply its migrations.")
    p.add_argument("--admin-dsn", help="URL of the postgres database, to create agile_navigator if missing")
    args = p.parse_args(argv)
    dsn = local_dsn()
    if args.admin_dsn:
        ensure_database(dsn, admin_dsn=args.admin_dsn)
    done = apply(dsn)
    logger.success("{} migration(s) applied", len(done))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `cd packages/agile && ../../.venv/bin/python -m pytest -q tests/test_migrate.py`
Expected: 4 passed.

- [ ] **Step 7: Commit**

```bash
git add packages/agile
git commit -m "feat(agile): agile_navigator package, database guard and credential migration"
```

---

### Task 2: Credential store and `.env` sync

**Files:**
- Create: `packages/agile/src/agile/credentials.py`, `packages/agile/tests/test_credentials.py`

**Interfaces:**
- Consumes: `agile.db.local_dsn`, `agile.db.require_database`, the `agile_dsn` fixture.
- Produces:
  - `SECRET_NAME_RE` (the pattern for key-like names);
  - `env_secret_names(env_text: str) -> list[str]`;
  - `looks_like_secret(text: str) -> bool`;
  - `sync(dsn: str, names: list[str]) -> int` (rows added);
  - `list_credentials(dsn: str, env_names: set[str], today: date) -> list[dict]`, where each row also has `is_set: bool`
    and `days_to_expiry: int | None`;
  - `update_credential(dsn: str, credential_id: int, fields: dict) -> dict | None`;
  - `EDITABLE: frozenset[str]`;
  - `github_token_expiry(token: str, client: httpx.Client) -> date | None`;
  - `main(argv)` with the subcommand `sync`.

- [ ] **Step 1: Write the failing tests**

```python
# packages/agile/tests/test_credentials.py
from datetime import date

import httpx
import pytest

from agile import credentials as c

ENV = """# comment
GEMINI_API_KEY_1=AIzaFAKE
API_BASE_URL=http://localhost:8001
GITHUB_TOKEN=ghp_FAKE
JWT_SECRET_KEY=x
OPEN_NAVIGATOR_DATABASE_URL=postgresql://u:p@h/db
FRONTEND_URL=http://localhost:5173
"""


def test_env_secret_names_reads_names_only():
    names = c.env_secret_names(ENV)
    assert names == ["GEMINI_API_KEY_1", "GITHUB_TOKEN", "JWT_SECRET_KEY", "OPEN_NAVIGATOR_DATABASE_URL"]
    assert "API_BASE_URL" not in names and "FRONTEND_URL" not in names


def test_looks_like_secret():
    assert c.looks_like_secret("token " + "ghp_" + "a" * 36)  # built from parts so secret scanners stay quiet
    assert c.looks_like_secret("AIza" + "S" * 35)
    assert not c.looks_like_secret("renew in the Google Cloud console")


def test_sync_adds_each_name_once(agile_dsn):
    assert c.sync(agile_dsn, ["GITHUB_TOKEN", "GEMINI_API_KEY_1"]) == 2
    assert c.sync(agile_dsn, ["GITHUB_TOKEN", "HF_TOKEN"]) == 1
    rows = c.list_credentials(agile_dsn, env_names={"GITHUB_TOKEN"}, today=date(2026, 12, 9))
    by = {r["env_var"]: r for r in rows}
    assert by["GITHUB_TOKEN"]["provider"] == "GitHub" and by["GITHUB_TOKEN"]["is_set"] is True
    assert by["HF_TOKEN"]["provider"] == "Hugging Face" and by["HF_TOKEN"]["is_set"] is False


def test_days_to_expiry_and_update(agile_dsn):
    c.sync(agile_dsn, ["GITHUB_TOKEN"])
    row = c.list_credentials(agile_dsn, set(), date(2026, 12, 9))[0]
    out = c.update_credential(agile_dsn, row["credential_id"], {"expires_on": date(2026, 12, 30), "expiry_source": "manual"})
    assert out["expires_on"] == date(2026, 12, 30)
    again = c.list_credentials(agile_dsn, set(), date(2026, 12, 9))[0]
    assert again["days_to_expiry"] == 21


def test_update_rejects_secret_notes_and_unknown_fields(agile_dsn):
    c.sync(agile_dsn, ["GITHUB_TOKEN"])
    cid = c.list_credentials(agile_dsn, set(), date(2026, 12, 9))[0]["credential_id"]
    with pytest.raises(ValueError, match="looks like a key"):
        c.update_credential(agile_dsn, cid, {"notes": "ghp_" + "b" * 36})
    with pytest.raises(ValueError, match="not editable"):
        c.update_credential(agile_dsn, cid, {"env_var": "OTHER"})
    assert c.update_credential(agile_dsn, 999999, {"notes": "x"}) is None


def test_github_token_expiry_reads_the_header():
    def handler(req):
        return httpx.Response(200, headers={"github-authentication-token-expiration": "2027-01-15 10:00:00 UTC"}, json={})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert c.github_token_expiry("t", client) == date(2027, 1, 15)

    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={}))) as client:
        assert c.github_token_expiry("t", client) is None
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd packages/agile && ../../.venv/bin/python -m pytest -q tests/test_credentials.py`
Expected: FAIL with `cannot import name 'credentials'`.

- [ ] **Step 3: Write the module**

```python
# packages/agile/src/agile/credentials.py
"""The key inventory in agile_navigator (#2909). Reads .env NAMES only; a key's value is never stored or logged.

    python -m agile.credentials sync      # add a row per key-like .env name, refresh GitHub's token expiry
"""
from __future__ import annotations

import argparse
import os
import re
from datetime import date, datetime
from pathlib import Path

import httpx
import psycopg2
import psycopg2.extras
from loguru import logger

from agile.db import local_dsn

SECRET_NAME_RE = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|DATABASE_URL|DSN)(_\d+)?$")
_ENV_LINE_RE = re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s*=")
_SECRET_VALUE_RE = re.compile(
    r"(ghp_|gho_|github_pat_|hf_|sk-|AIza|AQ\.|xox[bp]-|dapi)[A-Za-z0-9_\-\.]{16,}|[A-Za-z0-9+/_\-]{40,}"
)

#: Name prefix -> provider, checked in order; anything else gets "Unknown" until the owner fills it in.
PROVIDERS: list[tuple[str, str]] = [
    ("GEMINI_", "Google AI Studio"),
    ("YOUTUBE_", "Google Cloud (YouTube Data API)"),
    ("GOOGLE_", "Google Cloud"),
    ("GITHUB_", "GitHub"),
    ("HF_", "Hugging Face"),
    ("HUGGINGFACE_", "Hugging Face"),
    ("DATABRICKS_", "Databricks"),
    ("LAKEBASE_", "Databricks Lakebase"),
    ("NEON_", "Neon"),
    ("OPENAI_", "OpenAI"),
    ("GROQ_", "Groq"),
    ("DEEPSEEK_", "DeepSeek"),
    ("CENSUS_", "U.S. Census Bureau"),
    ("BLS_", "U.S. Bureau of Labor Statistics"),
    ("FEC_", "U.S. Federal Election Commission"),
    ("DATA_GOV_", "api.data.gov"),
    ("OPENSTATES_", "Open States"),
    ("LEGISTAR_", "Granicus Legistar"),
    ("CLOUDFARE_", "Cloudflare"),
    ("FACEBOOK_", "Meta"),
    ("JEV_", "Prior Labs"),
    ("EVERYORG_", "Every.org"),
    ("PODCASTINDEX_", "Podcast Index"),
    ("LOGODEV_", "Logo.dev"),
    ("DATAVERSE_", "Harvard Dataverse"),
    ("MUNICODE_", "Municode"),
]

EDITABLE = frozenset(
    {"provider", "account", "purpose", "obtained_on", "expires_on", "expiry_source", "renew_url", "plan_tier", "status", "notes"}
)


def env_secret_names(env_text: str) -> list[str]:
    """Key-like setting names in a .env file's text, in file order, each once. Values are never read."""
    out: list[str] = []
    for line in env_text.splitlines():
        m = _ENV_LINE_RE.match(line)
        if m and SECRET_NAME_RE.search(m.group(1)) and m.group(1) not in out:
            out.append(m.group(1))
    return out


def looks_like_secret(text: str) -> bool:
    """True when free text contains something shaped like a key or token."""
    return bool(_SECRET_VALUE_RE.search(text or ""))


def provider_for(name: str) -> str:
    return next((p for prefix, p in PROVIDERS if name.startswith(prefix)), "Unknown")


def sync(dsn: str, names: list[str]) -> int:
    """Add a credential row for each name not yet present; return how many were added."""
    added = 0
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        for name in names:
            cur.execute(
                "INSERT INTO credential (env_var, provider) VALUES (%s, %s) ON CONFLICT (env_var) DO NOTHING",
                (name, provider_for(name)),
            )
            added += cur.rowcount
    return added


def list_credentials(dsn: str, env_names: set[str], today: date) -> list[dict]:
    """Every credential row, plus is_set (the name is filled in .env) and days_to_expiry."""
    with psycopg2.connect(dsn) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM credential ORDER BY expires_on NULLS LAST, env_var")
        rows = [dict(r) for r in cur.fetchall()]
    for r in rows:
        r["is_set"] = r["env_var"] in env_names
        r["days_to_expiry"] = (r["expires_on"] - today).days if r["expires_on"] else None
    return rows


def update_credential(dsn: str, credential_id: int, fields: dict) -> dict | None:
    """Update editable fields; None when the row doesn't exist. Rejects a key pasted into any text field."""
    bad = set(fields) - EDITABLE
    if bad:
        raise ValueError(f"not editable: {sorted(bad)}")
    for k, v in fields.items():
        if isinstance(v, str) and looks_like_secret(v):
            raise ValueError(f"{k} looks like a key; never store key values")
    if not fields:
        raise ValueError("nothing to update")
    sets = ", ".join(f"{k} = %({k})s" for k in fields)
    with psycopg2.connect(dsn) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            f"UPDATE credential SET {sets}, updated_at = now() WHERE credential_id = %(_id)s RETURNING *",
            {**fields, "_id": credential_id},
        )
        row = cur.fetchone()
    return dict(row) if row else None


def github_token_expiry(token: str, client: httpx.Client) -> date | None:
    """GitHub reports a token's expiry in a response header; None when it has none (classic tokens)."""
    r = client.get("https://api.github.com/user", headers={"Authorization": f"Bearer {token}"}, timeout=15)
    raw = r.headers.get("github-authentication-token-expiration")
    if not raw:
        return None
    return datetime.strptime(raw[:10], "%Y-%m-%d").date()


def _refresh_github(dsn: str) -> None:
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        return
    with httpx.Client(headers={"User-Agent": "open-navigator"}) as client:
        exp = github_token_expiry(token, client)
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE credential SET expires_on = %s, expiry_source = %s, last_checked_at = now(), updated_at = now() "
            "WHERE env_var = 'GITHUB_TOKEN'",
            (exp, "provider" if exp else "none"),
        )
    logger.info("GITHUB_TOKEN expiry: {}", exp or "none reported")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="The agile_navigator key inventory.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync", help="add a row per key-like .env name and refresh provider-reported expiry")
    s.add_argument("--env-file", default=".env")
    args = p.parse_args(argv)
    dsn = local_dsn()
    names = env_secret_names(Path(args.env_file).read_text())
    logger.success("{} new credential row(s) from {} names", sync(dsn, names), len(names))
    _refresh_github(dsn)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `cd packages/agile && ../../.venv/bin/python -m pytest -q`
Expected: 10 passed.

- [ ] **Step 5: Commit**

```bash
git add packages/agile
git commit -m "feat(agile): credential store, .env name sync and GitHub token expiry"
```

---

### Task 3: Admin API and CI install

**Files:**
- Create: `api/routes/admin_credentials.py`, `tests/test_api_admin_credentials.py`
- Modify: `api/main.py` (beside the `data_requests` router, about line 588), `api/app.py` (about line 750),
  `.github/workflows/ci-build-test.yml` (both `pip install --no-deps -e packages/...` lines: add `-e packages/agile`),
  `.env.example`

**Interfaces:**
- Consumes: `agile.credentials.list_credentials`, `update_credential`, `env_secret_names`; `agile.db.local_dsn`.
- Produces: `GET /api/admin/credentials` → `{"credentials": [CredentialRow], "fetched_at": str}` and
  `PUT /api/admin/credentials/{credential_id}` (body: any `EDITABLE` field) → `CredentialRow`. `CredentialRow` fields:
  `credential_id, env_var, provider, account, purpose, obtained_on, expires_on, expiry_source, renew_url, plan_tier,
  status, notes, last_checked_at, is_set, days_to_expiry`. Status 503 when `AGILE_DATABASE_URL` isn't set, 404 for an
  unknown id, 422 for a rejected field.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_api_admin_credentials.py
"""#2909: the admin key inventory routes."""
from __future__ import annotations

import asyncio
from datetime import date

import httpx

import api.routes.admin_credentials as ac
from api.auth import require_admin
from api.main import app


def _call(method, path, **kw):
    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.request(method, path, **kw)

    return asyncio.run(go())


ROW = {
    "credential_id": 1, "env_var": "GITHUB_TOKEN", "provider": "GitHub", "account": None, "purpose": None,
    "obtained_on": None, "expires_on": date(2027, 1, 15), "expiry_source": "provider", "renew_url": None,
    "plan_tier": None, "status": "active", "notes": None, "last_checked_at": None,
}


def test_requires_admin():
    assert _call("GET", "/api/admin/credentials").status_code in (401, 403)


def test_list_and_update(monkeypatch):
    app.dependency_overrides[require_admin] = lambda: object()
    try:
        monkeypatch.setattr(ac, "_dsn", lambda: "postgresql://x/agile_navigator_test")
        monkeypatch.setattr(ac, "_env_names", lambda: {"GITHUB_TOKEN"})
        monkeypatch.setattr(
            ac.store, "list_credentials", lambda dsn, env_names, today: [{**ROW, "is_set": True, "days_to_expiry": 37}]
        )
        r = _call("GET", "/api/admin/credentials")
        assert r.status_code == 200
        body = r.json()["credentials"][0]
        assert body["env_var"] == "GITHUB_TOKEN" and body["is_set"] is True and body["expires_on"] == "2027-01-15"
        assert "value" not in body

        def fake_update(dsn, cid, fields):
            if "notes" in fields and fields["notes"].startswith("ghp_"):
                raise ValueError("notes looks like a key; never store key values")
            return {**ROW, **fields} if cid == 1 else None

        monkeypatch.setattr(ac.store, "update_credential", fake_update)
        assert _call("PUT", "/api/admin/credentials/1", json={"account": "ops@"}).json()["account"] == "ops@"
        assert _call("PUT", "/api/admin/credentials/2", json={"account": "x"}).status_code == 404
        assert _call("PUT", "/api/admin/credentials/1", json={"notes": "ghp_" + "a" * 36}).status_code == 422
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_503_without_database(monkeypatch):
    app.dependency_overrides[require_admin] = lambda: object()
    try:
        monkeypatch.delenv("AGILE_DATABASE_URL", raising=False)
        assert _call("GET", "/api/admin/credentials").status_code == 503
    finally:
        app.dependency_overrides.pop(require_admin, None)
```

- [ ] **Step 2: Run them to see them fail**

Run: `.venv/bin/python -m pytest -q tests/test_api_admin_credentials.py`
Expected: FAIL with `No module named 'api.routes.admin_credentials'`.

- [ ] **Step 3: Write the router**

```python
# api/routes/admin_credentials.py
"""Admin key inventory over agile_navigator (#2909). Names and metadata only: a key's value never leaves .env.

    GET /api/admin/credentials
    PUT /api/admin/credentials/{credential_id}
"""
from __future__ import annotations

import os
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal

from agile import credentials as store
from agile.db import local_dsn
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from opentelemetry import trace
from pydantic import BaseModel

from api.auth import require_admin

router = APIRouter(tags=["admin"], dependencies=[Depends(require_admin)])
tracer = trace.get_tracer(__name__)
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class CredentialRow(BaseModel):
    credential_id: int
    env_var: str
    provider: str
    account: str | None = None
    purpose: str | None = None
    obtained_on: date | None = None
    expires_on: date | None = None
    expiry_source: Literal["provider", "manual", "none"]
    renew_url: str | None = None
    plan_tier: str | None = None
    status: Literal["active", "out_of_credit", "revoked", "unknown"]
    notes: str | None = None
    last_checked_at: datetime | None = None
    is_set: bool = False
    days_to_expiry: int | None = None


class CredentialsResponse(BaseModel):
    credentials: list[CredentialRow]
    fetched_at: str


class CredentialUpdate(BaseModel):
    provider: str | None = None
    account: str | None = None
    purpose: str | None = None
    obtained_on: date | None = None
    expires_on: date | None = None
    expiry_source: Literal["provider", "manual", "none"] | None = None
    renew_url: str | None = None
    plan_tier: str | None = None
    status: Literal["active", "out_of_credit", "revoked", "unknown"] | None = None
    notes: str | None = None


def _dsn() -> str:
    try:
        return local_dsn()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail="agile_navigator is not configured (AGILE_DATABASE_URL).") from e


def _env_names() -> set[str]:
    """Names of settings that are filled in (from the process environment and .env). Values are not kept."""
    names = {k for k, v in os.environ.items() if v}
    if ENV_FILE.exists():
        names |= set(store.env_secret_names(ENV_FILE.read_text()))
    return names


@router.get("/admin/credentials", response_model=CredentialsResponse)
async def get_credentials() -> CredentialsResponse:
    dsn = _dsn()
    with tracer.start_as_current_span("admin-credentials-list"):
        rows = await run_in_threadpool(store.list_credentials, dsn, _env_names(), date.today())
    return CredentialsResponse(
        credentials=[CredentialRow(**r) for r in rows], fetched_at=datetime.now(UTC).isoformat()
    )


@router.put("/admin/credentials/{credential_id}", response_model=CredentialRow)
async def put_credential(credential_id: int, body: CredentialUpdate) -> CredentialRow:
    dsn = _dsn()
    fields = body.model_dump(exclude_unset=True)
    try:
        row = await run_in_threadpool(store.update_credential, dsn, credential_id, fields)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if row is None:
        raise HTTPException(status_code=404, detail="No such credential.")
    return CredentialRow(**row)
```

Register it beside `data_requests` in both `api/main.py` and `api/app.py`:

```python
from api.routes import admin_credentials as admin_credentials_routes

app.include_router(admin_credentials_routes.router, prefix="/api")
```

Add `-e packages/agile` to both `pip install --no-deps -e packages/core ...` lines in
`.github/workflows/ci-build-test.yml`, and add to `.env.example`:

```bash
# agile_navigator, the private operations database (#2908). Never the warehouse.
AGILE_DATABASE_URL=postgresql://postgres:<your-local-password>@localhost:5433/agile_navigator
AGILE_LAKEBASE_DATABASE_URL=
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `.venv/bin/pip install --no-deps -e packages/agile && .venv/bin/python -m pytest -q tests/test_api_admin_credentials.py`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add api/routes/admin_credentials.py api/main.py api/app.py tests/test_api_admin_credentials.py .github/workflows/ci-build-test.yml .env.example
git commit -m "feat(api): admin key inventory routes over agile_navigator"
```

---

### Task 4: The `/admin/credentials` page

**Files:**
- Create: `web_app/src/api/credentials.ts`, `web_app/src/pages/CredentialsAdminPage.tsx`,
  `web_app/src/pages/CredentialsAdminPage.test.tsx`
- Modify: `web_app/src/App.tsx` (add the route after `data-requests`), `web_app/src/components/AdminLayout.tsx` (add a
  "Keys" tab after "Data requests", the same `NavLink` markup), then `cd web_app && npm run gen:api`

**Interfaces:**
- Consumes: `GET/PUT /api/admin/credentials` from Task 3.
- Produces: `fetchCredentials(): Promise<CredentialsResponse>`, `updateCredential(id: number, fields:
  Partial<Credential>): Promise<Credential>`, and `expiryTone(days: number | null): 'expired' | 'soon' | 'ok' | 'none'`
  (expired < 0, soon ≤ 30).

- [ ] **Step 1: Write the failing test**

```tsx
// web_app/src/pages/CredentialsAdminPage.test.tsx
import { describe, expect, it } from 'vitest'
import { expiryTone } from './CredentialsAdminPage'

describe('expiryTone (#2909)', () => {
  it('flags expired and within 30 days; none without a date', () => {
    expect(expiryTone(-1)).toBe('expired')
    expect(expiryTone(0)).toBe('soon')
    expect(expiryTone(30)).toBe('soon')
    expect(expiryTone(31)).toBe('ok')
    expect(expiryTone(null)).toBe('none')
  })
})
```

- [ ] **Step 2: Run it to see it fail**

Run: `cd web_app && npx vitest run src/pages/CredentialsAdminPage.test.tsx`
Expected: FAIL (cannot resolve `./CredentialsAdminPage`).

- [ ] **Step 3: Write the client and the page**

```ts
// web_app/src/api/credentials.ts
/** Admin key inventory client (#2909). Names and metadata only; key values never reach the browser. */
import api from '../lib/api'
import { withSpan } from '../instrumentation'

export type ExpirySource = 'provider' | 'manual' | 'none'
export type CredentialStatus = 'active' | 'out_of_credit' | 'revoked' | 'unknown'

export interface Credential {
  credential_id: number
  env_var: string
  provider: string
  account: string | null
  purpose: string | null
  obtained_on: string | null
  expires_on: string | null
  expiry_source: ExpirySource
  renew_url: string | null
  plan_tier: string | null
  status: CredentialStatus
  notes: string | null
  last_checked_at: string | null
  is_set: boolean
  days_to_expiry: number | null
}

export interface CredentialsResponse {
  credentials: Credential[]
  fetched_at: string
}

export function fetchCredentials(): Promise<CredentialsResponse> {
  return withSpan('admin.credentials.list', async () => (await api.get<CredentialsResponse>('/admin/credentials')).data)
}

export function updateCredential(id: number, fields: Partial<Credential>): Promise<Credential> {
  return withSpan('admin.credentials.update', async () => (await api.put<Credential>(`/admin/credentials/${id}`, fields)).data)
}
```

```tsx
// web_app/src/pages/CredentialsAdminPage.tsx
/**
 * /admin/credentials — the key inventory in agile_navigator (#2909): which keys we hold, under which account, and
 * when each expires. The key itself is never shown or stored.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchCredentials, updateCredential, type Credential } from '../api/credentials'

export function expiryTone(days: number | null): 'expired' | 'soon' | 'ok' | 'none' {
  if (days == null) return 'none'
  if (days < 0) return 'expired'
  return days <= 30 ? 'soon' : 'ok'
}

const TONE_CLASS = { expired: 'text-red-700 font-semibold', soon: 'text-amber-700 font-semibold', ok: 'text-slate-700', none: 'text-slate-400' }

function expiryText(c: Credential): string {
  if (!c.expires_on || c.days_to_expiry == null) return '—'
  if (c.days_to_expiry < 0) return `${c.expires_on} (expired)`
  return `${c.expires_on} (${c.days_to_expiry} days)`
}

export default function CredentialsAdminPage() {
  const qc = useQueryClient()
  const { data, isLoading, isError } = useQuery({ queryKey: ['admin', 'credentials'], queryFn: fetchCredentials })
  const save = useMutation({
    mutationFn: ({ id, fields }: { id: number; fields: Partial<Credential> }) => updateCredential(id, fields),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admin', 'credentials'] }),
  })
  const edit = (c: Credential, field: 'account' | 'expires_on' | 'renew_url', label: string) => {
    const v = window.prompt(`${label} for ${c.env_var}`, c[field] ?? '')
    if (v == null) return
    const fields: Partial<Credential> = { [field]: v || null }
    if (field === 'expires_on') fields.expiry_source = v ? 'manual' : 'none'
    save.mutate({ id: c.credential_id, fields })
  }

  if (isLoading) return <p className="text-sm text-slate-600">Loading keys…</p>
  if (isError || !data) return <p className="text-sm text-red-700">Couldn't load the key inventory.</p>
  if (data.credentials.length === 0)
    return <p className="text-sm text-slate-600">No keys recorded yet. Run <code>python -m agile.credentials sync</code>.</p>

  return (
    <div className="space-y-3 text-sm text-slate-800">
      <p>Keys and tokens we hold, from <code>agile_navigator</code>. Values stay in <code>.env</code> and are never shown.</p>
      {save.isError && <p className="text-red-700">That change wasn't saved: {(save.error as Error).message}</p>}
      <table className="w-full border-collapse">
        <thead>
          <tr className="text-left text-slate-500">
            <th className="py-1 pr-3">Setting</th><th className="pr-3">Provider</th><th className="pr-3">Account</th>
            <th className="pr-3">Expires</th><th className="pr-3">In .env</th><th className="pr-3">Status</th><th>Renew</th>
          </tr>
        </thead>
        <tbody>
          {data.credentials.map((c) => (
            <tr key={c.credential_id} className="border-t border-slate-200">
              <td className="py-1 pr-3 font-mono">{c.env_var}</td>
              <td className="pr-3">{c.provider}</td>
              <td className="pr-3"><button className="underline" onClick={() => edit(c, 'account', 'Account')}>{c.account ?? '—'}</button></td>
              <td className={`pr-3 ${TONE_CLASS[expiryTone(c.days_to_expiry)]}`}>
                <button className="underline" onClick={() => edit(c, 'expires_on', 'Expiry date (YYYY-MM-DD)')}>{expiryText(c)}</button>
              </td>
              <td className="pr-3">{c.is_set ? 'Set' : <span className="text-red-700">Missing</span>}</td>
              <td className="pr-3">{c.status.replace('_', ' ')}</td>
              <td>{c.renew_url ? <a className="underline" href={c.renew_url} target="_blank" rel="noreferrer">Renew</a> : <button className="underline" onClick={() => edit(c, 'renew_url', 'Renewal link')}>Add</button>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
```

In `App.tsx`: `import CredentialsAdminPage from './pages/CredentialsAdminPage'` and
`<Route path="credentials" element={<CredentialsAdminPage />} />` after the `data-requests` route. In
`AdminLayout.tsx`, copy the "Data requests" `NavLink` and change it to `to="/admin/credentials"` with the text
"Keys".

- [ ] **Step 4: Run the tests, type check and build**

Run: `cd web_app && npx vitest run src/pages/CredentialsAdminPage.test.tsx && npm run gen:api && npx tsc --noEmit && npm run build`
Expected: 1 passed; tsc clean; build passes; `git diff src/lib/api.types.ts` shows only the two new paths and their
schemas.

- [ ] **Step 5: Commit**

```bash
git add web_app/src/api/credentials.ts web_app/src/pages/CredentialsAdminPage.tsx web_app/src/pages/CredentialsAdminPage.test.tsx web_app/src/App.tsx web_app/src/components/AdminLayout.tsx web_app/src/lib/api.types.ts
git commit -m "feat(admin): /admin/credentials key inventory page"
```

---

### Task 5: The guarded publish command

**Files:**
- Create: `packages/agile/src/agile/publish.py`, `packages/agile/tests/test_publish.py`

**Interfaces:**
- Consumes: `agile.db.require_database`, `agile.db.local_dsn`.
- Produces: `publish(source_dsn: str, target_dsn: str, tables: list[str], dry_run: bool) -> dict[str, int]` (rows per
  table) and `TABLES: list[str]` (`["credential"]` now; later parts append theirs in foreign-key order).

- [ ] **Step 1: Write the failing tests**

```python
# packages/agile/tests/test_publish.py
import pytest

from agile import publish as pub


def test_refuses_a_target_that_is_not_agile_navigator():
    with pytest.raises(ValueError, match="open_navigator"):
        pub.publish("postgresql://u:p@h/agile_navigator", "postgresql://u:p@lakebase/open_navigator", ["credential"], dry_run=True)


def test_refuses_the_same_database_as_source():
    same = "postgresql://u:p@localhost:5433/agile_navigator"
    with pytest.raises(ValueError, match="same"):
        pub.publish(same, same, ["credential"], dry_run=True)


def test_dry_run_counts_rows_without_writing(agile_dsn, monkeypatch):
    from agile import credentials as c

    c.sync(agile_dsn, ["GITHUB_TOKEN", "HF_TOKEN"])
    monkeypatch.setattr(pub, "_copy_table", lambda *a, **k: pytest.fail("dry run must not write"))
    counts = pub.publish(agile_dsn, "postgresql://u:p@lakebase.example/agile_navigator", ["credential"], dry_run=True)
    assert counts == {"credential": 2}
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd packages/agile && ../../.venv/bin/python -m pytest -q tests/test_publish.py`
Expected: FAIL with `cannot import name 'publish'`.

- [ ] **Step 3: Write the module**

```python
# packages/agile/src/agile/publish.py
"""Copy agile_navigator to its Lakebase database of the same name (#2908). Runs only when the owner asks.

    python -m agile.publish --target lakebase --dry-run
"""
from __future__ import annotations

import argparse
import io
import os

import psycopg2
from loguru import logger
from psycopg2 import sql

from agile.db import DATABASE, local_dsn, require_database

#: Tables in foreign-key order (parents first). Later parts append theirs.
TABLES: list[str] = ["credential"]


def _count(dsn: str, table: str) -> int:
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table)))
        return cur.fetchone()[0]


def _copy_table(source_dsn: str, target_dsn: str, table: str) -> None:
    """Replace the target table's rows with the source's in one transaction (schema comes from agile.migrate)."""
    buf = io.StringIO()
    with psycopg2.connect(source_dsn) as src, src.cursor() as cur:
        cur.copy_expert(sql.SQL("COPY {} TO STDOUT").format(sql.Identifier(table)).as_string(src), buf)
    buf.seek(0)
    with psycopg2.connect(target_dsn) as dst, dst.cursor() as cur:
        cur.execute(sql.SQL("DELETE FROM {}").format(sql.Identifier(table)))
        cur.copy_expert(sql.SQL("COPY {} FROM STDIN").format(sql.Identifier(table)).as_string(dst), buf)


def publish(source_dsn: str, target_dsn: str, tables: list[str], dry_run: bool) -> dict[str, int]:
    """Copy each table; return its row count. Refuses any target database but agile_navigator, and the source itself."""
    require_database(target_dsn, {DATABASE})
    if target_dsn == source_dsn:
        raise ValueError("target is the same database as the source")
    counts = {t: _count(source_dsn, t) for t in tables}
    if dry_run:
        logger.info("Dry run, nothing written: {}", counts)
        return counts
    for t in tables:
        _copy_table(source_dsn, target_dsn, t)
        logger.success("Published {} ({:,} rows)", t, counts[t])
    return counts


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Copy agile_navigator to Lakebase (owner's say-so only).")
    p.add_argument("--target", choices=["lakebase"], required=True)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)
    target = os.getenv("AGILE_LAKEBASE_DATABASE_URL")
    if not target:
        raise SystemExit("AGILE_LAKEBASE_DATABASE_URL is not set")
    publish(local_dsn(), target, TABLES, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

The target table is replaced with `DELETE` then `COPY` in one transaction, so a reader never sees it half-filled. The
target's schema comes from running `agile.migrate` against it first, which is part of the owner's first publish.

- [ ] **Step 4: Run all the package tests**

Run: `cd packages/agile && ../../.venv/bin/python -m pytest -q && ../../.venv/bin/ruff check src tests`
Expected: 13 passed; ruff clean.

- [ ] **Step 5: Commit**

```bash
git add packages/agile
git commit -m "feat(agile): guarded publish command for agile_navigator"
```

---

### Task 6: Local setup, real sync and the pull request

**Files:**
- Modify: `web_docs/docs/development/agile-navigator.md` (a "Running it" section with the three commands)

- [ ] **Step 1: Create the local database and load the names**

```bash
export AGILE_DATABASE_URL=postgresql://postgres:<your-local-password>@localhost:5433/agile_navigator
.venv/bin/python -m agile.migrate --admin-dsn postgresql://postgres:<your-local-password>@localhost:5433/postgres
.venv/bin/python -m agile.credentials sync --env-file .env
```

Expected: `Created database agile_navigator`, `1 migration(s) applied`, then about 60 new credential rows, and the
GitHub token's expiry or "none reported". Add `AGILE_DATABASE_URL` to `.env` so the API sees it, then restart the local
API (the `main.py serve` loop restarts it when the process is stopped).

- [ ] **Step 2: Check the page**

Open `http://localhost:5173/admin/credentials` signed in as an admin. Expected: one row per key, "Missing" where a
setting is empty, and the GitHub row showing its expiry when GitHub reports one.

- [ ] **Step 3: Add "Running it" to the design page and open the PR**

Add a "Running it" section to `agile-navigator.md` with the three commands from Step 1 (no values), commit with
`docs(development): how to run agile_navigator locally`, push `feat/2909-agile-credentials` and open the PR with
`Closes #2909`, then run `/pr-review`.

## Self-review

- Spec coverage: database and guard (Task 1), `credential` without value columns (Tasks 1 and 2), names-only sync and
  provider expiry (Task 2: GitHub reports one in a header; other providers, Hugging Face included, are entered by hand until one is shown to report it),
  admin routes and page with set/missing and a 30-day flag (Tasks 3 and 4), publish refusing non-`agile_navigator`
  targets (Task 5), tests only on `agile_navigator_test` (Task 1 fixture). `credential.data_request_id` is #2910's.
- Names used across tasks: `list_credentials`, `update_credential`, `env_secret_names`, `local_dsn` and
  `require_database` keep the same signatures in every task.
