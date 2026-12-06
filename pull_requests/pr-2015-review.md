---
pr: 2015
branch: feat/2014-direct-route-retry
title: "feat(scrapers): retry website requests that fail at the network level without the VPN (#2014)"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 2368a0a9ec09e465ab575f25f0d6af11a315fcda
verdict: approve
---

# PR Review: feat(scrapers): retry website requests that fail at the network level without the VPN (#2014)

## Summary

Automated review (#648) for PR #2015 on `feat/2014-direct-route-retry`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/scrape_http.py`
- `packages/scrapers/src/scrapers/meetings/doctext.py`
- `packages/scrapers/src/scrapers/net/__init__.py`
- `packages/scrapers/src/scrapers/net/direct.py`
- `packages/scrapers/src/scrapers/platforms/doctext.py`
- `packages/scrapers/src/scrapers/suiteone/doctext.py`
- `packages/scrapers/src/scrapers/suiteone/portal.py`
- `packages/scrapers/src/scrapers/suiteone/pubdates.py`
- `packages/scrapers/tests/test_net_direct.py`
- `packages/scrapers/tests/test_platforms_doctext.py`
- `pull_requests/pr-2012-review.md`
- `pull_requests/pr-2015-review.md`
- `web_docs/docs/development/crawl-networking.md`
- `web_docs/docs/development/meeting-documents.md`

## CI Status

See the PR checks on `2368a0a9ec09`.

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
