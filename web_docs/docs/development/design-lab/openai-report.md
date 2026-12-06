---
title: Design lab report, openai (GPT 6.2 Sol)
description: Report for the openai entry in the CommunityOne homepage design lab: three concepts, checks run, scores, screenshots, recommendation and what was not done (#2115, refs #2034).
---

# Design lab report: openai (GPT 6.2 Sol)

Issue: [#2115](https://github.com/getcommunityone/open-navigator/issues/2115), part of
[#2034](https://github.com/getcommunityone/open-navigator/issues/2034). Branch `feat/2115-design-lab-openai`.
Design system: [openai design system](./openai-design-system.md). Scores: `web_app/public/design-lab/openai/scores.json`.

**Status: the work is built and checked, but the independent review loop was not run.** No concept has scores from
an independent reviewer, so none meets the bar of 9 or higher on every axis. Treat the recommendation below as
the author's first read, not a validated result.

## Model and time

| Item | Value |
| --- | --- |
| Model requested | GPT 6.2 Sol |
| Model reported by the tool | `Auto` (Cursor agent). The underlying model is not verified. |
| Started | 2026-12-06 12:50 (UTC-6) |
| Finished | 2026-12-06 about 16:58 (UTC-6), session closed at the owner's request |
| Wall-clock minutes | about 247 |
| Tokens or cost | Not shown by the tool. Recorded as null. |

## Concepts

| Concept | Route | What it is |
| --- | --- | --- |
| A. Search first | `/design-lab/openai/search` | A centred question composer, then an answer list for four topics with numbered citations and a sticky Sources list. Meetings, place facts and Take part follow. |
| B. Map first | `/design-lab/openai/map` | Two views. "What's being decided" has topic pills, the reused production stance map, and town or state cards. "Facts about my place" has the Census place explorer. |
| C. Story first | `/design-lab/openai/stories` | A lead article for the topic with the most records in scope, beside its stance map, then three more stories, place facts, meetings and Take part. |

The lab's shared URL state is `?state=AL&city=Tuscaloosa`. Scope is carried in the URL, and the scope chip offers one
click each for "All of Alabama" and "National". Wider sections say so ("Counted for all of Alabama"). A city with fewer
than 3 records widens to its state, with a note.

## Checks

| Check | Result | Notes |
| --- | --- | --- |
| `tsc --noEmit` (web_app) | pass | First run had 10 errors (`Array.prototype.at` not in the lib, and `StoryKey` missing four topics). Fixed. |
| eslint on `src/pages/design-lab/openai` | pass, 0 warnings | First run had 5 warnings (fast refresh exports, exhaustive-deps). Moved shared helpers to `figures.ts`. |
| `vite build` (production bundle) | pass | Built from the uncommitted local config into `/tmp`, not into the repo. |
| axe-core, WCAG 2.2 A and AA tags, 1440 and 390 | 0 violations on 5 views × 2 widths | First run: 1 serious violation per view (`label-content-name-mismatch`, header logo link). Fixed. |

`@axe-core/playwright` is not installed in this repo, so the scan injects `axe-core` directly into the page. It is the
same engine, with the same WCAG 2.2 AA tags.

## Round log

| Round | Reviewer | Scores | Main findings | Changes |
| --- | --- | --- | --- | --- |
| 0 | Author self-check only. No independent reviewer has scored these shots. | Not scored | Phone overflow on the map view (sections 1,816 px wide). Shots taken with a 2 s wait captured skeletons or "Loading…" while the proxied API answered. Header logo link name mismatch (axe). | Overflow fixed (`min-width: 0`). All 27 shots re-taken with a 25 s settle. Logo `aria-label` removed. |
| 1 to 12 | Not run | Not run | Not run | Not run |

No score table exists to report, because no reviewer has scored any concept.

## Screenshots

Each concept at 1440, 768 and 390 px, with a scoped version (`?state=AL&city=Tuscaloosa`). The map view also has
three place-explorer levels.

- Search: [1440](/design-lab/openai/shots/search-1440.png), [768](/design-lab/openai/shots/search-768.png),
  [390](/design-lab/openai/shots/search-390.png), scoped at [1440](/design-lab/openai/shots/search-scoped-1440.png),
  [768](/design-lab/openai/shots/search-scoped-768.png), [390](/design-lab/openai/shots/search-scoped-390.png)
- Map: [1440](/design-lab/openai/shots/map-1440.png), [768](/design-lab/openai/shots/map-768.png),
  [390](/design-lab/openai/shots/map-390.png), scoped at [1440](/design-lab/openai/shots/map-scoped-1440.png),
  [768](/design-lab/openai/shots/map-scoped-768.png), [390](/design-lab/openai/shots/map-scoped-390.png)
- Map, place explorer (nation, Alabama, Tuscaloosa at 1440): [nation](/design-lab/openai/shots/map-explorer-nation-1440.png),
  [Alabama](/design-lab/openai/shots/map-explorer-state-1440.png),
  [Tuscaloosa](/design-lab/openai/shots/map-explorer-city-1440.png)
- Stories: [1440](/design-lab/openai/shots/stories-1440.png), [768](/design-lab/openai/shots/stories-768.png),
  [390](/design-lab/openai/shots/stories-390.png), scoped at [1440](/design-lab/openai/shots/stories-scoped-1440.png),
  [768](/design-lab/openai/shots/stories-scoped-768.png), [390](/design-lab/openai/shots/stories-scoped-390.png)

The phone shots are long (6,000 to 7,000 px) because every section stacks. That is the intended layout, but it is
also a weakness (see below).

## Recommendation

**Tentative: Search first.** The author's first read is that it gives the clearest answer hierarchy. Its four topics
each show a count in its own scope, a verbatim quote with matches highlighted, and a source. It also depends least on
the slow stance-map and explorer calls, so it is the most likely to render quickly on a phone. This is a judgement,
not a measured result. Map first has the richer interaction and the stance map, and it is the most likely to be
chosen once it has been reviewed.

## Known weaknesses

- **Slow cold loads.** Map and Story pages make many proxied API calls at once. On a cold dev server several timed
  out; the shots needed a 25 s settle. A user on a slow connection would see skeletons for a while.
- **Long phone pages.** Each concept stacks every section, so phone pages run 6,000 to 7,000 px. The topic pills
  scroll sideways by design, but the page as a whole has no shortcut to the section a visitor came for beyond the menu.
- **Upcoming meetings have no map.** The calendar data has no coordinates, so the list is text only, with a note.
  Tracked as the follow-up in #2046.
- **Sparse Census history for cities.** City figures exist only for 2009 to 2012 and 2022. The place facts show the
  closest year with a note, but the trend is thin.
- **Taxes and healthcare have no stance map.** On the map concept these show the decision records instead, with an
  honest note. This is a real gap for those two topics.
- **Not yet reviewed.** No independent reviewer has checked the visual hierarchy, the copy or the trust signals.

## Not done, and why

- **Independent reviewer rounds (steps 5.2 to 5.3).** Not run. The session was closed at the owner's request before
  the review loop, so there are no scores of 9 or higher on record.
- **Scores in `scores.json`.** `final` is null for every axis. Recording invented scores would break the comparison.
- **Token and cost figures.** The tool does not show them, so they are null.
- **Model verification.** The tool reports `Auto`, not GPT 6.2 Sol. The model is recorded as requested, and the
  mismatch is flagged in `scores.json`.
- **Issue body.** The issue exists and is open. Its four-part body was not re-checked in this session.
- **`@axe-core/playwright`.** Not installed. The scan used `axe-core` directly.
- **Pull request and merge.** Not opened and not merged, as the brief asks.
- **Production homepage, backend, database, dbt, `tailwind.config.js`.** Not changed.
