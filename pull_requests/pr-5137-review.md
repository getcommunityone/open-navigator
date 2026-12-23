---
pr: 5137
branch: fix/5103-data-center-count-one-rule
title: "fix(topics): show the same meeting count on the map, captions and outcomes"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 426f05cfe8758323b1eb12b3752528362188e930
verdict: approve
---

# PR Review: fix(topics): show the same meeting count on the map, captions and outcomes

## Summary

Automated review (#648) for PR #5137 on `fix/5103-data-center-count-one-rule`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `api/routes/topic_caption_facts.py`
- `api/routes/topic_outcomes.py`
- `dbt_project/models/marts/topic_outcome_count.sql`
- `tests/test_api_topic_caption_facts.py`
- `tests/test_api_topic_outcomes.py`
- `web_docs/docs/development/topic-outcome-count.md`
- `web_docs/docs/guides/data-stories-changes/2026-12-20-3012-data-center-term-match-count.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `426f05cfe875`.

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
