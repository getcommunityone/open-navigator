---
pr: 5157
branch: fix/5103-nightly-meeting-counts
title: "fix(hosting): rebuild the topic and recorded meeting counts every morning"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: c47b7c5e07e4351b65f216b03204bdd02fb3ba63
verdict: approve
---

# PR Review: fix(hosting): rebuild the topic and recorded meeting counts every morning

## Summary

Automated review (#648) for PR #5157 on `fix/5103-nightly-meeting-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_protected_after_drop_tags_1825.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `c47b7c5e07e4`.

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
