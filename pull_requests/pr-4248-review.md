---
pr: 4248
branch: feat/4239-how-it-works
title: "feat(web_app): How it works gets its own pages"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator
head_sha: e8d95a068a5fbe50089e0c8604dbc109d0e4b48f
verdict: approve-with-nits
---

# PR Review: feat(web_app): How it works gets its own pages

## Summary

Nine reader guides at their own addresses, plus the list that opens them. The text was read line by line against the code and the written rules: nothing promises a feature that isn't built, and no counts are shown. The About page's license claim is corrected to match LICENSE. Nothing blocking.

## Scans (secrets, fabricated data, personal data, destructive data changes)

All clean. The only figures are the counting rules (5 residents, 30%, 20 recorded meetings), tested against the constants in `readingKey.ts` and `topic_timeline.py`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The editorial standards restate decided rules. The owner may want to add a named contact or a response time, which no rule sets today.
- A guide's title and summary are held in `guides.tsx` and in `routes.json`; a test checks they match.

## Test Coverage

New tests cover the list, every guide, the unknown address, the search-engine entries and the counting numbers. Run locally: page tests, `tsc`, eslint, docs build.

## Scope of Change

- 10 files changed, 838 insertions(+), 2 deletions(-)
- Areas touched: web_app, web_docs
- Range reviewed: `origin/main...e8d95a068`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.
