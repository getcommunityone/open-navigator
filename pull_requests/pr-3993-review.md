---
pr: 3993
branch: feat/3913-community-sitemap
title: "feat(seo): hosted community pages in the sitemap with their own title and preview"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: cloud worker 3 (coordinator)
verdict: approve-with-nits
---

# PR Review: feat(seo): hosted community pages in the sitemap with their own title and preview

## Summary
Adds the `community` sitemap kind and a server-side title, description and social preview for `/community/<id>`,
both driven by the same eligibility rule as `GET /api/community-sites/{id}`, and records the address decision, the
`.gov` help text and the owner's outreach draft in the design page. Tests pass locally. Approve with nits.

## Scope of Change
- Files changed: 3 (`api/seo_detail.py`, `tests/test_seo.py`, `hosted-community-websites-design.md`)
- Areas touched: api, tests, web_docs
- Range reviewed: `origin/main..feat/3913-community-sitemap`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. No secrets; the title and description use only the place row; no person data; no deletes. The outreach draft
is text in a doc; nothing sends it.

## Strengths
- Reuses `ELIGIBLE_WHERE` and `eligibility()`, so the sitemap, the meta and the API can't drift apart.
- An ineligible place gets `noindex`, and the wording never says "official website".

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The "thin pages" threshold (at least one section with records) isn't applied to the sitemap yet; the design page
  says it waits on #3914.
- `seo_detail` now imports `api.routes.community_sites` at module level; it imports cleanly (checked), but a future
  import of `seo_detail` from that route would be circular.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| Issue first, branch and PR name the issue | ✅ #3913 |
| Conventional Commits | ✅ |
| No fabricated data | ✅ |
| Docs with the change | ✅ design page |
| Contact / Cloud infrastructure | ✅ nothing sent, no DNS/Terraform |

## Test Coverage
`python -m pytest -q tests/ -k "seo or community"`: 117 passed, three new `test_community_*` tests.

## Verdict
approve-with-nits
