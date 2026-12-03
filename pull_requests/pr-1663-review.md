---
pr: 1663
issue: 1662
branch: test/1662-seeded-postgres-tests
title: "test(api): run the routes' SQL against a seeded throwaway Postgres"
author: Claude Code agent
reviewed_at: 2026-12-03
reviewer: AI agent (self-review against .claude/review-rubric.md); this is a written review, not a GitHub approval
verdict: approve-with-nits
---

# PR Review: test(api): run the routes' SQL against a seeded throwaway Postgres

## Summary
Adds a `db` pytest marker and a session fixture, `seeded_db`, that starts a private Postgres cluster in a temp folder,
loads `tests/db/seed.sql` and removes the cluster afterwards. Ten tests run the routes' real city-scope SQL on it. CI
sets `REQUIRE_DB_TESTS=1` so the tests cannot pass by skipping. No production code changes. No blocking finding.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none. The cluster uses trust auth on a Unix socket in a temp folder and listens on no network address.
- Fabricated data: the seed is synthetic and says so at the top of the file and in the doc; ids are prefixed `syn-`.
  Place names are real, as in the existing API tests. Nothing from it reaches a served table.
- Personal data: none.
- Destructive data changes: none. The fixture reads no `DATABASE_URL` or `TEST_DATABASE_URL` and deletes only the temp
  folder it made.

## Findings
- Nit: these tests passed on first run because the fixes they cover (#1650, #1651) are already merged. They were not
  seen failing against the old substring match; `test_seed_holds_the_awkward_forms` shows the seed can expose it
  (9 meetings where 4 is right).
- Nit: the seed's tables are written by hand with only the columns the queries read, so they can drift from the dbt
  models. A column a query starts reading fails the test loudly; a renamed column in dbt would not.
- Nit: as root the server runs as the `postgres` user; a root machine without that user skips (or fails under
  `REQUIRE_DB_TESTS=1`).
- Docs: `web_docs/docs/development/database-tests.md`.

## Verification
`REQUIRE_DB_TESTS=1 pytest tests/db`: 10 passed on Postgres 16 in a cloud container. First GitHub-runner run is this
PR's CI.
