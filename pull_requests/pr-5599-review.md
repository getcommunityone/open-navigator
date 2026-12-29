---
pr: 5599
branch: fix/5585-counted-meetings-503
title: "fix(api): the lists of meetings behind a topic's counts open again, with titles"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: c64ac5e8f0dd14747c046112c443e256bb8de476
verdict: approve
---

# PR Review: the lists of meetings behind a topic's counts open again

## Summary

Two routes named a column their table no longer has, so the list behind a topic story's meeting count failed for every topic.
Titles now come from the table that holds them.

## Scope of Change

`api/routes/topic_counted_meetings.py` and `api/routes/topic_reading_meetings.py`, their tests, a new column check, and one docs
page. The response fields and the API types are unchanged.

## CI Status

The checks run on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The column check covers these two files. Other routes with fake-pool tests can still name a dropped column.

## Neutrality, privacy and giving

Titles are copied text from public calendars and recordings, so they now go through the shared redaction, and both lists are on
the list that `tests/test_privacy_redaction_api.py` watches. Counts are plain sizes, not trends.

## Verification

- Four topics in three scopes on the local database: every list's total equals the count on the page.
- 212 tests passed.
