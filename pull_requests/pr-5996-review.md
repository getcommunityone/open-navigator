---
pr: 5996
branch: fix/5883-topic-nightly-database-restart
title: "fix(hosting): the nightly topic job tries a step again after a database restart"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 4110851f67566ef4a2a87f806eb22f177a6ce9e6
verdict: approve
---

# PR Review: fix(hosting): the nightly topic job tries a step again after a database restart

## Summary

Automated review (#648) for PR #5996 on `fix/5883-topic-nightly-database-restart`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `packages/hosting/tests/test_topic_nightly_database_restart_5883.py`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `4110851f6756`.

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
