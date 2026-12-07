---
pr: 2417
branch: feat/2412-lakebase-publish
title: "feat(hosting): publish public to Lakebase, only what dbt rebuilt, with a shrink guard and keys kept (#2412)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 997f32c96604d82ba2d96cfa63b665464de4efd9
verdict: approve
---

# PR Review: feat(hosting): publish public to Lakebase, only what dbt rebuilt, with a shrink guard and keys kept (#2412)

## Summary

Automated review (#648) for PR #2417 on `feat/2412-lakebase-publish`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/tests/test_lakebase_publish_2412.py`
- `web_docs/docs/deployment/lakebase-production.md`

## CI Status

See the PR checks on `997f32c96604`.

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
