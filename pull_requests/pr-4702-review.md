---
pr: 4702
branch: feat/4169-ops-schema-api-roles
title: "feat(security): ops schema and API roles, migration 126 (#4169)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: coordinator (self-review, no subagent)
head_sha: 8ba1fdb8e70f8e9051b0c909e8140a1bf77ccb85
verdict: approve-with-nits
---

# PR Review: feat(security): ops schema and API roles, migration 126 (#4169)

## Summary
Adds migration 126 (schema `ops`, NOLOGIN roles `api_public`, `api_admin`, `agile_reviewer`), a throwaway-Postgres db test, and design-page updates. No table moves, no application code. Not applied anywhere. Verdict: **approve-with-nits**.

## Scope of Change
- 3 files, +243 / -1. Areas: hosting migrations, tests/db, web_docs.

## Scans
- **Secrets:** clean (the only password text is a placeholder in a comment).
- **Fabricated data / personal data / privacy / neutrality:** not applicable, nothing served.
- **Destructive changes:** none. The migration only creates and grants; the test drops only its own throwaway database.

## Findings
- 🔴 Blocking: none.
- 🟡 Should fix: none.
- 🔵 Nits:
  - File number 126 is shared with `126_speaker_claim_passage_speaker.sql` (the issue's contract fixed the number); the doc notes it. The repo already has paired numbers (018, 019, 041).
  - `api_admin` default privileges apply only to tables created by the role that runs the migration; migration 127 must run as that same role (the design says the table owner).

## Verification
- `REQUIRE_DB_TESTS=1 pytest` on the new test and the 112/119 test: 5 passed. `ruff check`: clean.
- Idempotency: the test runs 126 twice.
