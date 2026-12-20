---
pr: 4835
branch: fix/4821-stg-youtube-event-missing
title: "fix(youtube): give rebuild command when stg_youtube__event is missing (#4821)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: ea3202ac313484f2407be68e506a61a02648de69
verdict: approve
---

# PR Review: fix(youtube): give rebuild command when stg_youtube__event is missing (#4821)

## Summary

Automated review (#648) for PR #4835 on `fix/4821-stg-youtube-event-missing`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/youtube/promote_to_c1_event.py`
- `packages/ingestion/tests/test_promote_jurisdiction_name_from_staging.py`
- `web_docs/docs/development/batch-load-tab.md`

## CI Status

See the PR checks on `ea3202ac3134`.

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
