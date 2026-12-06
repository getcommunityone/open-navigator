---
pr: 1997
branch: feat/1996-mark-speaker-turns
title: "feat(llm): mark speaker turns in the passage Jev reads, so residents aren't read as the chair"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 3bf8eaf8090c31b4a570568753f6be688ddeb1de
verdict: approve
---

# PR Review: feat(llm): mark speaker turns in the passage Jev reads, so residents aren't read as the chair

## Summary

Automated review (#648) for PR #1997 on `feat/1996-mark-speaker-turns`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/typesafe/propositions.py`
- `packages/llm/tests/fixtures/propositions/bike-lanes.yaml`
- `packages/llm/tests/fixtures/propositions/data-centers.yaml`
- `packages/llm/tests/fixtures/propositions/guns.yaml`
- `packages/llm/tests/fixtures/propositions/homelessness-and-shelters.yaml`
- `packages/llm/tests/fixtures/propositions/license-plate-readers.yaml`
- `packages/llm/tests/fixtures/propositions/parks-funding.yaml`
- `packages/llm/tests/fixtures/propositions/pickleball.yaml`
- `packages/llm/tests/fixtures/propositions/short-term-rentals.yaml`
- `packages/llm/tests/fixtures/propositions/traffic-safety.yaml`
- `packages/llm/tests/fixtures/propositions/water-fluoridation.yaml`
- `packages/llm/tests/test_propositions.py`
- `packages/llm/tests/test_validate_propositions.py`
- `pull_requests/pr-1997-review.md`
- `web_docs/docs/development/jev-topic-positions-design.md`

## CI Status

See the PR checks on `3bf8eaf8090c`.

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
