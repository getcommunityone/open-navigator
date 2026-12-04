---
pr: 1820
branch: feat/1803-news-lead-handoff
title: "feat(ingestion): hand news leads to the existing crawl steps each night, capped and Jev-screened"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 9895d3810135064a6ecb095c3a0c244f1eec2400
verdict: approve
---

# PR Review: feat(ingestion): hand news leads to the existing crawl steps each night, capped and Jev-screened

## Summary

Automated review (#648) for PR #1820 on `feat/1803-news-lead-handoff`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `packages/ingestion/src/ingestion/news/crawl_leads.py`
- `packages/ingestion/tests/test_news_crawl_leads.py`
- `packages/scrapers/src/scrapers/youtube/rescan_homepage_channels.py`
- `packages/scrapers/tests/test_rescan_homepage_channels.py`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `9895d3810135`.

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
