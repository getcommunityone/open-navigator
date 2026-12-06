---
pr: 2052
branch: perf/2050-topic-link-video-index
title: "perf(dbt): index topic_transcript_link on video_id, so story pages stop waiting 30-60 s"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 8d445849cb81e1777267ebdd428f9997ea33c7f9
verdict: approve
---

# PR Review: perf(dbt): index topic_transcript_link on video_id, so story pages stop waiting 30-60 s

## Summary

Automated review (#648) for PR #2052 on `perf/2050-topic-link-video-index`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/topic_transcript_link.sql`

## CI Status

See the PR checks on `8d445849cb81`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
