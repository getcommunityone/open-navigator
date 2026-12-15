---
pr: 3352
branch: fix/3351-question-menu-width
title: "fix(home): the Question menu keeps its words; Compare wraps below when both don't fit (#3351)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (Claude Opus 5.5); small layout fix, no subagent
verdict: approve
---

# PR Review: fix(home): the Question menu keeps its words; Compare wraps below when both don't fit

## Summary
The home map's Question menu collapsed to "I." because a native select can't wrap and the one-row layout let its wrapper shrink to zero. The row now lives in `ReadsMenus`. It always wraps, and the question keeps at least `min(100%, 22rem)`, so Compare moves to the next line instead. Behaviour is otherwise unchanged. Verdict: approve.

## Scope of Change
- Files changed: 4. `useQuestionReads.tsx` uses the new `ReadsMenus.tsx`, which has a test, plus one docs line.
- Areas touched: web_app, web_docs.

## CI Status
Required checks were running when this was written; the PR merges only when they're green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
- **Personal data:** clean.
- **Destructive changes:** clean.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- **Wraps more often now.** At typical widths the menus now take two lines (row height 72 px at 1400 px), so the map sits about one line lower. This is intended: a readable question beats one line saved.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3351-…`, `Closes #3351`, and the issue has the four parts |
| Conventional Commits | ✅ | |
| UX simple first | ✅ | No new control; the question reads in full |
| Docs with the change | ✅ | `map-colour-rule.md` |

## Verification
- `npx tsc --noEmit`: clean.
- vitest on home, hooks and stance: 912 passed, 0 failed.
- Headless browser at 1100 and 1400 px: the full question shows, with Compare on the next line.
