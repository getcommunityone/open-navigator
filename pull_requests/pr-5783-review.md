---
pr: 5783
branch: fix/5779-discover-home-line-retry
title: "fix(scrapers): Discover asks a town website once from the home line when it refuses the VPN (#5779)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 8486204ea15f0108886d0bb1b6c10aa79159cb89
verdict: approve
---

# PR Review: fix(scrapers): Discover asks a town website once from the home line when it refuses the VPN (#5779)

## Summary

Automated review (#648) for PR #5783 on `fix/5779-discover-home-line-retry`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/dead_hosts.py`
- `packages/scrapers/src/scrapers/discovery/platform_detector.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/tests/test_discover_home_line_5779.py`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `8486204ea15f`.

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
