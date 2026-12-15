---
pr: 3670
branch: perf/3665-passage-speaker-locate-once
title: "perf(dbt): locate meeting_passage_speaker fragments against one copy of each transcript"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: a7906c20601399b0fa10629e1ddb6d8d818d4a75
verdict: approve
---

# PR Review: perf(dbt): locate meeting_passage_speaker fragments against one copy of each transcript

## Summary

Automated review (#648) for PR #3670 on `perf/3665-passage-speaker-locate-once`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/meeting_passage_speaker.sql`

## CI Status

See the PR checks on `a7906c206013`.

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
