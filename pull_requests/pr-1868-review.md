---
pr: 1868
branch: fix/1751-trending-sensitive-guard
title: "fix(trends): add error-severity dbt privacy guards for sensitive trending terms"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: bd52df62269c6c7460bb6a22df1af1354ff5e7a0
verdict: approve
---

# PR Review: fix(trends): add error-severity dbt privacy guards for sensitive trending terms

## Summary

Automated review (#648) for PR #1868 on `fix/1751-trending-sensitive-guard`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `dbt_project/tests/assert_trending_term_evidence_no_speaker_on_sensitive.sql`
- `dbt_project/tests/assert_trending_term_sensitive_matches_candidate.sql`
- `tests/test_trending_terms.py`
- `web_docs/docs/development/trending-terms-and-hot-words.md`

## CI Status

See the PR checks on `bd52df62269c`.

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
