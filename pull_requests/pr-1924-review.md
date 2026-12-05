---
pr: 1924
branch: fix/1491-trending-school-board-titles
title: "fix(trends): exclude school-board titles and jurisdictions from trending terms"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: bf286a962867fb6c108cb83bfb66f6b4c7dc892b
verdict: approve
---

# PR Review: fix(trends): exclude school-board titles and jurisdictions from trending terms

## Summary

Automated review (#648) for PR #1924 on `fix/1491-trending-school-board-titles`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/trending_terms/int_trending_term__meeting.sql`
- `dbt_project/tests/assert_trending_term_evidence_excludes_school_boards.sql`
- `tests/test_trending_terms.py`
- `web_docs/docs/development/trending-terms-and-hot-words.md`

## CI Status

See the PR checks on `bf286a962867`.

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
