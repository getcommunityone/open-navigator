---
pr: 2249
branch: feat/2246-openpublica-jev-haiku-rewrite
title: "feat(llm): Jev right-meeting screen and Haiku batch rewrite for Open Publica meetings"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 613e5f6f1d0fa96cb4f3d5466d97fd9d785c7128
verdict: approve
---

# PR Review: feat(llm): Jev right-meeting screen and Haiku batch rewrite for Open Publica meetings

## Summary

Automated review (#648) for PR #2249 on `feat/2246-openpublica-jev-haiku-rewrite`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/openpublica/__init__.py`
- `packages/llm/src/llm/openpublica/jev_screen.py`
- `packages/llm/src/llm/openpublica/rewrite.py`
- `packages/llm/tests/test_openpublica_jev_screen.py`
- `packages/llm/tests/test_openpublica_rewrite.py`
- `prompts/openpublica_summary_rewrite.md`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `613e5f6f1d0f`.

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
