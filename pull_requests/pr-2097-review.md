---
pr: 2097
branch: fix/2095-whatsnew-summary
title: "fix(home): What's New and Recent meetings show the light AI summary instead of 'Not yet analyzed'"
author: johnbowyer
reviewed_at: 2026-12-06
reviewer: coordinator (a small, contained frontend change)
verdict: approve
---

# PR Review: What's New and Recent meetings show the light AI summary

## Summary
The home page's two meeting rails now use the light AI summary the API already returns, through the shared `pickHeadline` precedence (a full analysis wins; a summary needs both a title and text). Every summary is labelled "AI summary" with the existing tooltip. The card mapper moves into a tested util with no behaviour change for analyzed meetings. `meeting_headline` was rebuilt by name, and it only grew. Approve.

## Scope of Change
- Areas touched: web_app, web_docs, plus a data rebuild of `meeting_headline` (a dbt run, not a code change)
- Range reviewed: `c716c0c3..03b0b0e2`

## CI Status
| Check | Status |
|---|---|
| Required checks | Running; merge waits for them to pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Text shows only from `headline_*` fields; with none, the existing "Not yet analyzed" state stays.
- Personal data: clean. Summaries are already served and address-scrubbed in dbt (`meeting-headline-serving.md`, the address rule).
- Destructive data changes: none. The rebuild went from 3,287 to 3,634 rows, and nothing depends on the table.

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
| Issue first | Yes | #2095 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Match evidence / no dangerouslySetInnerHTML | Yes | Plain text only |
| Docs | Yes | `meeting-headline-serving.md` |
| Tests | Yes | `whatsNewCard.test.ts` covers all three cases |

## Test Coverage
Ran locally:
- vitest: 14 pass.
- `npx tsc --noEmit`: clean.
- `npm run build`: succeeds.

## Verdict
**approve.** Merge when the required checks are green.
