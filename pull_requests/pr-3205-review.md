---
pr: 3205
branch: feat/3195-compare-layers
title: "feat(home): Compare menu back on the home topic maps: public comments, official votes, officials vs. public, survey (#3195)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: claude (agent /pr-review, read-only subagent + verification)
head_sha: 04982f2ffad4f2a14d6a3b6f578fb24cbd8a4f50
verdict: approve-with-nits
---

# PR Review: Compare menu back on the home topic maps (#3195)

## Summary

Closes #3195. In reads mode the home topic maps (national squares and the drilled state) get a Compare menu beside the
Question menu, `?compare=public|votes|divergence|survey`, one layer at a time, from the checked Claude reads only.
Votes are coloured by outcome (passed / failed), never by side; Officials vs. public compares what officials and the
public said in the same meeting on the question shown; Survey is reachable from the home map. The API's
`question-readings` gains vote and divergence counts and per-area evidence; no new mart.

## Scope of Change

- api: `api/routes/topic_question_readings.py` (three new SQL legs over served `meeting_reading_vote` /
  `meeting_reading_side`, new response fields); `tests/test_api_topic_question_readings.py`.
- web_app: `compareLayers.ts` (pure rules), `ReadsLayerMenu.tsx`, `VoteCard.tsx`, `useQuestionReads.tsx`,
  `HomeShapeMap.tsx`, `StoryStatesMap.tsx`, `topicMapProps.tsx`, `SidesKpiRow.tsx`, `questionReads.ts`,
  regenerated `api.types.ts`; tests for each.
- web_docs: `map-colour-rule.md` section "Compare layers on the home topic maps (#3195)".

## CI Status

On the first push: Frontend Build, Documentation Build, API Types, PR conventions, CodeQL green; Backend Tests pending.
Re-checked on `04982f2ffad4` by the merge loop.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (no keys or DSNs added; `.env` is git-ignored and not staged).
- Fabricated data: clean. Every count and colour traces to `meeting_reading_vote` / `meeting_reading_side` /
  `topic_place_reading`; areas with nothing are a plain base, options with nothing are disabled with plain words;
  test fixtures stay in tests.
- Personal data: officials' movers served only as a heard name (bare `S4`/`Speaker 4` labels dropped); quotes use
  `quote_served` and `speaker_display` (name-filtered in dbt), as the existing quotes do. No resident data added.
- Destructive data changes: none (no dbt, no DDL; read-only SQL).

## Strengths

- Votes are never presented as a side; the ⓘ says why ("Passed is not a side"), backed by the data (1 of 30
  data-center items tied to a question, and that link not served).
- The vote query uses the same read-meeting filter as the mart, so `votes_passed` (11 in AL) matches the evidence.
- One pure module carries the rules, words, key and KPI row per layer, with 17 unit tests incl. empty states.
- #2630 respected: the drilled numbers card keeps its rows under Survey too.

## Findings

Verified findings from the read-only review, and what was done:

- 🟡 Divergence quotes joined `meeting_reading_side` without `prompt_version` → fixed (joined on it; sides
  grouped by it too). Today every video has one prompt version (271 of 271), so no served output changed.
- 🟡 The key could name a colour drawn only on an area the map can't place → fixed (`drawn` counts only areas
  in `baseIds`), with a test.
- 🟢 The county line claimed a total of votes put off while the list is capped at 10 → reworded.
- 🟢 `_VOTES_SQL` listed votes for topics with no questions, which the mart doesn't count (#3167) → filtered.
- 🟢 The drilled layer waited for the places query before painting (seen in the traffic-safety screenshot) → it now
  paints from the reads alone.
- 🟢 Open (nit): the Survey branch in `HomeShapeMap` builds its own numbers-card `<aside>`; small duplication.
- 🟢 Open (nit): no Postgres-backed test of the new SQL (the suite mocks the pool, as the existing tests do); verified
  by hand against the local warehouse (counts in the PR body).

## Verification

- `pytest tests/test_api_topic_question_readings.py`: 11 passed.
- vitest home/hooks/stance: 808 passed before review fixes; touched files re-run after (compareLayers 17,
  ReadsLayerMenu 1, topicMapProps 10, questionReads/SidesKpiRow) all pass. `tsc --noEmit` clean.
- Branch API on :8012 against localhost:5433: AL data centers votes 11 passed / 0 failed in 8 counties, divergence
  0 against / 1 same / 2 both (Jefferson); AL traffic safety divergence 1 against / 2 same / 3 both.
- Screenshots (1280x800): `/home/developer/projects/open-navigator/data/cache/screenshots/3195/`.

## Verdict

approve-with-nits: no blocking findings; the open items are nits.
