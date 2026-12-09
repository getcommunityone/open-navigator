---
pr: 2737
branch: feat/2736-gov-robots
title: "feat(scrapers): state directory crawl ignores robots.txt on government sites"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 869040674a085b748486a3e0c835804940ccbb94
verdict: approve
---

# PR Review: feat(scrapers): state directory crawl ignores robots.txt on government sites

## Summary

Automated review (#648) for PR #2737 on `feat/2736-gov-robots`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `packages/ingestion/tests/test_state_directories_off_vpn.py`
- `packages/scrapers/src/scrapers/state_directories/crawl.py`
- `web_docs/docs/data-sources/usagov-state-local-directories.md`

## CI Status

See the PR checks on `869040674a08`.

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
