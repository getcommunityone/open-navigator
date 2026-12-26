---
sidebar_position: 9
title: Admin data, secured in the database
description: Design for keeping admin-only tables in open_navigator safe at the database level, with a private ops schema, separate API logins, row-level security and a narrow login for agile-navigator's review tools.
---

# Admin data, secured in the database

[#4168](https://github.com/getcommunityone/open-navigator/issues/4168), story SOC-2.1. Design only: nothing here is
applied yet, and only the owner applies it to Neon or production (AGENTS.md, "Cloud infrastructure: only the owner
changes it").

## In short

Today the API's `require_admin` check is the only thing between the public and the tables admins work from: residents'
requests to hide their quotes, claims, obituary submissions, contact-form messages. The API connects to
`open_navigator` with one login that can read and write all of them, so a bug in any public route or a leaked API login
exposes everything.

The plan moves that protection into Postgres:

1. **A private `ops` schema** holds the admin-only tables. `public_reader` and `PUBLIC` get nothing on it.
2. **Two API logins.** Public routes use `api_public`, which can't read `ops` except through narrow views and its own
   rows. Admin routes (`require_admin`) use `api_admin`.
3. **Row-level security** on the tables a reader writes, so a reader's login sees only that reader's rows.
4. **agile-navigator** reaches people's requests only through this repo's admin API. Its warehouse review tools
   (AN-7) get their own narrow login, `agile_reviewer`, granted only their review tables.

The private operations records (keys, balances, data requests, donations) already live in the separate
`agile_navigator` database ([agile_navigator](./agile-navigator.md)) and stay there. This page is about what is left in
`open_navigator`.

## What is there today

- **`public_reader`** (migrations 112 and 119, [Read-only database role](./read-only-database-role.md)) reads only the
  serving relations in `public`. Since migration 119 a table the API creates is not granted to it. So agents and
  read-only tools already can't read the tables below.
- **The API** connects with `NEON_DATABASE_URL` (or `NEON_DATABASE_URL_DEV`, `DATABASE_URL`): SQLAlchemy in
  `api/database.py` and the asyncpg pool in `api/routes/search_postgres.py` (`get_db_pool`). That login owns or can
  write every runtime table, and the same login serves public and admin routes.
- **`require_admin`** (`api/auth.py`) checks the `is_admin` flag and the `ADMIN_EMAILS` allowlist at request time. It
  stays: the database layer is a second wall, not a replacement.

## The tables, by who may touch them

The runtime tables are created by `Base.metadata.create_all` (`api/models.py`) and the Neon migrations. Step 1
([#4169](https://github.com/getcommunityone/open-navigator/issues/4169)) confirmed this list against the local
`open_navigator` on 2026-12-19: all 25 tables named in the groups below exist in `public`, and no `ops` schema or
`api_public`, `api_admin` or `agile_reviewer` role existed yet. `api/models.py` also defines three tables the first
draft left out. Where each goes is settled in step 2 (#4170); the proposal is:

| Table | Proposed group | Why |
|---|---|---|
| `user_neighborhood` | A reader's own account and settings (stay in `public`) | the block group a reader follows; own rows only |
| `newsletter_signup` | Requests a person files (`ops`) | email addresses waiting for their confirmation link; public routes insert only |
| `community_site_statement` | Submissions published after review (`ops`) | a government's own links and text, written under a verified claim (`community_site_claim`) |

| Group | Tables | Public routes (`api_public`) | Admin routes (`api_admin`) | Moves to |
|---|---|---|---|---|
| A reader's own account and settings | `user`, `contact_oauth_state`, `user_locations`, `user_lens_prefs`, `user_signal_prefs`, `social_follows`, `proximity_alerts`, `user_email_pref`, `user_phone`, `email_unsubscribe_event`, `city_question_ask` | read and write, own rows only (row-level security) | read | stay in `public` |
| Requests a person files and an admin decides | `speaker_claim`, `person_claim`, `person_profile_edit`, `community_site_claim`, `obituary_removal_request`, `contact_submission` | insert; read and delete own rows only | read, decide | `ops` |
| Admin-kept records | `job_application_link`, `obituary_partner` | none (public pages read a serving view) | read, write | `ops` |
| Reports only a reviewer reads | `error_report` | insert, and add one to a repeated report | read, decide | `ops` |
| Submissions published after review | `obituary`, `city_question_reply` | insert; read only what is approved, through a view | read, decide | `ops` |
| Send logs written by jobs | `email_send`, `text_send`, `alert_match` | none | read | `ops` |
| Pipeline run logs | `bronze.batch_job_run*` | none | read | stay in `bronze` (already closed to readers) |

Where a public page needs something from an `ops` table, it reads a narrow view that carries no typed text, for
example `ops.speaker_claim_approved_action (public_comment_id, action)` for the hide or remove that
`speaker_claims.approved_hide_remove` applies. The view is granted to `api_public`; the table isn't.

## Roles

Group roles hold the grants; logins join them, and each login can be revoked alone. Passwords stay out of git.

| Role | Login | What it can do |
|---|---|---|
| `public_reader` | `agent_reader` and other tool logins (exists) | read the serving relations in `public` |
| `api_public` | `api_public_login` | everything `public_reader` can, plus the reader's own rows in the account tables and in `ops` (row-level security), insert into the request tables, read the approved-action views |
| `api_admin` | `api_admin_login` | everything `api_public` can, plus read and update every row in `ops` and the account tables, bypassing row-level security for those tables only |
| `agile_reviewer` | `agile_reviewer_login` | read `public`, and read and write only the review tables AN-7's tools name (for example meeting kinds, website lookup); nothing in `ops` |
| owner of the tables | the migration / dbt login (exists) | creates and alters tables; never used by the API |

None of them is a superuser, and none can create roles. `PUBLIC` keeps no grant on `ops`, `bronze`, `staging`,
`intermediate` or `gold` (check with `SELECT nspname, nspacl FROM pg_namespace;`).

## Row-level security for a reader's own rows

Each table a reader writes gets `ENABLE ROW LEVEL SECURITY` and a policy such as:

```sql
CREATE POLICY own_rows ON ops.speaker_claim
  FOR ALL TO api_public
  USING (user_id = current_setting('app.user_id', true)::int)
  WITH CHECK (user_id = current_setting('app.user_id', true)::int);
```

The API sets the reader's id once per transaction, after `require_auth` has checked the token:
`SET LOCAL app.user_id = '<id>'` (SQLAlchemy: an event on `Session.begin`; asyncpg: inside `conn.transaction()`). With
no id set, the setting is null and the policy matches nothing, so a route that forgets it fails closed. `SET LOCAL` ends
with the transaction, so a pooled connection never carries one reader's id into the next request. `api_admin` gets a
policy `USING (true)` on the same tables.

## How the API picks its login

**Owner decision, 2026-12-17: a separate admin-only API (option B).** The admin routes run in their own deployment,
not as a second connection inside the public API, so the public app never holds the admin login.

- **The public API** keeps `NEON_DATABASE_URL`, which becomes the `api_public_login` URL. It has no admin login in its
  environment, and once the move is done it serves no `require_admin` route.
- **The admin API** is the same codebase started with only the admin routers (an app factory flag, for example
  `API_ROLE=admin`), with `NEON_DATABASE_URL` set to the `api_admin_login` URL. It runs beside the agile-navigator admin
  app in Azure Container Apps behind the owner's Microsoft sign-in (#3634), and keeps `require_admin` on every route as
  well.
- **One app, one login.** Each deployment has exactly one database URL, so no route can pick the wrong connection. A
  test builds both apps and fails if the public app mounts a `require_admin` route or the admin app mounts a public one.
- **Locally,** `./start-all.sh` can keep running one API with every router, pointed at the local superuser, until the
  roles exist.

## agile-navigator

- **People's requests** (claims, hide and remove, obituary moderation) are decided through this repo's admin API, for
  example `GET /api/people/comments/claims` and `POST /api/people/comments/claims/{id}/review` (#1064). agile-navigator
  gets no database login on `ops`: the API is where the privacy rules run.
- **Warehouse review tools** (AN-7: meeting kinds, website lookup, read review, batch jobs) use
  `WAREHOUSE_DATABASE_URL` with `agile_reviewer_login`, as the AN-7 epic already plans ("a second, read-mostly connection
  limited to their own review tables"). The grants name each review table; nothing is granted by default.
- The `agile_navigator` database keeps its own login and shares nothing with these roles.

## Order of work

Each step is its own issue under SOC-2.1, with its own pull request. Steps 1 to 4 change code and migrations here and
run on the local warehouse; step 5, and the Azure side of step 3, are the owner's.

1. **Inventory and migration 126** ([#4169](https://github.com/getcommunityone/open-navigator/issues/4169)): confirm the table list above against the live database; create the `ops` schema,
   the roles (no logins) and the grants. Idempotent, run as the table owner.
   **Done in #4169:** `126_create_ops_schema_and_api_roles.sql` (the file number 126 is also used by
   `126_speaker_claim_passage_speaker.sql`; the two are independent and the files are named apart). `api_public` and
   `agile_reviewer` join `public_reader`; `api_admin` joins `api_public` and holds select, insert, update and delete
   on every table in `ops`, now and later. `api_public` gets `USAGE` on the schema and nothing on any table, for the
   views step 2 adds. `PUBLIC` and `public_reader` get nothing. `tests/db/test_ops_schema_and_api_roles_4169.py`
   runs it twice on a throwaway Postgres and checks the grants. Not applied to Neon: that is step 5, the owner's.
2. **Move the tables, migration 127** ([#4170](https://github.com/getcommunityone/open-navigator/issues/4170)): `ALTER TABLE ... SET SCHEMA ops` for the request, admin-kept, published and
   send-log groups; update `api/models.py` (`__table_args__ = {"schema": "ops"}`), the raw SQL that names them, the
   Neon sync's runtime-table list, and the approved-action views.
   **Part 1 ready:** `packages/hosting/scripts/neon/migrations/127_move_admin_tables_to_ops.sql` moves the 16 tables
   idempotently, creates `ops.speaker_claim_approved_action (public_comment_id, action)` (granted to `api_public` and
   `api_admin` only; nothing for `PUBLIC` or `public_reader`), and `tests/db/test_ops_schema_migration_127_4170.py`
   verifies idempotency, schema placement, grants, and `remove`-wins semantics. Apply only together with Part 2
   (`api/models.py`, raw SQL, and `sync_public_to_neon.py`).
3. **A separate admin API** ([#4171](https://github.com/getcommunityone/open-navigator/issues/4171)): the app factory
   flag that mounts only the admin routers or only the public ones, the test that keeps them apart, and the admin API's
   deployment next to the agile-navigator app (#3634).
   **Done in #4171:** `api/database.py` has a second engine and the `get_admin_db` dependency, and
   `api/routes/search_postgres.py` has `get_admin_db_pool`, both from `NEON_DATABASE_URL_ADMIN`. When that variable is
   unset (always, on a local machine, until the roles exist) they use the main URL. The admin routes of speaker claims,
   obituaries, obituary partners and application links use them, and `tests/test_admin_db_dependency_4171.py` fails if a
   route depends on either without `require_admin`.
4. **Row-level security, migration 128** ([#4172](https://github.com/getcommunityone/open-navigator/issues/4172)): the policies and `SET LOCAL app.user_id`, with tests on a throwaway Postgres
   (the `db` test marker) that a reader can't read another reader's rows and that a missing id reads nothing.
   **Done in #4172:** `packages/hosting/scripts/neon/migrations/128_row_level_security_own_rows.sql` enables RLS
   idempotently on the `public` account/settings tables (`user`, `social_follows` on `follower_id`, `user_locations`,
   `user_lens_prefs`, `user_signal_prefs`, `proximity_alerts`, `user_email_pref`, `user_phone`,
   `email_unsubscribe_event`, `user_neighborhood`), the user-owned `ops` request tables (`speaker_claim`,
   `person_claim`, `community_site_claim`, and `person_profile_edit` via `ops.person_claim`), and the anonymous
   insert-only `ops` request tables (`contact_submission`, `obituary_removal_request`). All per-user policies parse
   `NULLIF(current_setting('app.user_id', true), '')::int` so unset or empty values fail closed with 0 rows.
   `api/database.py` provides `set_rls_user_id` (plus a SQLAlchemy `after_begin` hook so `app.user_id` survives commits
   inside a request and clears on session close) and `asyncpg_user_transaction` (re-exported in
   `api/routes/search_postgres.py`). `api/auth.py` calls `set_rls_user_id` before querying `user`. Verified by
   `tests/db/test_rls_migration_128_4172.py`. Not applied to Neon: that is step 5, the owner's.
5. **Neon and production rollout, owner** ([#4173](https://github.com/getcommunityone/open-navigator/issues/4173)): create the logins, store their URLs as secrets, run 126 to 128 on Neon dev,
   then production, then switch the API's env. Rollback: point both URLs back at the previous login.

## Decisions

- **A second wall, not a replacement (cloud worker 3, 2026-12-17).** `require_admin` stays on every admin route; the
  roles limit the damage when a route is wrong.
- **Requests move to `ops`, account tables stay in `public` with row-level security.** Many public routes join the
  account tables; moving them would touch far more code for little gain, since row-level security already limits each
  reader to their own rows.
- **agile-navigator decides people's requests through the API, not the database,** so the privacy rules (no account
  details returned, nothing typed is logged) run in one place.

## Decided by the owner

- **A separate admin-only API (owner, 2026-12-17).** Chosen over a second connection inside the public API, so the
  admin database login never sits in the public app's environment.
