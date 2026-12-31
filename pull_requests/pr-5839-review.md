---
pr: 5839
issue: 5833
branch: fix/5833-reels-row-words
title: "fix(home): each Reels clip says what it is about, and the row says what it counts"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: c6f8865a7bc2ee4ee7ab123579668138da9d6a65
verdict: approve-with-nits
---

# PR 5839: what each Reels clip on Home is about

## Summary
Each clip in Home's Reels row shows its headline, result and date; the four come from different meetings; the link and the line above say what is counted, from where and since when.

## Scope of Change
`ReelsStrip.tsx`, `GET /api/reels` (`first_meeting_date` on a place's first page), generated types, tests and two docs pages.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- Long headlines about homes are cut on a phone after three lines; the clip's page has them whole.

## Rules checked
- Numbers match: the row and the Reels tile still read one answer, and a test checks it.
- No made-up data: the date is the earliest meeting among the clips counted; nothing is said when it isn't known.
- Headlines are named as AI summaries. Homes show as the site already names them, never by address.
- 30 web tests and 117 API tests pass; photographed on computer and phone.
