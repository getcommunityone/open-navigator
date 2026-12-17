---
pr: 4180
branch: fix/4179-publish-spelling-words
title: "fix(search): publish the word list that corrects misspelled searches"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: eb9ec1c547c89ef8e595a215d983128064ad9ef9
verdict: approve
---

# PR Review: fix(search): publish the word list that corrects misspelled searches

## Summary

Automated review (#648) for PR #4180 on `fix/4179-publish-spelling-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `dbt_project/macros/publish_public_serving.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/db/test_spelling_word_list_4179.py`
- `web_docs/docs/development/data-contracts.md`

## CI Status

See the PR checks on `eb9ec1c547c8`.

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
