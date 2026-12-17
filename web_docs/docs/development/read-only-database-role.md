---
sidebar_position: 8
title: Read-only database role
description: The public_reader role that limits agents and read-only tools to the public serving schema, and how to set up a login.
---

# Read-only database role

Every script, agent and the local API used to connect as the superuser, so "read `public`, never `bronze` or `gold`"
was a rule in `CLAUDE.md`, not a control. Migration 112 adds a role that can read only the `public` serving schema.
It follows principle 2 of [Context engineering](./context-engineering.md): access rules belong to the data, not to a
prompt.

## In short

- **`public_reader`** is a group role with no login. It can read the serving tables and views in `public`, and nothing
  in `bronze`, `staging`, `intermediate`, `gold` or `seeds`. It cannot read the API's runtime tables in `public`
  (`user`, `contact_oauth_state`, `contact_submission`, `social_follows`, `user_locations`, `user_lens_prefs`,
  `user_signal_prefs`, `proximity_alerts`, `job_application_link`, `person_claim`, `person_profile_edit`). An
  aggregate such as `follow_daily_count` stays readable. Migration 119 (#3588).
- **Logins join the group.** Their passwords stay out of git.
- **Use a reader login for anything that only reads served data:** agents, MCP tools, notebooks, and the public API
  once it's switched over. Pipelines that write (`dbt`, loaders) keep their own login.
- **Local warehouse and Neon dev only.** Never apply to production without the owner's explicit yes for that run.

<details>
<summary>Set it up</summary>

```bash
# 1. The group role (idempotent)
psql -h localhost -p 5433 -U postgres open_navigator \
  -f packages/hosting/scripts/neon/migrations/112_create_public_reader_role.sql
psql -h localhost -p 5433 -U postgres open_navigator \
  -f packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql

# 2. A login in the group, with a password you generate
psql -h localhost -p 5433 -U postgres open_navigator \
  -c "CREATE ROLE agent_reader LOGIN PASSWORD '<password>' IN ROLE public_reader;"

# 3. Keep the URL in .env (gitignored)
OPEN_NAVIGATOR_READER_DATABASE_URL=postgresql://agent_reader:<password>@localhost:5433/open_navigator
```

Check it: as `agent_reader`, `SELECT 1 FROM public.jurisdictions LIMIT 1` works and `SELECT 1 FROM bronze.bronze_event_youtube LIMIT 1` fails with "permission denied for schema bronze".

</details>

<details>
<summary>Decisions and why</summary>

- **A group role plus logins.** Each tool gets its own login, so one can be revoked without touching the others, and
  the grants live in one place.
- **No blanket default privilege.** Migration 112 granted `SELECT` on every future table in `public`, which included
  accounts and follows. Migration 119 revokes that default. `publish_public_serving` grants `SELECT` on each serving
  relation it builds. A table the API creates is not granted. Run both migrations as the role that runs dbt.
- **No grant on `gold`.** A view in `public` reads `gold` with its owner's rights, so readers see what the view exposes
  (including the PII-light projections) and nothing more.
- **`PUBLIC` must stay empty on the private schemas.** Members also get anything granted to `PUBLIC`, and revoking
  from `public_reader` can't remove that. On November 16, 2026 `PUBLIC` had no access to any of them; check with
  `SELECT nspname, nspacl FROM pg_namespace;` after changing grants.

</details>

The API's own logins, a private `ops` schema for admin-only tables and row-level security are designed in
[Admin data, secured in the database](./admin-data-database-security.md) (#4168).
