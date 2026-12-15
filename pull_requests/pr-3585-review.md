---
pr: 3585
branch: feat/3569-follows
title: "feat(follows): follow places, leaders and topics with real counts; fix People Finder"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (Claude Code; no reviewer subagent available in this session, so the coordinator read the range against the rubric, AGENTS.md and CLAUDE.md)
head_sha: dcd6c362f
verdict: approve-with-nits
---

# PR Review: feat(follows): follow places, leaders and topics with real counts; fix People Finder

## Summary

The PR adds one follow model for places, leaders and topics on the existing `social_follows` table. Migration 118 widens
the CHECK and adds an index and a daily count view. It adds `/api/follows` routes (follow, unfollow and list need
sign-in; the count is public; nothing is cached) and a Follow button on the place page, the person page and People
Finder. People Finder's three defects are fixed: the missing route, ids taken from the list position, and the random
follower count. GA `subscribe` fires only on a server-confirmed new follow. It works: the unit, database and frontend
tests pass, the full backend suite passes, and a local end-to-end run against the real local API DB showed every route
behaving as specified. No blocking or should-fix findings survived verification. The verdict is approve-with-nits.

## Scope of Change

- Files changed: 23 (+1,764 / -114, excluding `web_app/src/lib/api.types.ts` and review files)
- Areas touched: api, web_app, web_docs, packages (migration SQL only), tests
- Commits:
  - c97372f49 feat(follows): follow places, leaders and topics with real counts; fix People Finder
  - d00b03609 docs(pr-3585): auto-write rubric review [skip review]
  - ae2489df8 fix(follows): counts only for signed-in readers, trace follow queries, key place follows by canonical id
  - dcd6c362f docs(pr-3585): auto-write rubric review [skip review]
- Range reviewed: `7978f0016..dcd6c362f`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| Backend Tests (Python) | pending at writing (full suite passed locally: 2,669 passed, 92 skipped) |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No keys, passwords, tokens or `.env` content in the diff. The local end-to-end run used a throwaway
  JWT secret passed on the command line, which is not in the repo.
- **Fabricated data in a served path:** clean, and the PR removes one. `Math.random() * 500` is gone from
  `PeopleFinder.tsx`. Counts come only from `GET /api/follows/count` (a `COUNT(*)` of rows). Signed out, or on error, the
  page shows nothing. A test checks that the page source contains no `Math.random`, `index + 1` or `initialCount`.
- **Personal data:** clean.
  - A follow row stores the user id, the target and the time.
  - The routes log only the target type.
  - The count answer and `follow_daily_count` carry no user ids, target ids or emails, and a database test checks the
    view's columns.
  - GA params go through `cleanParams`.
  - Follow targets are public: places, officials in their role, topics.
- **Privacy and data ethics:** clean. Nothing emails anyone, no scraping, no sensitive traits.
- **Destructive or bulky data changes:** none. Migration 118 drops and re-adds a CHECK constraint (no rows touched) and
  creates an index and a view. It is idempotent and keeps `cause` while cause rows remain. It was applied only to the
  local API DB.

## Strengths

- Reuses `social_follows` and its partial unique index rather than adding a second subscription table.
- `created` in the follow answer makes the GA event exact: no event on repeat clicks or on follows that were already
  there.
- The database test runs the real migration chain on a throwaway cluster, including a database that never ran 117,
  which is the local drift the audit found.
- Fetching counts only for signed-in readers keeps anonymous page views from waking Lakebase, in line with today's
  #3544, #3547 and #3548 work.
- People Finder loads the reader's leader follows once instead of one status call per card.
- It also fixes `/api/social/*` answering 500 when signed out: `get_current_user` returns None, so the routes now use
  `require_auth`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- **The 404 body for an unknown target is the global "Page not found" text.** In `api/routes/follows.py`
  `_require_target`, the app's error handler replaces `detail` with "We couldn't find '/api/follows'". The status (404)
  is right and the frontend only reads the status. Verified with a live `curl` against the branch API on :8019. A
  route-specific message would read better. Leave it until the error handler supports custom 404 text.
