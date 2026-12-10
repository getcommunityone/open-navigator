---
pr: 3045
branch: fix/3043-jev-no-public-questions
title: "fix(llm): Jev stops asking whether and how the public spoke"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 90c2a9bb01f3654a47b94a80a2e9094c9d9f99c4
verdict: approve
---

# PR Review: fix(llm): Jev stops asking whether and how the public spoke

## Summary

Automated review (#648) for PR #3045 on `fix/3043-jev-no-public-questions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/openpublica/jev_screen.py`
- `packages/llm/src/llm/typesafe/propositions.py`
- `packages/llm/src/llm/typesafe/screen_propositions.py`
- `packages/llm/src/llm/typesafe/screen_transcripts.py`
- `packages/llm/src/llm/typesafe/topic_lean.py`
- `packages/llm/tests/test_jev_no_public_questions_3043.py`
- `packages/llm/tests/test_openpublica_jev_screen.py`
- `packages/llm/tests/test_topic_lean.py`
- `web_docs/docs/development/data-center-meeting-lean.md`
- `web_docs/docs/development/jev-topic-positions-design.md`
- `web_docs/docs/development/jev-what-it-is-trusted-for.md`
- `web_docs/docs/development/topic-meeting-lean.md`

## CI Status

See the PR checks on `90c2a9bb01f3`.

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
