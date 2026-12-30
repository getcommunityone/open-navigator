---
pr: 5755
branch: fix/5753-civicclerk-video-links
title: "fix(scrapers): CivicClerk meetings keep the link to their video (#5753)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 716f38056d2d54671c38a064263b2fed0d9b091f
verdict: approve
---

# PR Review: fix(scrapers): CivicClerk meetings keep the link to their video (#5753)

## Summary

Automated review (#648) for PR #5755 on `fix/5753-civicclerk-video-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/jurisdiction_website_url_overrides.csv`
- `packages/scrapers/src/scrapers/platforms/public_portals.py`
- `packages/scrapers/tests/test_civicclerk_hosted_video_5753.py`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `716f38056d2d`.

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
