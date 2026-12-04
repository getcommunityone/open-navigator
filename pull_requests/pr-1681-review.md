---
pr: 1681
branch: docs/1679-site-usability-refactor-design
title: "docs(web_docs): design for the home page and data story usability refactor"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: docs(web_docs): design for the home page and data story usability refactor

## Summary

The PR adds one design page that records the owner's December 3, 2026 usability review (#1673), a rule for each of its
five items (#1674 to #1678), what stays, the reasons and the order of work. The first commit had one Important
problem: rule 5 switched off two behaviours the owner had asked for earlier and didn't say so. The second commit fixes
it. The page now keeps the timeline's animation (it starts on Play) and leaves the home map's hover video alone.
Nothing blocks the merge. One nit remains.

## Scope of Change

- Files changed: 1 (+189 / -0), plus this review file
- Areas touched: web_docs
- Commits:
  - f56891f8 docs(web_docs): design for the home page and data story usability refactor
  - 32f4cac0 docs(web_docs): keep the timeline animation and the hover video; the timeline plays on request
  - 5b36af1f docs(pr-1681): auto-write rubric review (the CI bot's file, replaced by this one)
- Range reviewed: `00ec0887..32f4cac0`

## CI Status

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pass on f56891f8; re-runs on the head commit |
| Frontend Build (TypeScript + Vite) | pass on f56891f8 |
| PR conventions (linked issue) | pass |
| Backend Tests (Python) | pending when this was written |
| API Types (OpenAPI -> TypeScript) | pending when this was written |

Local: `cd web_docs && npm run build` on f56891f8 ended with `[SUCCESS] Generated static files in "build"` (exit 0).
It was not re-run locally on 32f4cac0, which adds one relative link (`../guides/data-stories.md`, a file that exists);
the CI docs build on the head commit covers it.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The page is documentation. Its figures (2,298 site dots, 29 counted
  speakers, 341 and 179 meetings, 71 Texas meetings) were read from the live site on December 3, 2026, and the item
  issues hold the evidence.
- Personal data, privacy and data ethics: clean. No person is named. The page keeps resident names as "First L.".
- Destructive or bulky data changes: clean.

## Strengths

- Meets every "Done when" line of #1679: frontmatter, the owner's approval and three decisions, links to #1673 to
  #1678, and the earlier layout decisions kept under "What stays".
- The code it names exists where it says: `BOX_COLORS` (`web_app/src/components/home/storyColors.ts`), `GROUP_COLORS`
  (`web_app/src/utils/houseTheme.ts`), `QuoteCard` (`web_app/src/components/stance/QuoteCard.tsx`),
  `web_app/e2e/story-nav.check.mjs`. The 15 screen names match `web_app/src/utils/dataStory.ts`.
- A "Not yet verified" section says what the walk-through didn't cover.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **Rule 5 reversed two earlier requests without saying so. Fixed in 32f4cac0.**
   `web_docs/docs/development/site-usability-refactor-design.md`, rule 5 and "What stays".
   - The first commit said "Nothing plays until the reader asks" and "A video starts on a click".
   - Verified: #1348 (owner, 2026-11-27) asks for the sites "ideally animated over time", and its Done-when says "a
     year slider with autoplay". `web_docs/docs/guides/data-stories.md` line 472 documents "The years play once when
     the screen comes on view".
   - Verified: the same guide (lines 36 to 43) documents the home map's hover card and muted video as designed
     (#1357, #1360), and `web_app/e2e/map-taps.check.mjs` checks it. The card's "Click Texas to open its story"
     control is a real link (`web_app/src/components/home/StoryStatesMap.tsx` line 508), so the first commit's "a
     card's main button does the action itself" described a problem that doesn't exist.
   - Fix made: the animation stays and starts on Play, citing #1348; the hover video is listed under "What stays";
     the two lines about video and the card button are removed; a dated correction is on #1678.

### 🔵 Nits / suggestions (Minor)

1. `site-usability-refactor-design.md` line 4: the description says "the five rules". Rule 4 covers three things (the
   hero's measure, the story's chapters, the home page). Accurate enough; could say "the rules".

Two other Minor points from the reviewer were fixed in 32f4cac0: the chapter table now says it reorders the screens
and gives today's order, and the page says the order applies to the data center story.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/1679-site-usability-refactor-design`; body says `Closes #1679`; #1679 has the four parts |
| Conventional Commits | Yes | Both commits `docs(web_docs): ...` with the co-author trailer |
| No fabricated data | Yes | Docs only; figures observed on the live site |
| Docs | Yes | Under `web_docs/docs/development/`, kebab-case, frontmatter |
| Tests | n/a | No behaviour change |
| Other rules (Python, dbt, naming, keys, years, scope label, match evidence, telemetry) | n/a | No code |

## Test Coverage

No code changes, so no tests. The docs build passed locally on the first commit and in CI. The page lists the tests
each of the five fixes will bring.

## Verdict

approve-with-nits. The Important finding is fixed on the branch. Merge when the required checks are green on the head
commit.
