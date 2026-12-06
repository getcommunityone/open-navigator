---
pr: 2169
branch: feat/1202-period-compare-coverage
title: "feat(api): period-compare says when the yearly counts aren't loaded"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 0296071e326a596759de510687037c001495357f
verdict: approve
---

# PR Review: feat(api): period-compare says when the yearly counts aren't loaded

## Summary

Automated review (#648) for PR #2169 on `feat/1202-period-compare-coverage`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_timeline.py`
- `tests/test_api_topic_timeline.py`
- `web_app/src/api/topicTimeline.ts`
- `web_app/src/components/stance/DumbbellChart.tsx`
- `web_app/src/utils/periodCompareNote.test.ts`
- `web_app/src/utils/periodCompareNote.ts`
- `web_docs/docs/development/story-charts-timeline-dumbbell.md`

## CI Status

See the PR checks on `0296071e326a`.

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
