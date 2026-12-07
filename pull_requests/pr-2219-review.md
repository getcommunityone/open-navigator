---
pr: 2219
branch: feat/2206-seo-detail-pages
title: "feat(seo): detail pages get their own title, description, body text and sitemaps"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: db8fc8b102f478d8507a0c480aa70e75727575b1
verdict: approve
---

# PR Review: feat(seo): detail pages get their own title, description, body text and sitemaps

## Summary

Automated review (#648) for PR #2219 on `feat/2206-seo-detail-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/seo.py`
- `api/seo.py`
- `api/seo_detail.py`
- `tests/test_seo.py`
- `web_app/src/components/stance/SentenceHeading.test.tsx`
- `web_app/src/components/stance/SentenceHeading.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/pages/BodyDetail.tsx`
- `web_docs/docs/operations/seo-sitelinks.md`

## CI Status

See the PR checks on `db8fc8b102f4`.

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
