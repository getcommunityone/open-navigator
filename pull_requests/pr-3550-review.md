---
pr: 3550
branch: fix/3549-siting-side-words
title: "fix(map): siting questions say \"For building it here\" and \"Against building it here\", not \"Not here\""
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 4f069a20a2916c4446eab6b1bd1b137e5b9337d3
verdict: approve
---

# PR Review: fix(map): siting questions say "For building it here" and "Against building it here", not "Not here"

## Summary

Automated review (#648) for PR #3550 on `fix/3549-siting-side-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/pass2_question.csv`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/tests/test_question_seed.py`
- `web_docs/docs/development/topic-questions-rule.md`

## CI Status

See the PR checks on `4f069a20a291`.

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
