---
pr: 3177
branch: fix/3176-one-meeting-count
title: "fix(home): the map's ⓘ names the card's meeting count, never a second total (#3176)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: frontend-specialist subagent (read-only, Sonnet) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(home): the map's ⓘ names the card's meeting count, never a second total (#3176)

## Summary
The home topic map's ⓘ printed `question-readings`' `meetings_found` (`topic_place_meeting` plus Pass 2 finds) next to
the card's count (`topic_meeting_year`), so all 7 Tier 1 topics showed two different meeting totals on `/?state=AL`
(data centers 107 against 95). The PR stops the ⓘ from printing that second total. It states the meetings read on their
own and names the map's own count for the same place (the drilled state's KPI, or the hovered county's). It adds one
plain line saying a meeting read need not be in that count, because a read SQL check shows the reads aren't a subset
(5 of 33 AL data-center reads are outside the 107). No API shape or dbt change. Verdict: approve with nits. It works,
it is tested, and the remaining notes are minor.

## Scope of Change
- Files changed: 6 (+94 / -25, excluding this review)
- Areas touched: web_app, web_docs, api (docstring only)
- Commits:
  - ed6e4ff2e fix(home): the map's ⓘ names the card's meeting count, never a second total (#3176)
  - 9bf518e4a docs(pr-3177): auto-write rubric review [skip review]
  - ef1a739ad fix(home): drop the reads line from the ⓘ when nothing is read yet (#3176)
  - d506052c2 merge of the bot's review commit
- Range reviewed: `a390e0446..d506052c2`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | pass (first head) |
| Frontend Build | pending on the new head at writing |
| Documentation Build | pending on the new head at writing |
| Backend Tests | pending on the new head at writing |
| API Types | pending on the new head at writing; no Pydantic field or description changed, so `api.types.ts` needs no regen |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Every number the ⓘ prints comes from an API response (`meetings_read`, the
  `/topics/{id}/states` count, the `/places` county roll-up). The figures in the tests and the doc are live AL values,
  checked on the local API and by read-only SQL on 5433.
- Personal data: clean (counts only).
- Destructive or bulky data changes: clean (no dbt, no warehouse writes).

## Strengths
- It picks the one source the card, map KPI, county hover and shading already share (`topic_meeting_year`), so the fix
  is in the one surface that disagreed.
- It refuses "read R of N" after checking the overlap in SQL, in line with AGENTS.md "Prove every claim".
- The decision and the per-topic evidence are written in the issue and in `map-colour-rule.md`. The out-of-scope mart
  mismatch is filed as #3178.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/home/questionReads.ts` (`readsStance`) still sets `StateStance.meetings = a.meetings_found` for
  the national map. I traced it: `HomeShapeMap` passes `meetings: meetings.get(code)` from `byState` into `stateLean`, and
  `StoryStatesMap` reads `meetingsBy` from `byState`. So the value is never printed or used for shading. It is left as
  it is. If a later change reads `stance.meetings`, it should use the map count.
- The ⓘ's "the ones whose transcripts name it" is shorthand. For data centers, the count also leaves out meetings
  `data_center_meeting_lean` marks `excluded_no_item`. The full source is in `map-colour-rule.md`, which is enough for an
  ⓘ line.
- Fixed in ef1a739ad, from the reviewer: with 0 meetings read, the "Not every meeting read is among them" line was empty
  of meaning. It is now dropped when nothing is read, with a test.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `fix/3176-one-meeting-count`; `Closes #3176`; the issue has all four parts; follow-up #3178 filed |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | yes | scan clean |
| New Python in `packages/` | n/a | no new Python |
| dbt for transformations | n/a | no SQL logic added |
| Naming | n/a | |
| Keys | n/a | no model change |
| Calendar years | n/a | |
| Scope label matches filter | yes | the ⓘ's place and count follow the drilled state or hovered county |
| Match evidence on filtered tiles | n/a | |
| Docs | yes | `web_docs/docs/development/map-colour-rule.md`, new #3176 section; MDX compiles |
| Telemetry and logging | n/a | |
| Tests | yes | new `questionReads.test.ts` cases fail on the old wording (they assert no 95, no "found on it", no "33 of 107") |
| Shared libraries | n/a | no `packages/` change |

## Test Coverage
- Run locally: `npx tsc --noEmit` clean. `vitest run src/components/home src/hooks`: 295 passed. Re-run of
  `questionReads.test.ts` after the fix: 15 passed. `pytest tests/test_api_topic_question_readings.py`: 9 passed.
  `ruff check` and `ruff format --check` are clean on the touched API file.
- Not covered by a unit test: the `HomeShapeMap` wiring of `mapMeetings`, which uses the same `meetings.get(mapState)`
  and `countyKpiCount(...)` calls as the map KPI. The reviewer traced that by reading the code.

## Verdict
approve-with-nits. Nothing blocks a merge once the required checks are green on the head commit.
