---
pr: 3835
branch: fix/3829-appling-homepage-candidate
title: "fix(scrapers): add applingcountyga.org as Appling County's homepage override"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: fix(scrapers): add applingcountyga.org as Appling County's homepage override

## Summary
Adds one row to the `jurisdiction_website_url_overrides` dbt seed so Appling County (`appling_13001`) lists its
real county domain, `applingcountyga.org`, as an `override` homepage candidate, which the crawler ranks first. A
new pytest guards the seed's shape and the Appling row. The change is correct and small. It changes a seed that
feeds `int_jurisdiction_websites`, so it carries `hold: dbt rebuild` and waits for the owner. Verdict: approve.

## Scope of Change
- Files changed: 2 (+46 / -0), plus this review
- Areas touched: dbt_project (seed), tests
- Commits: 00f36c7 fix(scrapers): add applingcountyga.org as Appling County's homepage override
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (a real government URL, no figures).
- Personal data: clean.
- Destructive data changes: clean (adds a seed row; nothing removed).

## Strengths
- Uses the existing override path (`website_source = 'override'`, priority 0) rather than a new mechanism.
- Seed test also checks every existing row is an absolute https URL with no duplicate pairs.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #3829, `fix/3829-…` |
| Conventional Commits | Yes | |
| No new `scripts/` code | Yes | |
| dbt changes held for rebuild | Yes | `hold: dbt rebuild` |
| Docs with the change | N/A | no behaviour or contract change |

## Test Coverage
`tests/test_jurisdiction_website_url_overrides_seed.py` (2 tests) passed locally. Not run: `dbt seed`/`dbt build`
and a live Appling crawl (owner's warehouse and crawl machine).

## Verdict
approve. Merge waits for the owner's dbt rebuild (`hold: dbt rebuild`).
