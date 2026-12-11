---
pr: 3154
branch: fix/3113-app-meeting-routes
title: "fix(api): api/app.py serves the meeting page routes (#3113)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
verdict: approve-with-nits
---

# PR Review: fix(api): api/app.py serves the meeting page routes (#3113)

## Summary

`api/app.py` now includes `api.routes.meetings` with `prefix="/api"`, as `api/main.py` does. So the
`Dockerfile.app` app serves `GET /api/meeting/{event_meeting_id}`, `/api/meeting/{video_id}/transcript` and
`/api/meeting/by-video/{video_id}`. A new test imports `api.app:app` and finds the three paths. `npm run gen:api`
added their types to `web_app/src/lib/api.types.ts` (+355 lines, no removals).

## Scope of Change

3 files: `api/app.py` (+4), `tests/test_api_app_meeting_routes.py` (new) and `web_app/src/lib/api.types.ts`
(regenerated).

## CI Status

Required checks were running at review time; merge waits for them. The API Types check confirms the regenerated types.
Agent run: the new test passed, with `api` imported from this worktree and no DB needed at import.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none.
- Personal data: none. The meeting routes keep their own redaction.
- Destructive data changes: none.

## Verification

- No route is shadowed: no other router in `app.py` uses the `/meeting` prefix, and `meeting_kind_reviews` there has
  only its admin router. `/{event_meeting_id}` is one path segment, so it never matches `/by-video/{video_id}`.
- The hosted site runs `api.main:app` (`.huggingface/supervisord.conf:19`), which already had these routes, so this PR
  changes no live behaviour. It fixes `Dockerfile.app` deploys and the API types.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in this PR's scope.

### 🔵 Nit (Minor)

1. A larger gap sits behind this one. `app.py` includes 22 routers against `main.py`'s 85, and 63 router modules are
   missing (topics, search, people, bills, decisions and more). So the generated API types and any `Dockerfile.app`
   deploy miss most routes, and `export_openapi.py`'s docstring wrongly calls `api.app:app` the deployed API. Logged
   as #3155 (bug, action-item).

## Verdict

**approve-with-nits**
