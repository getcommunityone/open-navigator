---
pr: 3934
issue: 1064
verdict: approve-with-nits
---

# PR #3934 review

Reviewed against `.claude/review-rubric.md`, with a read-only api-specialist pass whose findings were checked against the code.

- **Issue and branch:** `feat/1064-speaker-comment-claim`, `Refs #1064` (first slice; the issue stays open for the UI, the moderator screen, serving hide/remove and the public page). The issue has the four parts and the Attributes table, repeated in the PR.
- **Scans:** no secrets, no fabricated data, no dbt change, no data deleted. Migration 119 gains one name in its idempotent `public_reader` revoke list and is not applied by this PR.
- **Privacy (AGENTS.md):** we never look a resident up or contact them; the table holds only what the person types, the response never echoes it, and logs carry ids and the action only. The user can delete their own request. Hide and remove need no verification, matching "a removal request is honoured even without full verification". The table is runtime-owned in the Neon sync, the Makefile PII mirror and the data-version hash, so it is never published or served.
- **Correctness:**
  - All three routes need `require_auth`; GET filters on the user, DELETE answers 404 for anyone else's id.
  - `UNION ALL ... LIMIT 1` over `public_comment` and `meeting_comment` is valid; both ids are text.
  - Paths don't collide with `person_claims` (`/people/claim...`).
  - Verified finding, fixed in 16937e5: the cap counted only one comment, so a user could flood the queue across many comments. A per-user cap of 20 open requests now applies too.
- **Verification:** `tests/test_api_speaker_claims.py` 21 passed; `pytest tests` 2915 passed (the `tests/db` errors are the worktree path being unreadable by the throwaway Postgres, not this change); `pytest packages/hosting/tests` 141 passed.
- **Docs:** `web_docs/docs/development/people-claim-and-privacy.md` documents the endpoints, rules and storage.

## Nits
- The count-then-insert caps aren't atomic; concurrent requests can pass a cap by one or two. Acceptable for a manual pilot queue.
- `public_comment_id` is text, not an FK (dbt rebuilds the marts); the moderator screen should show a claim whose comment has gone.
- `B008` (`Depends` in defaults) as in every other route.

No blocking findings.
