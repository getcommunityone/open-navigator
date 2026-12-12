---
pr: 3301
branch: feat/3295-hover-card-side-chip
title: "feat(home): the map's hover card says whether the quote shown is for or against (#3295)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5); small UI change, no subagent
verdict: approve
---

# PR Review: feat(home): the map's hover card says whether the quote shown is for or against

## Summary
The map's hover card by the pointer now names the side of the quote it shows, as the owner asked (#3295):
- on the national map, the rested state's current quote;
- on a drilled state map, the county's current quote.

The chip reuses the left card's stance colours and changes as Previous and Next step through the quotes. It only shows a recorded `for` or `against`. The review found one real problem and fixed it on the branch: a speaker who asked a question fell back to the meeting's stance ("Public for") on the national map. Now the meeting's stance is used only for a passage with no speaker side (`quoteCardSide`, tested). Verdict: approve.

## Scope of Change
- Files changed: 6, plus this review.
- Areas touched: web_app (home map hover card), web_docs (map colour rule).
- Range reviewed: `origin/main..HEAD`.

## CI Status
Required checks were running on the head commit when this was written; the PR merges only when they're green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. The chip shows only a side already in the served quote (`side`, `band`, `public_stance`). With no side, there's no chip.
- **Personal data:** clean. Nothing new is shown about a speaker beyond the side the left card already shows.
- **Destructive changes:** clean.

## Strengths
- One small helper (`cardSide`) decides what counts as a side, so a question, a split meeting, a vote or an unsided quote can never show as for or against.
- It uses the same stance colours as the left card's chip and the map, so red means against everywhere.
- It was checked in a real browser on both levels (Arizona on the national map, an Alabama county at `?map_state=AL`).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None left. The speaker-question fallback was fixed on the branch.
### 🔵 Nits / suggestions (Minor)
- Exporting the helpers from `MapQuoteControls.tsx` adds two react-refresh warnings, the same kind the file's existing helpers already give.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3295-…`, `Closes #3295`, and the issue has the four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | The chip shows only a recorded side |
| UX simple first / home numbers card stays | ✅ | One chip inside the existing hover card; nothing new over the map or the video |
| Docs with the change | ✅ | `map-colour-rule.md` |

## Verification
- `npx tsc --noEmit`: clean.
- `npx vitest run src/components/home`: 343 passed, 0 failed.
- Headless browser on the branch's dev server: the national map and a drilled Alabama map both show "Spoke against" in red.
