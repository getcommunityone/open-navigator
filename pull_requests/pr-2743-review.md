---
pr: 2743
branch: feat/2726-quoted-captions
title: "feat(ingestion): fetch timed captions for the YouTube videos the site quotes"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 07104e504e346a7c08a4b89e8654df0afda9f6e8
verdict: approve
---

# PR Review: feat(ingestion): fetch timed captions for the YouTube videos the site quotes

## Summary

Automated review (#648) for PR #2743 on `feat/2726-quoted-captions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/event_documents.sql`
- `packages/scrapers/src/scrapers/youtube/fetch_quoted_captions.py`
- `packages/scrapers/tests/test_fetch_quoted_captions_2726.py`
- `web_docs/docs/development/quote-start-times.md`

## CI Status

See the PR checks on `07104e504e34`.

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
