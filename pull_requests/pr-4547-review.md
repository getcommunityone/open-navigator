---
pr: 4547
branch: feat/3136-hospital-er-time-api-2
title: "feat(api): hospital ER visit times on care location points (#3136)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 1fda776906d04f487a0f8f5dcb15be595f3d29ad
verdict: approve
---

# PR Review: hospital ER visit times on care location points (#3136, API)

## Summary

Hospital points on the health cluster route carry the CMS OP-18b median ER time and its period, from
`hospital_ed_time`, with CMS credited in the response.

## Checks

- 15 route tests pass (3 new); API types regenerated and in sync.
- The ER query ran on the local warehouse; 3,288 of 4,077 OP_18b rows match a hospital point.

## Rules

- No fabricated data: a hospital with no CMS figure keeps nulls, never 0. The period is always sent with the figure,
  so nothing can call it live.
- Reads `public` only; the source file is credited and linked.
- The 911 line and the card wording belong to the UI slice and are listed as still to do in the docs.
- Docs updated in the same PR.

## Since the first review

- Doc fixes for the MDX build, the exact CMS URL in a test (CodeQL), and merges of main after #4548 and #4549; the 17
  care location tests pass after each.

## Nits

- None.
