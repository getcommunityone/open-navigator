---
pr: 4797
branch: feat/4788-ai-picture-credit
title: "feat(web_app): credit AI story pictures in the corner, CC0, with a link to how they are made"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: frontend-specialist subagent (Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: feat(web_app): credit AI story pictures in the corner, CC0, with a link to how they are made

## Summary
Each Top stories card now carries its picture's credit in the bottom-right corner, written like a town photo's Wikimedia
credit: "AI illustration, CC0, via Google Gemini". The links go to the docs section on how the pictures are made and to
the CC0 1.0 deed. The grey line under the cards is gone, and the tile pages keep one line in the same form. The credit sits
in the space below the card's words, and in a layer above the card's own link, so its links work. One review finding was
fixed on the branch: `overflow: hidden` clipped the links' focus ring. Nothing is blocking: approve-with-nits.

## Scope of Change
- Files changed: 6 (+~120 / -11, excluding this review)
- Areas touched: web_app, web_docs
- Commits:
  - 8b4f7fede feat(web_app): credit AI story pictures in the corner, CC0, with a link to how they are made (#4788)
  - dffbb6c41 docs(pr-4797): auto-write rubric review [skip review]
  - 4bc3cb6d6 fix(web_app): keep the picture credit's focus ring visible, test its layer (#4788)
- Range reviewed: `270af997c..4bc3cb6d6`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass (on 8b4f7fe) |
| Trusted author | pass |
| Frontend Build, Documentation Build, API Types | running on the latest commit when this was written |
| Backend Tests | skipped (no Python changed) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The credit names the model and licence, and every figure on the card still comes from the record.
- Personal data: clean.
- Nonprofit and neutral: clean. The credit and docs use neutral wording.
- Destructive or bulky data: clean. No data or binary files changed.

## Strengths
- It follows `PlacePhotoCredit`'s pattern (what, licence, source; links open in a new tab), so the two credits read alike.
- The licence choice is explained in the docs with its sources: CC0, because CC BY needs a copyright to attach to.
- Measured at card widths of 315, 358, 544 and 1104 px with real pictures: the credit sits 5 to 9 px below the meta line, on
  one line, and a click on it lands on its own link.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `StoryCard.css` `.story-card__credit`: `overflow: hidden` clipped the links' `:focus-visible` outline. **Fixed in
  4bc3cb6d6**: overflow and ellipsis removed, 2px padding added, and a test in `town.test.tsx` checks the layer and that
  nothing clips the rule.
- The credit's contrast wasn't measured with a tool. It is 80% white with a text shadow on the words' own shade
  (0.6 to 0.74 navy), the same as the town banner credit. In screenshots it reads clearly on four pictures.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #4788 with the four parts, Story CORE-4.2, Jira SCRUM-2842; branch `feat/4788-…`; `Closes #4788` |
| Conventional Commits | ✅ | Co-author trailer on agent commits |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | `story-pictures.md` updated in the same PR, with the section the credit links to |
| Tests | ✅ | New test fails on main (the credit is missing there) |

## Test Coverage
- `npx vitest run src/pages/town/town.test.tsx`: 48 passed. `src/components/PictureTile.test.tsx` passed on the first commit.
- `npx tsc --noEmit`: clean on the first commit.
- Not run locally: `npm run build` and the docs build (CI runs them). The town page wasn't opened, because the local API
  wasn't answering; the card CSS was checked on a test page with the card's markup.

## Verdict
approve-with-nits. Merge when Frontend Build, Documentation Build and API Types are green.
