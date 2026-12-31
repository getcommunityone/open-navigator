---
pr: 5813
branch: fix/5812-archive-address
title: "fix(ingestion): look web.archive.org up with public DNS, since the VPN's lookup is wrong (#5812)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 8268bfab0b2f8a64b9469a33de448ea1cf62d74b
verdict: approve
---

# PR Review: fix(ingestion): look web.archive.org up with public DNS, since the VPN's lookup is wrong (#5812)

## Summary

Automated review (#648) for PR #5813 on `fix/5812-archive-address`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/internet_archive/government_documents.py`
- `packages/ingestion/src/ingestion/internet_archive/local_news.py`
- `packages/scrapers/src/scrapers/net/direct.py`
- `packages/scrapers/src/scrapers/net/public_dns.py`
- `packages/scrapers/tests/test_public_dns_5812.py`
- `web_docs/docs/development/internet-archive-community-media.md`

## CI Status

See the PR checks on `8268bfab0b2f`.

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
