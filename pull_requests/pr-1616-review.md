---
pr: 1616
branch: fix/1615-social-follow-reliability
title: "fix(api): handle concurrent follow IntegrityError and add rollback guards in social routes"
author: BlueHopper6
reviewed_at: 2026-12-02
reviewer: claude (agent /pr-review, supersedes the automated #648 pass)
verdict: approve-with-nits
---

# PR Review: fix(api): handle concurrent follow IntegrityError and add rollback guards in social routes

## Summary

Closes #1615. The follow/unfollow routes in `api/routes/social.py` change as follows:
- They commit through `_commit_follow_idempotent` and `_commit_unfollow`, which roll back on error, and treat an `IntegrityError` as "a concurrent request already created this follow".
- Blank uid parameters are rejected with a 400.
- The Pydantic config is moved to `ConfigDict`.

New tests are in `tests/test_social_routes.py`.

## Scope of Change

- `api/routes/social.py`
- `tests/test_social_routes.py`

## CI Status

Required checks green.

## Scans

No secrets, fabricated data or personal data. The routes write `public.social_follows` (user data); the changes are behavioural only, with no schema change.

## Strengths

- Rollback on error fixes a real session-poisoning bug: a failed commit used to leave the session unusable for the rest of the request.
- The race handling relies on real unique indexes, which exist locally (`uq_social_follow_intid`, `uq_social_follow_uid`).
- Errors are logged and not leaked to the client.

## Findings

### 🔴 Blocking (Critical)

- **Every `IntegrityError` is reported as "Already following" with `success: true`.** Only a *unique* violation (SQLSTATE `23505`) means a concurrent request won. A **CHECK** violation (`23514`) or **FK** violation (`23503`) means the row was rejected, yet the route still answers `following: true` while nothing was saved.
- **This happens today:** `social_follows_target_type_check` allows only `user/official/organization/cause`, so every `follow_tag` insert fails the CHECK (tracked in #1629). On `main` that is a visible 500. With this PR, users would be told they follow the tag when they don't. CLAUDE.md "No Fabricated Data" applies to user-facing state too.
- **Requested change:** in `_commit_follow_idempotent`, return `False` only when `getattr(exc.orig, "pgcode", None) == "23505"` (or `isinstance(exc.orig, psycopg2.errors.UniqueViolation)`). For any other `IntegrityError`, roll back, log, and raise `HTTPException(500, "Failed to follow target")`. Add a test where the insert raises a CHECK-style `IntegrityError` and assert a 500, not "Already following".

### 🟡 Should fix (Important)

None beyond the blocker.

### 🔵 Nit (Minor)

- After a race-lost insert, the response message "Already following" is right, but `follower_count` is read in the same session after the rollback. That is fine, just worth a comment.

## Update 2026-12-03: blocker fixed

At the owner's request ("finish the open items"), the agent pushed a follow-up commit:
- `_is_unique_violation()` returns True only for SQLSTATE 23505 (`pgcode`, or `sqlstate` for asyncpg). It falls back to the Postgres/SQLite duplicate-key messages when no code is present.
- `_commit_follow_idempotent` returns False ("already following") only for a unique violation. Any other IntegrityError (CHECK 23514, FK 23503) rolls back, logs and returns 500.
- Tests now fake a realistic duplicate (`pgcode='23505'`). New: a CHECK violation on a tag follow returns 500, plus a unit test of the code/message matrix. 10/10 pass. ruff count unchanged (42 pre-existing).

The tag-follow CHECK constraint itself is tracked in #1629. Note: the same agent wrote the fix and this review.

## Verdict

**approve-with-nits**
