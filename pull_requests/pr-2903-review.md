---
pr: 2903
branch: chore/2825-retire-tml-list-reader
title: "chore(ingestion): retire the duplicate TML list reader"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: a84564653f253c0bfb70206784eef48847f8c127
verdict: approve
---

# PR Review: chore(ingestion): retire the duplicate TML list reader

## Summary

Automated review (#648) for PR #2903 on `chore/2825-retire-tml-list-reader`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/leagueofcities/tml_tx.py`
- `packages/ingestion/tests/test_tml_tx_2775.py`
- `web_docs/docs/data-sources/league-officials.md`

## CI Status

See the PR checks on `a84564653f25`.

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
