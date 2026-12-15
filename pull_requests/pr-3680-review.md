---
pr: 3680
branch: fix/2924-retired-youtube-place-ids
title: "fix(dbt): map retired YouTube place ids onto live jurisdictions"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: c6ed3b98351ab8be6b519ed7cc385c8283b3a51f
verdict: approve
---

# PR Review: fix(dbt): map retired YouTube place ids onto live jurisdictions

## Summary

Automated review (#648) for PR #3680 on `fix/2924-retired-youtube-place-ids`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_event_youtube_with_jurisdiction.yml`
- `dbt_project/models/marts/event_youtube_with_jurisdiction.sql`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `c6ed3b98351a`.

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
