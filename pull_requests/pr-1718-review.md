---
pr: 1718
branch: fix/1705-outcomes-lean-and-dc-wording
title: "fix(api): the public's lean is counted one way, and coverage says 50 states and DC"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 97c54effbe0bcc7f9a3655db383dc240da47a2da
verdict: approve
---

# PR Review: fix(api): the public's lean is counted one way, and coverage says 50 states and DC

## Summary

Automated review (#648) for PR #1718 on `fix/1705-outcomes-lean-and-dc-wording`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/recorded_coverage.py`
- `api/routes/topic_caption_facts.py`
- `api/routes/topic_outcomes.py`
- `tests/test_api_data_center_sites_timeline.py`
- `tests/test_api_topic_outcomes.py`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/coverageLine.test.ts`
- `web_app/src/utils/coverageLine.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `97c54effbe0b`.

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
