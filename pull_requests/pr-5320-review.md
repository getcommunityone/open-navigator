---
pr: 5320
branch: feat/5316-discover-internal-links
title: "feat(scrapers): follow top internal meeting links and expand vendor detection"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 0a4abb54414c116b04923d40b5976bb31172158e
verdict: approve
---

# PR Review: feat(scrapers): follow top internal meeting links and expand vendor detection

## Summary

Automated review (#648) for PR #5320 on `feat/5316-discover-internal-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/comprehensive_discovery_pipeline.py`
- `packages/scrapers/src/scrapers/discovery/site_link_extractor.py`
- `packages/scrapers/tests/test_discovery_context_per_task.py`
- `packages/scrapers/tests/test_site_link_extractor.py`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `0a4abb54414c`.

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
