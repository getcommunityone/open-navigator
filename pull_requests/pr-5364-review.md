---
pr: 5364
branch: feat/5360-restore-5206-screens
title: "feat(web_app): put the saved 5206 menus, header, footer and pages back"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: coordinator (the agent that wrote the change; no separate reviewer)
verdict: approve-with-nits
---

# PR Review: feat(web_app): put the saved 5206 menus, header, footer and pages back

## Summary

Restores the owner's chosen version of the header, phone bar, footer, Home, town pages, `/stories`, story bar and
`/search`, with newer fixes on top. Compared with the saved version page by page; what differs is the list of kept
fixes in the pull request. The owner merges it: hold.

## Scope of Change

- Areas touched: web_app, web_docs, two link strings in `api/routes/money_flow.py`, pictures.
- Range reviewed: `origin/main...HEAD`

## CI Status

See the pull request's Checks tab for the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Fabricated data: clean. Destructive data changes: none.
- Personal data: no served field added. The pictures leave out search results, which name speakers as "First L.", and cover
  a reporter's byline.
- Nonprofit and neutral: the "information and research only" line stays on town, meeting, `/stories` and policy map pages,
  where the saved version had none.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- `web_app/src/components/place/DiscussionBreakdown.tsx`: the town and home breakdown is back with its "By person" tab,
  which has no data (#5280). It is the saved version's screen, so it stays unless the owner says otherwise.

### 🔵 Nits / suggestions (Minor)

- `api/routes/meeting_browse.py` still returns `meeting_summary` and `lead_decision`, which no screen reads now.

## Test Coverage

803 tests from `vitest --changed`, 408 that read source files, 670 related tests after merging `main`, 24 API tests and both
header browser checks pass. Not viewed by eye: signed-in and admin menus.

## Verdict

approve-with-nits. Merging waits for the owner.
