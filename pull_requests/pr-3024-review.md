---
pr: 3024
branch: fix/2224-person-pages-noindex
title: "fix(seo): person pages are noindex unless the person is a public official"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: f359ec2434c130ffdabc00c9c70a18dc48ce15a2
verdict: approve
---

# PR Review: fix(seo): person pages are noindex unless the person is a public official

## Summary

Automated review (#648) for PR #3024 on `fix/2224-person-pages-noindex`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/seo.py`
- `api/seo_detail.py`
- `tests/test_seo.py`
- `web_app/src/data/seo/routes.json`
- `web_app/src/utils/routeMeta.test.ts`
- `web_docs/docs/development/people-claim-and-privacy.md`
- `web_docs/docs/operations/seo-sitelinks.md`

## CI Status

See the PR checks on `f359ec2434c1`.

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
