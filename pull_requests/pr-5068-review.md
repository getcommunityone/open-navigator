---
pr: 5068
branch: fix/5067-topic-nightly-stale-meta
title: "fix(dbt): build the transcript list in the topic nightly and drop impossible platform dates"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: b82454f8a935c29a26416c0862590405ba0c4835
verdict: approve-with-nits
---

# PR Review: fix(dbt): build the transcript list in the topic nightly and drop impossible platform dates

Read by an independent reviewer, then each finding was checked against the code. Replaces the automatic review.

## Scans

Secrets, fabricated data, personal data, privacy, neutrality, destructive changes: nothing found.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Fixed here: `hosting.city_batch_load` uses the same selector and has no topics step, so the four moved tests don't run in a city batch. The three topic tests already worked that way. `job-alerts.md` now says so.

### 🔵 Nit (Minor)

- Fixed here: stale counts in `nightly-rebuild-guard.md` and `nightly-crawl.md`, and an unclear comment in `int_event_documents__source.sql`.
- `guard_no_lost_keys` stops a short `int_event_documents__meta`, not one that is wrong in another way.

## Known failures this PR doesn't fix

- `unique_event_decision_extraction_key` (#4841) and `assert_recorded_meeting_places_same_named_cities_4660` (#5070). The topic nightly keeps failing until both are fixed.

## Verdict

Approve with nits.
