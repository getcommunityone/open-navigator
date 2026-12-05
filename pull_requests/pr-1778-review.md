---
pr: 1778
branch: fix/1777-track-label-outline
title: "fix(stories): the milestone track's row labels are drawn with no outline"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): the milestone track's row labels are drawn with no outline

## Summary

The PR closes #1777. The owner found the milestone track's row labels ("Approved · 17") hard to read. One class name,
`sc-track`, styled another chart's thin line and was also on the track's whole `<svg>`, so its text inherited a pale 2px
outline. The rule now applies to the line only. The reviewer found nothing blocking and nothing important. It found two
small things: the fix also changes the track's squares, which the issue said would not change, and the new test's guard
was narrow. The first is recorded; the second is fixed.

## Scope of Change

- Files changed: 4 (+112 / -1) when reviewed; the test is widened in review; plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges and the bot's review file): the change, a design page row (taken out again when `main` was
  merged in), the review's fix to the test
- Range reviewed by the subagent: `origin/main`..b72372f1. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit's code: `npx vitest run src/components/stance/storyChartsCss.test.ts` 2 tests pass; with the
rule changed by hand to `svg.sc-track` both fail (the stylesheet was restored). `npx eslint` on the test file clean.

`e2e/track-labels.check.mjs`, Chromium, by hand, December 4, 2026, reading the live API:

| | main (`bac0f770`) | this branch |
|---|---|---|
| Result | 6 checked, 2 failed | 6 checked, 0 failed |
| A row label's stroke, Alabama and the country | `rgb(197, 202, 206)` at 2px | none |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. A style rule; no figure or wording changes.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- Nothing else relied on the inherited stroke: the only other use of the class is the dumbbell rows' `<line>`, which the
  new selector still matches; the track's lane lines set their stroke themselves; focus rings use an outline.
- The entrance rule that uses the class on the `<svg>` is untouched.
- The browser check fails when no label is drawn, so it cannot pass on nothing, and it checks a state and the country.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nits / suggestions (Minor)

1. **The track's squares change too, and the issue said they would not.** Each milestone square and its transparent hit
   area inherited the same stroke: a square was drawn 2px larger with a pale edge, and a faint 16 x 20 box stood around
   it that no key explained. Both are gone. It is the same fault and an improvement, looked at in before and after
   close-ups, and a dated comment on the issue records it. The hit area's size is unchanged.
2. **The test's guard was narrow.** It caught a stroke on the bare class only; `svg.sc-track` or `.sc-svg.sc-track`
   would have passed, and a harmless longer selector for the line would have failed. **Fixed:** the test now looks at
   what each selector lands on, allows any selector that ends on the `<line>`, and fails for a stroke on the class
   anywhere else. Checked by breaking the rule on purpose.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1777-track-label-outline`; `Closes #1777`; a dated comment on the issue records the squares |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | n/a | No label or filter changes |
| Docs | Yes | No guide describes the outline, which was never intended; the design page's row goes in with the other December 4 fixes, in one docs change, so the open pull requests don't each edit the same line |
| Tests | Yes | The stylesheet test was written first and watched failing; a browser check that fails on main, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | A style rule |

**Issue #1777 "Done when":** the row labels have no outline on every story that draws the track (met: one stylesheet,
checked for a state and the country); the dumbbell rows' line keeps its stroke (met: the selector still matches it; not
checked in a browser, the line is drawn only on a phone); a browser check fails on main (met); nothing else in the
track changes (not met as written: the squares lose the same stray outline, see nit 1).

## Test Coverage

Unit: the stylesheet's rules for the class. Browser, by hand: the labels' computed stroke and contrast, Chromium. Not
covered: Firefox and WebKit (a computed style); the dumbbell line in a browser; a phone, where the track is a list.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
