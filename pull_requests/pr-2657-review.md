---
pr: 2657
issue: 1687
branch: fix/1687-single-series-navy
title: "fix(stories): single-series chart marks are navy, so teal only ever means Spoke for"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: claude-code (/pr-review)
verdict: approve-with-nits
---

# PR Review: fix(stories): single-series chart marks are navy, so teal only ever means Spoke for

## Summary

Rule (a): single-series marks, the legends that match them, the bill stages, and the map's pin and hover cue read one --series navy. Stance marks, focus rings and links are unchanged. The new test fails on main (3 of 4) and passes here. The full suite and tsc are clean. Nits: no browser screenshots were taken, and the home map's pin and cue change colour, which the 9/10 rounds may re-score.

## Rubric

- **Issue first / branch / PR body:** #1687 has its four parts; the branch is `fix/1687-single-series-navy`; the body names the issue.
- **Decision recorded:** on a page under `web_docs/docs/development/` (or the governing page), with a dated line on the issue (AGENTS.md "Decisions are written down").
- **No fabricated data, privacy or secrets problems:** none.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- See the summary: no screenshots, and the home pin and cue colours change.

## Verdict

**approve-with-nits**
