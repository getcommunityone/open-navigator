---
pr: 3684
branch: fix/3682-decision-provenance-video
title: "fix(api): decision provenance resolves the analysis through the video"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 9163e6a70a50ab10205de84bcdde0ccb3c5b695a
verdict: approve
---

# PR Review: fix(api): decision provenance resolves the analysis through the video

## Summary

Automated review (#648) for PR #3684 on `fix/3682-decision-provenance-video`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/decisions.py`
- `dbt_project/models/marts/_schema_event_analysis_provenance.yml`
- `dbt_project/models/marts/event_analysis_provenance.sql`
- `tests/test_api_decision_provenance.py`
- `web_docs/docs/development/analysis-provenance.md`

## CI Status

See the PR checks on `9163e6a70a50`.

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
