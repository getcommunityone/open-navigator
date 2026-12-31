---
pr: 5918
branch: feat/5915-vimeo-meeting-page
title: "feat(meetings): play a Vimeo meeting recording on our own page (#5915)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code (read-only reviewer subagent)
head_sha: d0e44e8f655e93eb0d56d219ddad190a1d58fb75
verdict: approve
---

# PR Review: feat(meetings): play a Vimeo meeting recording on our own page (#5915)

## Summary

Automated review (#648) for PR #5918 on `feat/5915-vimeo-meeting-page`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `pull_requests/pr-5918-review.md`
- `tests/test_api_place_meeting_list_4605.py`
- `web_app/src/App.tsx`
- `web_app/src/api/meetings.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/vimeoEmbed.test.ts`
- `web_app/src/lib/vimeoEmbed.ts`
- `web_app/src/pages/PlatformMeeting.test.tsx`
- `web_app/src/pages/PlatformMeeting.tsx`
- `web_app/src/utils/whatsNewCard.test.ts`
- `web_app/src/utils/whatsNewCard.ts`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `b4d6b7cc313e`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

A read-only reviewer read the diff at `3340a25` and asked for changes. Every finding below was checked in the code and fixed on this branch.

### 🔴 Blocking (Critical)

- Fixed: the new route was not in the keep-list in `web_app/src/App.routes.test.ts`, so the frontend tests failed.

### 🟡 Should fix (Important)

- Fixed: when a Legistar and a Vimeo listing of one meeting merged into a row, "View the records" opened our video page. It now links the government's records (`recordsLink`), with a test for both orders.
- Fixed: the endpoint returned the raw title "Agenda" where the list shows the board's name. Both now use `_PF_TITLE`.

### 🔵 Nit (Minor)

- Fixed: a failed place lookup gave a 500. The page now loads without the place link, as the list does.

## Checks after the fixes

- `vitest run`: 5,885 passed. `tsc --noEmit` and `eslint` on the changed files: clean.
- `pytest` on the two meetings list files: 33 passed.
- Not checked: real playback, and the endpoint against the warehouse.

## Verdict

**approve**
