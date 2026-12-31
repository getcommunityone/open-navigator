---
pr: 5805
branch: fix/5804-archive-home-line
title: "fix(ingestion): archive.org readers try the home line when the VPN connection fails (#5804)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 833ded73e06ec47e604b49efed4003463c66199b
verdict: approve
---

# PR Review: fix(ingestion): archive.org readers try the home line when the VPN connection fails (#5804)

## Summary

Automated review (#648) for PR #5805 on `fix/5804-archive-home-line`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/ia-government-documents.yml`
- `.github/workflows/ia-local-news-wayback.yml`
- `packages/ingestion/src/ingestion/internet_archive/local_news.py`
- `packages/ingestion/tests/test_internet_archive_government_documents_5717.py`
- `packages/ingestion/tests/test_internet_archive_local_news_4896.py`
- `web_docs/docs/development/internet-archive-community-media.md`

## CI Status

See the PR checks on `833ded73e06e`.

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
