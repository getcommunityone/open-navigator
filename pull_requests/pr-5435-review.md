---
pr: 5435
branch: feat/5434-town-front-page
title: "feat(web_app): Your town opens like a newspaper front page, led by its latest decision"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: authoring agent (frontend specialist), self-review; no separate reviewer
head_sha: 076277710caee6af7faaa4f9104c94dbdc2ac2f8
verdict: approve-with-nits
---

# PR Review: town front page lead story

**Held for owner review: do not merge until the owner says so.**

## Summary
A lead story, side column and town Follow button on the front page. Frontend and one doc page.

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. Text comes from fields the meeting list already serves; a missing vote or summary says so.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- The page now has two follow actions (weekly email, town follow), which #5342 had reduced to one. Owner to confirm.
### 🔵 Nits / suggestions (Minor)
- The latest-meetings list lower down can repeat the lead meeting.
