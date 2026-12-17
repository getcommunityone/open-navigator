---
pr: 4328
branch: fix/4324-place-links-front-page
title: "fix(search): a place's name opens its front page, not its Meetings tab"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-code (the session that wrote it)
head_sha: 4266ea87debafebb1e82f6a51ace2e4c75f6d802
verdict: approve
---

# PR Review: a place's name opens its front page

## Summary

Links labelled with a place's name open the town's front page. Links that say "meetings" or "documents" are unchanged. Closes #4324.

## Scans

Secrets, fabricated data, personal data, destructive changes: none.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None. Main's new ZIP and location answers (#4323) had the same link; they were changed in the merge.

### 🔵 Nit

- Map popups still say "Open meetings" and open Meetings, which is what they promise. Whether a map should lead to the front page is a separate choice.

## Checks

- Every link to `/meetings` in `api/` and `web_app/src` was read; the ones left name meetings or documents.
- Both addresses use the same page frame and place lookup, so every id that opened before still opens.
- 1,488 web tests before the merge with main, 27 in the files the merge touched after it. CI runs the rest, with the backend tests.
