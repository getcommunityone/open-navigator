---
pr: 2514
branch: fix/2513-rising-headline-last-year
title: "fix(stories): rising headline says 'In the last year' and keeps the topic's lede (#2513)"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: claude (coordinator review, replaces the heuristic bot file)
head_sha: b445f9179
verdict: approve
---

# PR Review: #2514

## Scans
Secrets, fabricated data, personal data, destructive changes: none. It changes copy only, and every figure is still the real counts.

## Verified
- The national state_rising template now leads with 'In the last year '. foldPlacePossessive still finds the place blank (index 1), so 'America’s' stays one control. captionPlace's before/place/after split covers a leading phrase.
- overviewLead keeps the generic lede only when headlineSaysWhere is false (state_rising and meetings found). Volume, gap and least headlines still drop it.
- 72 tests pass, tsc is clean, and CI is green.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
None.

## Verdict
**approve**
