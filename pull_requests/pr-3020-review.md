---
pr: 3020
issue: 3003
branch: fix/3003-public-comment-speaker-id
title: "fix(privacy): serve an opaque speaker_id in data_center_public_comment (#3003)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(privacy): serve an opaque speaker_id in data_center_public_comment (#3003)

## Summary
`public.data_center_public_comment.speaker_id` served the extraction's slug, the full name heard
("john_smith_resident"), residents included. The mart now serves `md5(event_meeting_id || '|speaker|' || slug)` under
the same name and type, so the column no longer carries a name, while one person's rows in a meeting share a key and two
people shown as "John S." get two. `MENTION_SPEAKER_SQL` is unchanged and still counts them as two. A seeded-Postgres
test runs the mart's own SQL and the API's own query on synthetic rows. Approve with nits.

## Rubric
- Issue first / branch / PR body: `Closes #3003`, branch `fix/3003-public-comment-speaker-id`. Pass.
- Privacy (AGENTS.md): removes a private resident's full name from a served `public` column. Pass.
- No fabricated data: none added; the test's rows are synthetic and stay in `tests/db`. Pass.
- Data standards: column name, type and not-null contract unchanged; PK/FKs unchanged; transformation stays in dbt. Pass.
- Contracts: ODCS contract regenerated, `python -m models.odcs --check` passes. Pass.
- Docs with the change: `data-center-who-spoke-up.md` explains the key. Pass.
- Tests: new db test failed before the fix for the right reason (`speaker_id serves a name slug`), passes after;
  `tests/db` 68 passed, `tests` 2356 passed / 92 skipped, datamodels + hosting 113 passed. Pass.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
None.

### 🔵 Nit (Minor)
- The key is an unkeyed md5 of a public meeting id and the slug, so someone who already guesses a full name can confirm
  it against a row. It no longer serves the name, which is what #3003 asks; a secret-keyed hash would need a dbt
  secret and is out of scope.
- The key is per meeting (salted with `event_meeting_id`), so it can't link one person across meetings. Nothing reads it
  across meetings today (`MENTION_SPEAKER_SQL` groups within one recording), but a future cross-meeting count must not
  use it.
- The issue's test pattern `^[a-z]+_[a-z]+` also matches fixed codes (`data_center_item`, `transcript_match`); the test
  excepts the three accepted-values columns and also checks for the seeded surnames directly.
- Not verified with `dbt build` on the warehouse; the served table changes at the next build and publish.

## Verdict
**approve-with-nits**
