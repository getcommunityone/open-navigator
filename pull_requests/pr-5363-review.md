---
pr: 5363
branch: fix/5347-story-card-readability-and-labels
title: "fix(web_app): improve StoryCard contrast and wrap category labels (#5347)"
author: John Bowyer
reviewed_at: 2026-12-25
reviewer: coordinator (read-only; static trace of CSS and tests, no suite run)
verdict: approve-with-nits
---

# PR Review: fix(web_app): improve StoryCard contrast and wrap category labels (#5347)

## Summary
The PR darkens the shade behind the words on story cards, lets the kicker (tag and category label) wrap instead of being cut off with an ellipsis, and makes the text layer stretch the full card height. It adds one new CSS-reading test file. I traced the CSS change against the existing tests that read `StoryCard.css` (`PlacePhotoHeader.test.tsx`, `town.test.tsx`) and none of their assertions breaks. Contrast clearly improves. Two gaps: the lead-card cropping concern in #5347 is neither changed nor noted, and the stronger shade hides most of the picture. Neither blocks the merge, so the verdict is approve-with-nits. I could not read the issue or CI here (`gh` isn't installed in this session), so those two rows are marked unchecked.

## Scope of Change
- Files changed: 2 (+45 / -4): `web_app/src/components/place/StoryCard.css`, `web_app/src/components/place/StoryCard.test.tsx` (new)
- Areas touched: web_app
- Commits:
  - `a12503d46 fix(web_app): improve StoryCard contrast and wrap category labels (#5347)`
- Range reviewed: `origin/main...HEAD` (merge base with `main` to `a12503d46`)

## CI Status
| Check | Status |
|---|---|
| Frontend Build | Not checked: `gh` is unavailable in this session. Confirm on the PR's Checks tab. |
| Documentation Build | Not checked (no docs changed) |
| Backend Tests | Not checked (no backend change) |
| API Types | Not checked (no API change) |
| PR conventions | Not checked: the PR body and issue #5347 could not be read, so the four-part issue and `Closes #5347` are unconfirmed |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean. The diff is CSS plus a test with no numbers shown to readers.
- Personal data / privacy / nonprofit neutrality: clean. No copy, data or pages changed.
- Destructive or bulky data changes: clean

## Strengths
- **Contrast.** The old shade fell to 0.36 alpha at the 80% stop. A bright picture there gave white text about 2.3 to 1, by my estimate. The new gradient never goes below 0.78 alpha. Over a pure white picture that still works out to about 9 to 1, comfortably above the 4.5 to 1 target in `story-pictures.md`.
- **Wrapping.** `.story-card__subject` loses `overflow: hidden`, `text-overflow: ellipsis` and `nowrap`, and gains `overflow-wrap: break-word`. `.story-card__kicker` gains `flex-wrap: wrap` and a `4px 9px` row/column gap. Category labels now wrap, and `min-width: 0` stays so a long unbroken word can't push the card wider.
- **Full-height text layer.** `align-items: stretch` on `.story-card`, plus `min-height: 100%` on `.story-card__text`, makes the shade cover the whole card when a long meeting name makes the card taller than 16:9 (`min-height: min-content` on the card). Before, the shade could stop short of the bottom.
- **Existing tests still hold** (traced by hand, not run):
  - `PlacePhotoHeader.test.tsx:84,86` match `.story-card--linked:hover .story-card__picture { transform: scale(1.03)` and `.story-card--linked:hover .story-card__scrim { opacity: 0.45`. Both rules are untouched.
  - `town.test.tsx:382` asserts `.story-card__subtitle` has no `nowrap`. That rule is untouched.
  - `town.test.tsx:396-400` checks `.story-card__credit` for `position: absolute`, `z-index: 2` and no `overflow`, and checks `/\.story-card__text \{[^}]*z-index: 1/`. The `z-index: 1` line is still first in the `.story-card__text` rule, and the credit rule is untouched.
