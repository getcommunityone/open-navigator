---
pr: 1896
issue: 1629
branch: fix/1629-social-follows-allow-tag
title: "fix(social): migration 117 lets social_follows store tag follows"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: coordinator (Claude Opus 5.5, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(social): migration 117 lets social_follows store tag follows

## Summary

Migration 085's CHECK on `social_follows.target_type` never allowed `tag`, so every tag follow was rejected (a 500).
The PR adds migration 117, which replaces the CHECK with user / official / organization / tag, keeps `cause` only
while a cause row is left, and can run twice. A db test builds the table from the real migrations 085, 093 and 099 on
the throwaway cluster, shows the 500 without 117, and shows the route storing a row with it. Nothing blocks. The
migration is not applied anywhere: that and any production step are the owner's.

## Scope of Change

- Files changed: 4 (+237 / -0), plus this review file
- Areas touched: packages (hosting migrations), api (model comment only), tests, web_docs
- Commits: 9ea0f3f fix(social): migration 117 lets social_follows store tag follows
- Range reviewed: merge base with `main` (b05c7b8)..9ea0f3f

## CI Status

| Check | Status on the head commit |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass (runs the new `db` test: CI sets `REQUIRE_DB_TESTS=1`) |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |

Local: `REQUIRE_DB_TESTS=1 python -m pytest -q -p no:cacheprovider` 4152 passed, 82 skipped (main: 4148 passed, 82
skipped); the new file alone 4 passed. `ruff check` on the new test clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The test connects only to the cluster the fixture started (Unix socket, `postgres` with trust).
- Fabricated data in a served path: clean.
- Personal data, privacy and data ethics: clean. `social_follows` holds users' follows; the test uses one synthetic
  user (`test-user-1`) and one tag, in a database it creates and drops.
- Destructive or bulky data changes: the migration drops and re-adds one CHECK constraint, inside a transaction. No
  rows are changed or deleted. It is not run by this PR.

## Strengths

- The test runs the repository's own migrations in order, so it shows the bug as it exists, not a re-typed schema.
  It keeps the failing case as a test of its own.
- The route is called with a real SQLAlchemy session over psycopg2, as the app uses it, so the CHECK violation and
  `_commit_follow_idempotent`'s 500 path are both exercised.
- The new database (`social_follows_test`) is created and dropped inside the throwaway cluster; the shared seed is not
  touched, and the name ends in `test` as the issue asks.
- The migration cannot fail on a leftover cause row, and says how to finish (re-run 099).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **Not applied.** Tag follows keep failing until someone applies 117 to the dev database (the issue) and, with the
   owner's yes, to production, where the running app writes `social_follows`. The PR body says so.
2. **Constraint name is assumed.** `DROP CONSTRAINT IF EXISTS social_follows_target_type_check` matches the name the
   issue read from the local warehouse. A database where the CHECK has another name would end with two CHECKs and
   still reject `tag`. A `\d social_follows` before applying settles it.

### 🔵 Nits / suggestions (Minor)

1. `official` stays allowed although no route writes it (the 085 backfill could have). Kept to match the issue's list.
2. The `SocialFollow` docstring already listed `tag`; the PR adds a comment on the CHECK rather than changing
   `TARGET_TYPES`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1629-social-follows-allow-tag`; `Closes #1629`; the issue has the four parts |
| Conventional Commits | Yes | `fix(social): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | SQL migration and a test |
| Keys | Yes | The partial unique indexes and the primary key are unchanged |
| Docs | Yes | New `development/social-follows.md` |
| Tests | Yes | db test on the seeded Postgres; 3 of 4 failed before the migration existed |
| Destructive changes wait for the owner | Yes | The migration is added, not applied |

## Test Coverage

Covered: the bug (500, no row), the fix (row stored, `following: true`, the second call idempotent), a leftover cause
row, running 117 twice. Not covered: the real dev or production database.

## Verdict

approve-with-nits. Nothing must change first. The owner merges and applies the migration.
