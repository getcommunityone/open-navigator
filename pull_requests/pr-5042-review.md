---
pr: 5042
branch: fix/4810-empty-channel-override
title: "fix(dbt): apply channel overrides when bronze has no channel id"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(dbt): apply channel overrides when bronze has no channel id

## Summary
Channel-wide YouTube overrides now apply when bronze has an empty channel id and LocalView still names the reviewed channel. After the local rebuild and attribution repair, Santa Clara and Ypsilanti Township meetings sit on the right governments, and the #4810 test passes. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 3 (+29 / -3)
- Areas touched: dbt_project / web_docs
- Commits: a40406ed7 fix(dbt): apply channel overrides when bronze has no channel id
- Range reviewed: `1e1dee760..a40406ed7`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean. Counts are local-warehouse figures.
- Personal data: clean
- Destructive data changes: clean. Attribution repair updates geo columns in place; no table drop.

## Strengths
- Fixes the remaining catalog gap after #4840: empty bronze channel ids.
- The existing #4810 test covers both recorded meetings and the place list.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Local warehouse still fails #4678 and #4660 recorded-meeting tests; those stay on their own issues.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4810 |
| dbt for transformations | yes | |
| Docs | yes | |
| Tests | yes | Existing #4810 test |

## Test Coverage
Local: guarded rebuild, attribution repair dry-run 0 remaining, #4810 test pass, docs build.

## Verdict
approve-with-nits. Merge when required CI is green.
