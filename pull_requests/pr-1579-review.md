---
pr: 1579
branch: perf/1578-topic-story-scope
title: "perf(stories): settle topic story scope before fetching screens"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: Codex and frontend review agent
verdict: approve
---

# PR Review: perf(stories): settle topic story scope before fetching screens

## Summary

Topic stories defer screen queries until the state or national scope is known. A home map drill warms the same caption-facts cache entry used by the story, and pending place changes retain the previous map and city together.

## Scope of Change

- Web app and data stories guide
- Feature commit f55f2732 and the regression test in this review commit
- Base 1b52420e

## CI Status

The final head requires passing Frontend Build, Documentation Build, Backend Tests, API Types, and PR conventions checks before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

All four scans are clean. The regression test uses a test-only topic fixture.

## Strengths

Scope resolution, prefetch, and the headline share a cache key. The city survives a place-dialog pick in the URL and stays paired with the settled state during loading.

## Findings

No outstanding findings. Review identified a duplicate caption request and a mismatch between the pending URL city and the retained map. Both were corrected in the feature commit.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue and branch | Yes | Closes #1578 |
| Scope label and data | Yes | The rendered place updates after the scope check |
| Documentation | Yes | Updated the data stories guide |
| Tests | Yes | Added a regression for the first state load |
| Data, Python, dbt and telemetry | N/A | No changes in these areas |

## Test Coverage

The focused Vitest regression passed. It confirms a cold state deep link shows the loading placeholder and registers no topic screen queries before the scope settles.

## Verdict

Approve, pending required CI on the final head.
