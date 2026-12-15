---
pr: 3626
branch: fix/3588-public-reader-runtime-tables
title: "fix(hosting): stop public_reader from reading API runtime tables"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (Grok), after the github-actions stub
head_sha: 00ba729b6e1902235ebe4263750c7de0275daa6f
verdict: approve
---

# PR Review: fix(hosting): stop public_reader from reading API runtime tables

## Summary

Migration 112 granted `public_reader` SELECT on every table in `public`, now and by default later, so the role could read `"user"`, `social_follows`, and the other API tables. Migration 119 revokes those tables and the blanket default privilege. Existing serving grants stay. `publish_public_serving` grants SELECT only on the relation it just built. A throwaway-cluster test covers the before and after, including a runtime table created after 119. The migration is not applied to the local warehouse or to production. Verdict: approve.

## Scope of Change

- Files changed: 6 (+211 / -7), plus this review file
- Areas touched: packages (hosting migration), dbt_project (grant on publish), tests, web_docs
- Commits: `d69e1f9ab` fix(hosting): stop public_reader from reading API runtime tables; `00ba729b6` docs(pr-3626): auto-write rubric review [skip review]
- Range reviewed: `5e44d36c4..d69e1f9ab`

## CI Status

Required checks on `00ba729b6` were still running when this review was written. Merge waits until Frontend Build, Documentation Build, Backend Tests, API Types, and PR conventions are green on the latest commit.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | running on `00ba729b6` at review time |
| Documentation Build (Docusaurus) | running on `00ba729b6` at review time |
| Backend Tests (Python) | running on `00ba729b6` at review time |
| API Types (OpenAPI -> TypeScript) | running on `00ba729b6` at review time |
| PR conventions (linked issue) | not yet reported |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The role doc still uses a `<password>` placeholder, as migration 112's doc did. No real credential.
- Fabricated data in a served path: clean. The test uses an empty `follow_daily_count` and integer ids, not served figures.
- Personal data: clean. The change removes `public_reader`'s SELECT on account, follow, and claim tables. It does not log or serve emails.
- Destructive data changes: clean. REVOKE only. No table, cache, or branch is dropped. Not applied to the warehouse.

## Strengths

- The test reads `__tablename__` from `api/models.py` and fails if migration 119 omits one, so a new ORM table cannot stay granted by accident.
- It proves the bug (readable after 112) and the fix (not readable after 119), including a table created after the default privilege is revoked. `follow_daily_count` stays readable.
- The publish grant is a no-op when `public_reader` does not exist, so a warehouse that has not applied migration 112 still parses and runs.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/3588-public-reader-runtime-tables`. PR says `Closes #3588`. Issue has the four parts and the CIV / CIV-6.2 table, repeated on the PR. |
| Conventional Commits | yes | `fix(hosting): ...` |
| No fabricated data | yes | Scan clean |
| New Python in `packages/` | yes | Migration lives under `packages/hosting/scripts/neon/migrations/`, the path the issue names. Nothing new in top-level `scripts/`. |
| dbt for transformations | yes | No SQL transform in Python. The grant is a privilege on relations the publish macro already builds. |
| Naming | yes | No new columns |
| Keys | yes | No new public model |
| Calendar years | yes | Not touched |
| Scope label matches filter | yes | Not a browse surface |
| Match evidence on filtered tiles | yes | Not a filtered tile |
| Docs | yes | [Read-only database role](web_docs/docs/development/read-only-database-role.md) lists the tables the role cannot read. Context engineering points at that page. |
| Telemetry and logging | yes | No new logging |
| Tests | yes | Throwaway-cluster test named in the contract |
| Shared libraries | yes | The hosting change is SQL plus a dbt grant. `dbt parse` succeeded. The db test passed (2). |

## Test Coverage

- `pytest tests/db/test_public_reader_no_personal_tables.py`: 2 passed. Not applied to localhost:5433 or production.
- `dbt parse` with the project's packages: exit 0.
- CI Backend Tests on the latest commit are the remaining check before merge.

## Verdict

approve. Nothing in the diff to change before merge. Merge only after required CI is green on the latest commit.
