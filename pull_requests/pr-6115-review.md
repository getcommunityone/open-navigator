---
pr: 6115
branch: fix/6114-census-hang
title: "fix(near-home): the block map asks again when the Census map service hangs (#6114)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: 80b261607debe268ddf7f5e7962831ce9f1b30a6
verdict: approve
---

# PR Review: fix(near-home): the block map asks again when the Census map service hangs (#6114)

## Summary

Automated review (#648) for PR #6115 on `fix/6114-census-hang`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/utils/censusBlocks.test.ts`
- `web_app/src/utils/censusBlocks.ts`
- `web_docs/docs/development/my-block-around-you.md`

## CI Status

See the PR checks on `80b261607deb`.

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
