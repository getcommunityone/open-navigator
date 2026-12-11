---
pr: 3214
branch: fix/3202-share-ramp
title: "fix(maps): shade by the share of recorded meetings on the topic, not the raw count (#3202)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator and a read-only reviewer subagent (Sonnet, general-purpose)
head_sha: d7fbf2b49
verdict: approve-with-nits
---

# PR Review: fix(maps): shade by the share of recorded meetings on the topic, not the raw count (#3202)

## Summary
The topic maps' meetings ramps change from raw meeting counts to the share of recorded meetings on the topic. This covers the no-side blue ramp and the no-sides view, on the home national map, on a drilled state, and on the story pages' county map. The share is topic meetings divided by recorded meetings, for the same governments matched by one name match, over every year we have.
- The floor is 20 recorded and 3 topic meetings. Below it an area stays plain, and its hover says why.
- The key is short ("Share of meetings on X: lower → higher").
- The measure, years, floor and the place's counts are in the ⓘ, still within #3194's four plain sentences.
- The API serves the denominator (`/states` `recorded_meetings`; `/places` `recorded_places` and `by_place[].recorded_meetings`), with fallbacks when `recorded_meeting_year` can't be read.

The reviewer found three Important issues, all fixed in d7fbf2b49:
- the ⓘ claimed a share when the map had fallen back to the count;
- the ⓘ printed a percentage for a below-floor place;
- maps without the reads had no ⓘ for the shading.

It also found that the key lacked a row for regions drawn plain with zero meetings, which is now fixed. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 14 (+667 / -68, excluding `api.types.ts` and review files)
- Areas touched: api, web_app, web_docs
- Commits:
  - 41e88e8fc fix(maps): shade the meetings ramp by the share of recorded meetings, not the raw count (#3202)
  - 04500175c merge origin/main (resolved `questionReads.ts` with #3194's four-sentence ⓘ)
  - d7fbf2b49 fix(maps): share ⓘ on every share map, no percentage below the floor, key row for every plain region (#3202)
- Range reviewed: `0f0980bd9..d7fbf2b49`

## CI Status
| Check | Status |
|---|---|
| CodeQL (actions, js-ts, python) | pass on the first push |
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | pending at review time; the merge loop waits for them |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean (grep of the diff for keys, passwords and DSNs: none).
- **Fabricated data:** clean. `SHARE_MIN_RECORDED` (20) and `SHARE_MIN_TOPIC` (3) are CLAUDE.md thresholds, not data. Every figure shown comes from `topic_meeting_year` or `recorded_meeting_year`. With no denominator, the map says it shows a count and never invents a share. Test stand-in rows stay in tests.
- **Personal data:** clean (counts per government only).
- **Destructive data changes:** clean (no dbt or warehouse change).

## Strengths
- Numerator and denominator come from one SQL pass with one name match, so they cover the same governments. AL checks:
  - every topic name has a recorded row;
  - recorded rows sum to the state total of 10,388;
  - no name has more topic meetings than recorded meetings.
- The new code paths are opt-in (`with_recorded=True` only from `/places`), so `topic_caption_facts` and other callers are unchanged.
- `/states` gives a denominator only when the counts come from `topic_meeting_year`, never to a fallback catalog's counts.
- Ranked steps keep one outlier from flattening the map. The hover keeps raw counts ("99 of 1,307 meetings we recorded were on jobs and workforce (7.6%)").

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
All three were found by the reviewer, verified in the code, and fixed in d7fbf2b49:
1. `questionReads.ts` `readsBasis` always said "shaded by the share" even when `shareOn` was false and the ramp was a count. It now takes `counted`, and `shareBasis` says it is a count.
2. `shapeMeasure.ts` `shareBasis` printed a percentage for a place below the floor. It now gives "(in Shelby County, 2 of 70, too few to compare)", with a test.
3. Share maps without the reads had no ⓘ. `HomeShapeMap` now shows "How the shading works ⓘ", and `StoryCountyMap` appends the sentence to its title ⓘ.

### 🔵 Nits / suggestions (Minor)
- The key's plain row was computed from shares, so regions with no meetings and no row were drawn plain with no key row. Now computed from the drawn colours (`countyPlainDrawn`, and `colorOf(b) === MEETINGS_NONE`). Fixed.
- `StoryStatesMap.tsx` `colorOf`: a state with topic meetings but no recorded row (`case 'unknown'`) is drawn plain under the label "Too few meetings to compare". No such state exists today, because every state has recorded rows. Left as is.
- `api/routes/topics.py` `shape_topic_places`: a topic government whose name has no recorded row would be missing from `recorded_places`, so its county would be plain. None exist in AL. Nationally, 7 names (111 meetings) across the jobs and data-centers topics have no recorded row. Left as is.
- `StoryStatesMap` outside reads mode still shades by raw count (grey `meetingColor` / `noSidesFill`). This is out of #3202's scope and filed as #3216 (action-item).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/3202-share-ramp`; Closes #3202; issue has all four parts; contract choice recorded on the issue; follow-up #3216 |
| Conventional Commits | Yes | co-author trailer on both commits |
| No fabricated data | Yes | scan above |
| New Python in `packages/` | n/a | API route only |
| dbt for transformations | Yes | division and floor in the UI on served counts; the API only sums served marts; no new mart needed |
| Naming | Yes | `state_code` and `state` unchanged |
| Keys | n/a | no new model |
| Calendar years | n/a | no year on the wire |
| Scope label matches filter | Yes | no new URL parameters |
| Docs | Yes | `map-colour-rule.md` (#3202 section, #3077 bullet), `trend-measures.md` |
| Telemetry and logging | Yes | existing spans; loguru warnings on fallbacks |
| Tests | Yes | vitest for the share, floor, steps, legend, hover, ⓘ and rollup; pytest for `recorded_places`, the fallback and the states' denominator |

## Test Coverage
- vitest across `components/home`, `components/stance`, `components/chart` and `hooks`: 823 passed, 0 failed.
- `npx tsc --noEmit`: clean.
- pytest:
  - `tests/test_api_topic_places.py`, `test_api_story_map_quotes.py`, `test_api_topic_readings.py` and `test_api_topic_yoy.py`: pass.
  - `test_warehouse_place_sums_never_exceed_the_state_totals` (live warehouse) fails identically on main. Tracked in #2926.
- ruff: no new rule types; the added `Optional` and `Dict` annotations match the file's existing style.
- gen:api regenerated.
- Visual check at 1280x800 with this branch's API (8014) and vite (5195), screenshots in `~/projects/on-3202-shots/`:
  - AL jobs: Madison, Lauderdale and Etowah are darkest; Jefferson and Mobile, where we record the most, are mid.
  - National jobs: CA is no longer the darkest by default.

## Verdict
approve-with-nits. The Important findings are fixed in d7fbf2b49. Merge once the required checks are green.
