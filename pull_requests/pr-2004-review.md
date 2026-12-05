---
pr: 2004
branch: fix/1449-topic-map-yoy-counts
title: "fix(topics): count /states and /places from topic_meeting_year to match /yoy"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(topics): count /states and /places from topic_meeting_year to match /yoy

## Summary
Updates `GET /api/topics/{id}/states`, `GET /api/topics/{id}/state-map`, and `GET /api/topics/{id}/places` to count meetings from `topic_meeting_year` (the same sources and dating as `/api/topics/yoy`), matching `/places` governments against `public.jurisdictions` and overlaying AI readings from `topic_place_meeting`. All three blocking findings from the initial rubric review were fixed and verified on the live local warehouse: `_fetch_topic_places` now falls back when `topic_meeting_year` returns `total == 0` (restoring 12 curated story county maps), `_TOPIC_PLACES_YOY_SQL` prefers existing `topic_place_meeting` IDs then strictly ranks `city > town > municipality > school_district` + `population DESC` while excluding `jurisdiction_type = 'state'`, and replacing the `OR` join with an equality hash join on precomputed `norm_name` cut latency from 9–12s to 14–43ms. Dated contract clarification added to #1449 and follow-up for undated lean/place dating filed as #2005. Verdict: `approve`.

## Scope of Change
- Files changed: 3 (+395 / -78, excluding this review file)
- Areas touched: api / tests / web_docs
- Commits:
  - `c32fdf6d` fix(topics): count /states and /places from topic_meeting_year to match /yoy
  - `7386b3ca` docs(pr-2004): auto-write rubric review [skip review]
  - follow-up commit fixing `yoy == 0` fallback, `city > town` + `topic_place_meeting` tie-breaking, hash-join `norm_name` optimization, state-name filtering, expanded tests, docs alignment, and this review
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass (re-running on updated head) |
| Documentation Build | pass (re-running on updated head) |
| Frontend Build | pass (re-running on updated head) |
| API Types | pass (re-running on updated head) |
| Backend Tests | re-running on updated head |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — no credentials, tokens, keys, or `.env` values.
- **Fabricated data in a served path:** clean — SQL reads real `public` warehouse marts only (`topic_meeting_year`, `jurisdictions`, `topic_place_meeting`, `topic_transcript_link`, `browse_entity_state_transcript_count`).
- **Personal data / Privacy and data ethics (#1080):** clean — state/government aggregates only; redaction and `"First L."` speaker shortening preserved on `/states`.
- **Destructive or bulky data changes:** clean — no `data/cache/` deletions, no raw dumps, no warehouse DDL outside dbt.

## Strengths
- Eliminates nested-loop regex joins: `norm_name = j.norm_name` hash join runs in **14–43 ms** on high-cardinality states (`WI`: 43.2 ms, `NC`: 32.0 ms, `MA`: 14.0 ms) vs 6.6–12.2 s previously.
- Preserves canonical `topic_place_meeting` `jurisdiction_id`s (e.g. `boston_2507000` over 10-digit cousub `boston_2502507000`) so AI lean overlays and county-click `/meetings-by-place` remain intact.
- Keeps `/states` and `/places` fallback triggers symmetric when `topic_meeting_year` is missing or returns `0` for newly promoted topics.

## Findings
### 🔴 Blocking (Critical)
- ~~`api/routes/topics.py`: `_fetch_topic_places` returned `(0, [])` when `topic_meeting_year` had `0` rows, breaking county maps for 12 curated topics.~~ **Fixed** via `_fetch_topic_places_fallback` and covered by `test_fallback_to_transcript_link_when_yoy_returns_zero` and live `100103 AL` check.
- ~~`api/routes/topics.py`: `city` vs `town` tie-breaking picked 10-digit cousub `town` IDs over 7-digit `city` IDs, dropping 31% of AI lean overlays and breaking `/meetings-by-place`.~~ **Fixed** by preferring `topic_place_meeting` matches first, then `city > town > municipality > school_district`, then `population DESC NULLS LAST`; verified live on `boston_2507000`.
- ~~`api/routes/topics.py`: `OR` join caused 4.8s–12.2s nested-loop latency on `/places`.~~ **Fixed** with precomputed `norm_name` equality hash join (43.2 ms on `tid=51 WI`, 32.0 ms on `tid=66 NC`).

### 🟡 Should fix (Important, non-blocking)
- Undated `topic_place_meeting` / `topic_meeting_lean` vs `topic_meeting_year` dating drift logged as **#2005**.
- ~~Exclude `jurisdiction_type = 'state'` in `j_cand`, include `borough` in prefix strip, add dated contract note on #1449, and assert against `topic_yoy.yoy_sql` in live parity test.~~ **All fixed.**

### 🔵 Nits / suggestions (Minor)
- ~~Ensure `_TOPIC_STATES_YOY_SQL` prefers full state names (`length > 2`), modernize new type annotations (`str | None`, `list[Any]`), and align `data-stories.md` "The mart" bullet.~~ **All fixed.**

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1449-topic-map-yoy-counts`, `Closes #1449`, dated contract note on #1449, follow-up #2005 |
| Conventional Commits | Pass | Conventional Commit subjects with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| API reads `public` only | Pass | Unqualified `public` relations only |
| Docs | Pass | Updated `web_docs/docs/guides/data-stories.md` |
| Telemetry and logging | Pass | OTel spans + `loguru` warnings preserved |
| Tests | Pass | Mocked unit tests, `yoy == 0` fallback test, and 4-topic live warehouse parity test all pass |

## Test Coverage
- `pytest tests/test_api_topic_places.py` (including live parity test across `100015 FL`, `109 GA`, `100005 MA`, `100103 AL`): 9 passed.
- `pytest tests/test_api_story_map_quotes.py tests/test_api_passage_speakers.py`: all mocked tests passed.
- Live latency benchmark on `_TOPIC_PLACES_YOY_SQL`: `WI` 43.2 ms, `NC` 32.0 ms, `MA` 14.0 ms.
- `ruff check tests/test_api_topic_places.py`: all checks passed.

## Verdict
`approve` — all blocking and important review findings resolved and verified against the live warehouse; ready to squash-merge once CI is green on the head commit.
