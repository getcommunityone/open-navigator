---
pr: 3650
branch: fix/2885-home-rank-bars
title: "fix(home): drop extra rank bars and the phone tap line"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (frontend lane; no extra subagent)
verdict: approve-with-nits
---

# PR Review: fix(home): drop extra rank bars and the phone tap line

## Summary
The home shape map no longer draws a bar for every ranked state or county under the rank line, and a touch screen no longer paints "Tap a county to see its numbers." or "Tap a state to fly into its counties." between the colour key and "How to read this map". The rank words stay on the fallback card (`data-callout-rank`), and the numbers card still renders its rows when they are passed. Verdict is approve-with-nits: the change matches #2885, and the one leftover is an unused colour constant.

## Scope of Change
- Files changed: 6 (+41 / -126, excluding generated files)
- Areas touched: web_app, web_docs
- Commits: `2eff7ba74` fix(home): drop extra rank bars and the phone tap line
- Range reviewed: `7c1e340be..2eff7ba74`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending on `2eff7ba74` at review time |
| Documentation Build | pending on `2eff7ba74` at review time |
| Backend Tests | pending on `2eff7ba74` at review time |
| API Types | pending on `2eff7ba74` at review time |
| PR conventions | pending (this file is the review it requires) |

Local checks already passed: touched vitest files (52), `tsc --noEmit`, `web_app` build, `web_docs` build.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The diff has no keys, tokens, cookies, or credentialed URLs.
- Fabricated data in a served path: clean. No new counts or dollar figures. Deleted tests used only fixture bar heights.
- Personal data: clean. No addresses, identities, or private records.
- Destructive or bulky data changes: clean. The deleted files are the unused rank-bar component and its test, not warehouse data or `data/cache/`.

## Strengths
- The rank sentence stays in the fallback reading, and the bar chart is gone from that card and from the data helper that only existed to draw it.
- The phone tap paragraph is removed as one block, so the colour key and "How to read this map" are adjacent.
- The numbers-card branch (`kpisShown` / `data-callout-columns`) is untouched, and a source test checks it is still there.
- The change note is the file the issue named, with frontmatter, and it does not rewrite older change notes.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/home/storyColors.ts` (`RANK_INK`): the constant is now only imported by `rankInk.test.ts`. The rank line uses `text-stone-800`, the same dark grey. Leaving the constant keeps the #2491 colour test; deleting it is optional and not part of this issue.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2885-home-rank-bars`. PR says `Closes #2885`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Pass | `fix(home): drop extra rank bars and the phone tap line` |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | No Python |
| dbt for transformations | Pass | No dbt or SQL |
| Naming | Pass | No new columns |
| Keys | Pass | No new tables |
| Calendar years | Pass | No year columns |
| Scope label matches filter | Pass | No filter change |
| Match evidence on filtered tiles | Pass | No search change |
| Docs | Pass | Change note under `web_docs/docs/guides/data-stories-changes/` |
| Telemetry and logging | Pass | No new logging |
| Tests | Pass | Source checks would fail if the bars or the tap sentences returned |
| Shared libraries | Pass | No `packages/` change |
| Home numbers card | Pass | KPI rows stay. Verified on the drilled Alabama card. |

## Test Coverage
`shapeMeasure.test.ts` asserts the home map source keeps `data-callout-rank`, does not mention `RankStrip` or the two tap sentences, and still draws `data-callout-columns`. `rankOf` and `calloutFor` tests still cover the rank words. Rendered check: phone 390×844 with touch, drilled Alabama, no tap line between the colour key and "How to read this map", numbers card rows present, no rank bars. `tsc --noEmit`, `web_app` build, and `web_docs` build passed locally.

## Verdict
approve-with-nits. Nothing must change before merge. The unused `RANK_INK` constant can stay.
