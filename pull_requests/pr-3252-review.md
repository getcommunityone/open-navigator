---
pr: 3252
branch: fix/3211-news-gate-place-names
title: "fix(news): a given name inside a county name no longer fires the name gate (#3211)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: ee5c308b1b8c5b5fbdb89b1f274b30720ccea4ad
verdict: approve
---

# PR Review: fix(news): a given name inside a county name no longer fires the name gate (#3211)

## Summary

Automated review (#648) for PR #3252 on `fix/3211-news-gate-place-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `dbt_project/macros/news_gate.sql`
- `dbt_project/tests/assert_news_gate_known_answers.sql`
- `packages/core-lib/src/core_lib/privacy/news_gate.py`
- `tests/test_api_news.py`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `ee5c308b1b8c`.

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

## Coordinator review

- Privacy: the exception is narrow. A given-name word is excused only when it is directly followed by County, Parish or Borough and the story's state is known. "John Walker arrested" is still withheld. In "Sheriff John Walker at Walker County", the word "john" still fires, so the headline is still withheld. A bare surname was already allowed before this change.
- Parity: the same suffix rule is in `news_gate.sql` (`\m<word>\s+(county|parish|borough)\M`, case-insensitive) and in `core_lib.privacy.news_gate` (`\b<word>\s+(?:county|parish|borough)\b` on the lowercased title). `state_code` is optional, so other callers keep the old behaviour.
- Tests: 143 passed before the change and 147 after. The dbt known-answers test gained 5 cases and passes. No model was run.
- Scope: city names are left out and filed as #3251. The issue has a dated note about the split.

Verdict: approve.
