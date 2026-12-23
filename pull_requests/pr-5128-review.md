---
pr: 5128
branch: fix/5127-topic-nightly-weekly-lines
title: "fix(dbt): add the weekly edition's lines without running out of temporary space"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 9f6ff2a33116e5aecdb2e9a5bfb3c9ce928a4a3a
verdict: approve
---

# PR Review: fix(dbt): add the weekly edition's lines without running out of temporary space

## Summary

Automated review (#648) for PR #5128 on `fix/5127-topic-nightly-weekly-lines`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/weekly_edition_item.sql`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `9f6ff2a33116`.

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