- The new test checks the real alpha of every `rgba(10, 20, 30, …)` stop, so a later edit can't quietly lighten the shade.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **Lead-card cropping (#5347) is not addressed or noted.** The diff changes only the shared `.story-card` rules and adds nothing for the lead card in `TopStories` (`TownFrontPage.tsx:77`, the `leadNews` slot) or any size variant. I found no `lead` modifier in `StoryCard.tsx` or `StoryCard.css`. `.story-card` keeps `aspect-ratio: 16 / 9` and `overflow: hidden`, and `.story-card__title` keeps `-webkit-line-clamp: 2`. The picture is still `object-fit: cover` and `position: absolute`. If the lead card crops in a way the shared change doesn't cure, it is still open. Either say in the PR body that lead-card cropping is out of scope, with a link to a follow-up `action-item` issue (one issue, one PR, per `AGENTS.md`), or change the lead card here. I could not read #5347 to see exactly how it words the cropping complaint.
2. **The stronger shade hides most of the picture.** The text layer is now 78–84% opaque over the whole card (`height: 100%; min-height: 100%`). The comment above `.story-card__text` still reads "so the rest of the picture stays clear (#4384)", and the hover rule that fades the scrim to 0.45 no longer changes much. This is a trade between readability and picture. It is defensible, but the PR should say it chose that on purpose. A cheaper alternative is a gradient that stays dark behind the words and eases off toward the empty bottom. Plain-language comment fix: update the comment to match the new behaviour.

### 🔵 Nits / suggestions
1. `StoryCard.css` (comment above `.story-card__text`): it still says the 4.5 to 1 check covered "all 35 pictures". The alphas changed, so that measured claim is now stale. Re-run the measurement or reword it.
2. `StoryCard.test.tsx`: the test is a text match on the CSS file, like the existing tests, so it proves the rule is written down and not how it renders. A rendered check would be stronger (a Playwright screenshot of a card with a long category label). Not required here.
3. `StoryCard.test.tsx:28-37`: the test named "stretches full height" also asserts `.story-card { align-items: stretch }`. That is fine, but splitting it into its own `it` would make failures easier to read.
4. `.story-card__text` sets both `height: 100%` and `min-height: 100%`. The second adds little because `height: 100%` is there already and `align-items: stretch` now does the work. Keep only what is needed.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Unchecked | Branch name `fix/5347-story-card-readability-and-labels` follows `<type>/<issue>-<slug>`, but the slug is 38 chars of the allowed 40 (fine). The PR body and issue could not be read here: confirm `Closes #5347` and the four issue parts. |
| Conventional Commits | Pass | `fix(web_app): …`. The co-author trailer was not checked. |
| No fabricated data | Pass | Nothing shown to readers |
| New Python in `packages/` | N/A | |
| dbt / naming / keys / calendar years | N/A | |
| Scope label matches filter / match evidence | N/A | No filter or search change |
| Docs with the change | Pass (nit) | No behaviour contract changed. The stale "35 pictures" comment is in Nits. |
| Every map and chart has a title and legend | N/A | |
| Tests | Pass | New `StoryCard.test.tsx`. The old CSS would have failed the wrap and alpha assertions. |
| Tiles and headlines open our own pages | Pass | Link `::after` and `z-index` layering untouched |

## Test Coverage
- New: `StoryCard.test.tsx` has three tests. They cover no ellipsis or `nowrap` on the subject, `flex-wrap` on the kicker, and every shade alpha at or above 0.75 with `z-index: 1`, `min-height: 100%` and `align-items: stretch`.
- Existing tests that read `StoryCard.css` were traced by hand and still pass: `PlacePhotoHeader.test.tsx` (hover selectors) and `town.test.tsx` (credit rule, z-index, no `nowrap` on the subtitle).
- Not run locally, per the `AGENTS.md` rule against whole suites. Before merge, run `cd web_app && npm run test:changed`, or `npx vitest run src/components/place/StoryCard.test.tsx src/components/PlacePhotoHeader.test.tsx src/pages/town/town.test.tsx`, plus `npx tsc --noEmit`. GitHub's Frontend Build covers the rest.

## Verdict
**approve-with-nits.** The contrast and wrapping fixes are correct and the guarded hover, z-index and `nowrap` assertions in other tests are intact. Before merging, add one line to the PR body on lead-card cropping (out of scope with a follow-up issue, or fixed) and confirm Frontend Build is green and the PR conventions check passes. The shade-versus-picture trade and the nits can follow.
