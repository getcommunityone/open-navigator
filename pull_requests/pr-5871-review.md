---
pr: 5871
issue: 5690
branch: fix/5690-news-topics-local-stories
title: "fix(news): local stories keep to the topics a news tab asks for"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code (self-review)
head_sha: 0d6cc85cc3cfe2ea898cd2277b6f277c802520a5
verdict: approve-with-nits
---

# PR Review: local stories keep to the topics a news tab asks for

## Summary

A news tab that asks for topics now gets only the local stories known to be about them. Without topics nothing changes.

## Checked

- The db test (the route's own SQL) and the route test failed before the fix and pass now.
- Whole suite: 14,933 passed, 118 skipped.
- `EXISTS` keeps one row per story, also when it has two of the asked topics.
- No route, field or parameter changes, so the API types are the same.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in the code. How many local stories are left per topic tab was not measured: this session can't reach the warehouse.

### 🔵 Nit (Minor)

- A local story kept under a topic is still labelled `local-news` in `topic_slug`, as before.