- **No Follow button on story pages yet.** The API accepts `topic`, but no page offers it. This is deliberate and
  documented (the button arrives with alerts, #3578). Listed so nobody reads it as an omission.
- **Pre-existing, out of scope:** `public_reader` (migration 112) can SELECT `public."user"` and `public.social_follows`.
  Verified with `has_table_privilege` on the local warehouse. Filed as #3588 (`bug`, `action-item`), not fixed here.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `feat/3569-follows`; `Closes #3569`; the issue has all four parts and `Story: CIV-6.2`, attached in Jira (SCRUM-2351). Follow-ups #3576, #3577, #3578 and #3588 are their own issues. |
| Conventional Commits | yes | Both code commits have scopes and the co-author trailer. |
| No fabricated data | yes | Removes the random count; see scans. |
| New Python in `packages/` | yes | No `scripts/` additions. The migration sits with the others in `packages/hosting/scripts/neon/migrations/`. |
| dbt for transformations | n/a | Runtime API table. The count view is a plain aggregate over it in the API DB, as the task's "SQL view in the API DB" asks; dbt doesn't manage runtime tables. |
| Naming | yes | No `dim_`/`fact_`. The view is named for what it holds. |
| Keys | yes | `social_follows` has PK `id` and FK `follower_id` → `user.user_id` (CASCADE). The view's natural key (`target_type`, `follow_date`) is documented; a view can't declare one. Target ids point at views, so the API checks them. |
| Calendar years | n/a | |
| Scope label matches filter | n/a | No filters added. |
| Match evidence on filtered tiles | n/a | |
| Docs | yes | New `web_docs/docs/development/follows-and-subscriptions.md` (kebab-case, frontmatter); `social-follows.md` and `analytics-events.md` updated. |
| Telemetry and logging | yes | `follows.lookup-targets` and `follows.count` spans; loguru logs carry the target type only. |
| Tests | yes | API, database and frontend tests. Each would fail before the change: there was no route, the CHECK rejected the types, and People Finder sent the position id. |
| Shared libraries | n/a | No `packages/` Python changed. `api/` was tested with the root and `api/tests` suites. |

## Test Coverage

- `tests/test_follows_routes.py` (13): follow per type, duplicate, unfollow and repeat, only your own follow removed, 401
  on POST/DELETE/GET, public count with a real 0 and no identities, 404 and 422, list labels, filters and URLs, and other
  follow kinds left out.
- `tests/db/test_follows_db.py` (7, real Postgres): before and after 118, all three types stored, 404 against real marts,
  list names, the view's columns and counts, idempotent, after 117, `cause` kept.
- `tests/test_response_cache_allowlist_3540.py`: `/api/follows` is classed never and `/api/follows/count` short.
- `web_app/src/components/FollowTargetButton.test.tsx` (16): states (signed out, signed in, following, disabled while auth
  loads, no id), real count only for signed-in readers, no count call when signed out, the click action, the sign-in
  prompt returning to the page, API calls with stable ids, `subscribe` only when `created`, People Finder ids and no
  random numbers.
- `web_app/src/lib/needsAuth.test.ts`: the token now goes to `/follows`.
- Run locally:
  - `pytest tests api/tests`: 2,669 passed, 92 skipped;
  - `vitest` full suite: 2,758 passed (before the last 2 tests were added; the file was re-run after, 16 passed);
  - `tsc --noEmit` clean; `npm run build` OK; `ruff check` on the new files clean apart from B008 (FastAPI `Depends`
    and `Query` defaults, the repo-wide pattern).
- Not covered: a browser click-through. The repo has no jsdom; the logic is covered through pure functions and static
  render.

## Verdict

**approve-with-nits.** Nothing must change first. Merge once Backend Tests is green on the head commit.
