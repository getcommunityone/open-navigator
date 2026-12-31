---
pr: 5840
issue: 5837
branch: fix/5837-reel-words-gaps
title: "fix(reels): the large words have no gaps, and planning words are put right"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: 664ed3eb40998ba86a6498acaf20c56bf3edc453
verdict: approve-with-nits
---

# PR 5840: no gaps in the large words under a clip

## Summary
On the clip the owner reported, 12.4 of 60 seconds had no words; 0.2 now. Three planning words that YouTube's captions get wrong are put right.

## Scope of Change
`clipWords.ts`, its tests and `reels-design.md`. No API or data change.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The words are still timed from whole caption lines, so a word can light up a fraction of a second early or late.

## Rules checked
- Privacy: the hold-out rules are unchanged but for one false alarm (a role word such as "Applicant" is not a surname). New tests check that a real name in the same sentence is still held out, and that "…" stands for held-out lines.
- No made-up words: only three known mistakes of the source are corrected, and the docs say so.
- 33 tests pass.
