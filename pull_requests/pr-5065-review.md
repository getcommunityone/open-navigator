---
pr: 5065
branch: fix/5064-honest-user-agent
title: "fix(scrapers): send our own name from the county crawler, four other readers and the document proxy"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 15a285f6c71b577c2db2354c03b6424f70d86529
verdict: approve
---

# PR Review: fix(scrapers): send our own name from the county crawler, four other readers and the document proxy

## Summary

Automated review (#648) for PR #5065 on `fix/5064-honest-user-agent`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/documents.py`
- `packages/scrapers/tests/test_one_user_agent_3561.py`
- `scripts/discovery/civicclerk_meetings_sync.py`
- `scripts/discovery/comprehensive_discovery_pipeline_jurisdiction.py`
- `scripts/discovery/curated_sources.py`
- `scripts/discovery/download_champds_meetings.py`
- `scripts/discovery/meetings_sitemap_discovery.py`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `15a285f6c71b`.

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
