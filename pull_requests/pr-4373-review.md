---
pr: 4373
branch: feat/4371-unknown-document-hosts
title: "feat(scrapers): keep agenda links on document sites we don't recognize, and count them (#4371)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: bb020be01b71eb6a686bf1be3759a4e84f79ba1f
verdict: approve
---

# PR Review: feat(scrapers): keep agenda links on document sites we don't recognize, and count them (#4371)

## Summary

Automated review (#648) for PR #4373 on `feat/4371-unknown-document-hosts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/document_hosts.py`
- `packages/scrapers/src/scrapers/discovery/page_links.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/tests/test_document_hosts_4371.py`
- `packages/scrapers/tests/test_survey_meeting_sources.py`
- `web_docs/docs/development/data-center-meeting-sources.md`

## CI Status

See the PR checks on `bb020be01b71`.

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
