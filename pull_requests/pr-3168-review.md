---
pr: 3168
issue: 2175
branch: fix/2175-scope-label-canonical-city
title: "fix(stories): the topic story's scope label uses the API's canonical scope.city"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(stories): the topic story's scope label uses the API's canonical scope.city

## Summary

At city scope the topic story's scope label (and the Data Center story's, through `StoryScreenView`) now names the
timeline response's canonical `scope.city` (#1354) once it arrives, the city as typed before that, and stays as typed
for an unknown city (the API echoes it). The rule is the pure `canonicalScopeCity`; `useScopeCityLabel` reads the same
`topic-timeline` query key the Meetings screen's `TimelineChart` uses, so at city scope it adds no request and at state
or national scope it is disabled. Queries and the URL keep the city asked (`StoryScope.city`); only the label reads
`StoryScope.cityLabel`.

## Rubric

| Rule | Status |
|---|---|
| Issue first, branch and PR name it (`Closes #2175`) | Pass |
| Scope label matches the active filter (web_app/CLAUDE.md) | Pass: label and data now name the same government |
| No fabricated data | Pass: no name is invented; before the response and on a mismatch the typed city stays |
| Docs with the change | Pass: `story-charts-timeline-dumbbell.md` |
| Tests | Pass: `scopeCityLabel.test.ts` (7), whole vitest 2378 passed, `tsc` clean |
| Privacy, secrets, destructive changes | None touched |

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nits / suggestions (Minor)

1. Captions from `storyCaption` (`pickCaption`, `captionSubhead`) still word the city from `scope.city`, so a headline
   can say "tuscaloosa" while the label says "Tuscaloosa". Out of this issue's scope (the scope label). Worth a
   follow-up so every place phrase reads `cityLabel`.
2. The Data Center story's other place strings that read `scope.city` directly (share label, `stanceContinuum`) keep
   the typed casing. Same follow-up.
3. No component test renders the page, and no browser check was made against the live API. The label choice is
   covered by the pure test.

## Verdict

**approve-with-nits**

## Coordinator review (overnight loop, 2026-12-11 03:5x CST)

Took over after 60+ idle minutes. CI required checks were green on the previous head; bot verdict approve-with-nits, no blocking findings. Read the diff: the label-only canonicalScopeCity keeps queries on the city asked, falls back to the typed city until the timeline answers, and ignores a response for another state or level; tests cover each branch. Nit: DataStory passes its storyId as the timeline topic, which is fine while story ids match topic slugs.

Coordinator verdict: approve-with-nits.
