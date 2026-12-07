---
pr: 2197
branch: feat/2192-seo-brand-term
title: "feat(seo): own a distinct brand search term and link the main sections site-wide"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 328858bcbe24d181902589152aa36ab29f6121bf
verdict: approve
---

# PR Review: feat(seo): own a distinct brand search term and link the main sections site-wide

## Summary

Automated review (#648) for PR #2197 on `feat/2192-seo-brand-term`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/seo.py`
- `tests/test_seo.py`
- `web_app/index.html`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/footerLinks.test.ts`
- `web_app/src/components/footerLinks.ts`
- `web_app/src/data/seo/routes.json`
- `web_docs/docs/development/seo-brand-disambiguation.md`
- `web_docs/docs/guides/site-navigation.md`
- `web_docs/docs/operations/seo-sitelinks.md`

## CI Status

See the PR checks on `328858bcbe24`.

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
