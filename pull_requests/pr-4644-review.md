---
pr: 4644
branch: fix/4618-disputed-decisions-rule
title: "fix(counts): share disputed rule across lenses and decision browse (#4618)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: eb7cf0ff2fbd2815106a53b00909450ad2c8f16a
verdict: approve
---

# PR Review: fix(counts): share disputed rule across lenses and decision browse (#4618)

## Summary

Automated review (#648) for PR #4644 on `fix/4618-disputed-decisions-rule`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/decision_browse.py`
- `api/routes/lenses.py`
- `tests/test_api_lenses_contested_4618.py`
- `web_docs/docs/development/nonprofit-law-and-neutrality.md`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `eb7cf0ff2fbd`.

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
