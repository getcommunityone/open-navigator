---
pr: 3771
branch: perf/3469-incremental-passage-speaker
title: "perf(dbt): make meeting_passage_speaker incremental by video_id and add 3h statement_timeout"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 73782296350b870f8df70030a72cee3aac80d002
verdict: approve
---

# PR Review: perf(dbt): make meeting_passage_speaker incremental by video_id and add 3h statement_timeout

## Summary

Automated review (#648) for PR #3771 on `perf/3469-incremental-passage-speaker`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/meeting_passage_speaker.sql`
- `dbt_project/profiles.yml.example`
- `pull_requests/pr-3771-review.md`
- `web_docs/docs/development/speaker-names-from-self-introductions.md`

## CI Status

See the PR checks on `73782296350b`.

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
