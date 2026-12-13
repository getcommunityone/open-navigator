---
pr: 3471
branch: fix/3462-topic-link-stale-place
title: "fix(topics): topic links keep their transcript's place, so state maps stop counting other states' meetings"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: 3794a1d1c8dc904591e555ab213074416bc53293
verdict: approve
---

# PR Review: fix(topics): topic links keep their transcript's place, so state maps stop counting other states' meetings

## Summary

Automated review (#648) for PR #3471 on `fix/3462-topic-link-stale-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/topic_transcript_link.sql`
- `dbt_project/tests/assert_topic_link_place_matches_keyword_topic.sql`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `3794a1d1c8dc`.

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
