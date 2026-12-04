---
pr: 1688
branch: fix/1674-stance-colours-only-for-stance
title: "fix(stories): a stance colour means only a stance"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): a stance colour means only a stance

## Summary

The PR stops the story charts from reusing the map's stance colours. Group colours no longer hold teal, red or plum;
a chart group takes its entity's colour before a rank colour; site status has one palette and one set of words; tone
charts draw against in the map's red; three maps share one key. It works: the tests pass and every legend on
`/stories/data-centers` was read from a browser and agrees. Two of the issue's seven checks are not fully met and the
PR says so. Nothing blocks the merge.

## Scope of Change

- Files changed: 22 (+316 / -95 before the review fixes), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - ad0795e3 fix(stories): a stance colour means only a stance
  - a follow-up commit with the review fixes below (a blocked action is red; the design page's status)
- Range reviewed: merge base with `main`..ad0795e3

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 136 files and 1,155 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files 0 errors. `e2e/chart-legends.check.mjs` was not run (it needs the local API).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The change is colours, labels and a helper; no number is added.
- Personal data, privacy and data ethics: clean. No person, quote or name is touched.
- Destructive or bulky data changes: clean.

## Strengths

- One place resolves a group's colour (`web_app/src/utils/groupColor.ts`): stance, site status, the group's own
  colour, then rank. The next entity palette is added there.
- `FitDisplayStanceColours.test.tsx` renders the real waffle and reads each group's fill, so it fails if rank
  colouring comes back.
- The legend and its marks agree where one is set in TypeScript and the other in CSS (`.stance-dot--*`,
  `TONE_COLOR` and `.sc-tone-*`). Every use of the new `--no-side` property has a literal fallback.
- No import cycle through `groupColor.ts`. No test or `e2e/` check still holds an old string or an old colour.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **`web_app/src/utils/topicPolicy.ts:149`, fixed on the branch.** `ACTION_FILL.blocked` ("Voted to stop or limit
   it") was still amber while the same PR made a bill's oppose side and a denied item red. Verified by reading the
   file. Fix made: `blocked` is `var(--magenta)`, with a test written first that pins it to the denied colour.
2. **`web_app/src/utils/screenBoxes.ts:235`, left as is.** The reader's answer chart gave its second option the old
   index 3 (red) and now gets ochre. The options are per story (Yes, No, Pause for now), so they are the reader's
   answer and not a speaker's stance. The PR body says so. Worth the owner's eye.
3. **`web_app/src/utils/stanceColourRule.test.ts:56-66`.** The test "draws the speakers chart stances" asserts only
   the helper and the tone, and renders nothing. `FitDisplayStanceColours.test.tsx` is the real guard. Harmless.
4. **Amber means two things in different charts:** "Under construction" (site status) and a moratorium (tone
   charts). They never share a chart. Not tested.
5. **`OutcomesChain.tsx:87` and `NonprofitsPanel.tsx:154`** still colour by rank, each in its own order, though a
   comment says their swatches match. Pre-existing; not a stance colour.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1674-stance-colours-only-for-stance`; `Closes #1674`; the issue has the four parts; the follow-up is #1687 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | `guides/data-stories.md` updated; the design page's rule 1 says it is built and what is open |
| Tests | Yes | A test per behaviour; the later ones were written first and seen to fail |
| Scope label, match evidence | n/a | No filter or tile changes |
| Python, dbt, naming, keys, years, telemetry | n/a | Frontend and docs only |

**Issue #1674 "Done when":**

- Met: stance charts use the map's colours; other charts avoid them; one status has one colour and one word; the pink
  entry says what it is; a unit test fails on a stance colour in a non-stance palette; the design page records the rule.
- Not met, and stated in the PR: "used only for a stance on every screen" (single-series teal marks remain, #1687);
  "the home map and the Overview map show the same key" (the Overview map doesn't fetch the readings, so it has no
  pink entry).

## Test Coverage

Unit tests cover the palette rule, the stance helper, the question tint, the resolution order, the status behind a
bracketed note, a group's own colour, the seven concerns, the tone colours and the blocked action. One rendered test
covers the waffle. Not covered: the three maps' keys in a browser (`e2e/chart-legends.check.mjs` wasn't run), phone
layouts, and the other topic stories.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit. #1674 closes with two checks open,
both tracked: #1687 and the Overview map's missing entry.
