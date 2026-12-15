---
pr: 3702
branch: fix/3656-delevan-website-pair-denylist
title: "fix(dbt): stop serving Yorkshire's website for Delevan, NY"
author: cloud worker 9 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(dbt): stop serving Yorkshire's website for Delevan, NY

## Summary
Adds a per-place hostname denylist seed (`jurisdiction_website_pair_denylist`) and filters it in the final select of
`int_jurisdiction_websites`, so the Town of Yorkshire's site can no longer reach the Village of Delevan from the NYCOM
league row or the Wikipedia infobox, while Yorkshire keeps it. A singular dbt test guards both the candidate table and
`jurisdictions.website_url`. The docs page explains the new seed and when to use it instead of the global denylist.
The change parses and compiles; the predicate was checked on a throwaway Postgres. Approve with nits.

## Scope of Change
- Files changed: 5 (+~85 / -0)
- Areas touched: dbt_project, web_docs
- Commits: fix(dbt): stop serving Yorkshire's website for Delevan, NY
- Range reviewed: `origin/main..fix/3656-delevan-website-pair-denylist`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types / PR conventions | see PR checks on head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (no served numbers; an empty website is shown rather than a guess).
- Personal data: clean (public government hostnames only).
- Destructive data changes: clean (seed + model filter; no table drops).

## Strengths
- Keyed by (jurisdiction, hostname), so the correct owner of the site is unaffected.
- Matches both `domain_name` and the host of `website_url`, so legs that leave `domain_name` empty or carry `www.` are covered.
- Filter applies to the remapped jurisdiction id (after CDP→town), the id that is actually served.
- Regression test reads the served mart as well as the intermediate.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `dbt_project/seeds/jurisdiction_website_pair_denylist.csv`: bare and `www.` hosts are listed separately; the filter could strip a leading `www.` instead. Kept explicit for now (documented).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/3656-…`, `Closes #3656`, issue has all four parts |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | |
| dbt for transformations | ✅ | logic in dbt |
| Naming | ✅ | `website_url` unchanged, no dim/fact |
| Keys | n/a | intermediate model, no public schema change |
| Docs | ✅ | jurisdiction-website-matching.md updated |
| Tests | ✅ | singular dbt test added |

## Test Coverage
- `dbt parse`, `dbt compile` for the model and the new test (packages stubbed locally; hub.getdbt.com blocked in the cloud session).
- Predicate run on throwaway Postgres 16: listed pairs drop, other rows stay.
- Not run: `dbt seed` + `dbt build -s int_jurisdiction_websites+` on the warehouse (owner's machine); `dbt ls --select int_jurisdiction_websites+` needs the warehouse connection for this project and was not run.

## Verdict
approve-with-nits — mergeable once required CI is green. After merge the owner's next build must run
`dbt seed --select jurisdiction_website_pair_denylist` before `int_jurisdiction_websites+`.
