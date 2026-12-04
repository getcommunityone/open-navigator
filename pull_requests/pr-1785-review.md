---
pr: 1785
branch: feat/1784-news-place-leads
title: "feat(data): tie news stories to places and list the places our crawls don't cover"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Code); the models were built by a data-dbt-specialist subagent
head_sha: 34c65380
verdict: approve-with-nits
---

# PR Review: feat(data): tie news stories to places and list the places our crawls don't cover

## Summary

Landed news stories are tied to the counties and cities they mention, and a gold-only work list shows each place a
headline named in the last 30 days with whether we know a channel for it and hold recent video. A subagent built
the five models; the coordinator read them line by line, checked the two place-matching claims against the
warehouse, and changed one rule: a place where we hold videos was listed as needing a channel found. Nothing is
served and nothing starts a crawl. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 13, plus this review file
- Areas touched: dbt_project (staging, intermediate, marts, seeds), `.claude/commands`, web_docs
- Commits:
  - `34c65380` feat(data): tie news stories to places and list the places our crawls don't cover
  - `763a24f1` docs(pr-1785): auto-write rubric review [skip review] (replaced by this file)
- Range reviewed: `5653447f..34c65380`

## CI Status

Read on `763a24f1` while the checks were running. They run again on the commit that adds this file, and the merge
waits for them.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pending when read |
| Frontend Build (TypeScript + Vite) | pending when read |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The repo's secret and private-key hooks passed on the commit.
- Fabricated data in a served path: clean. Nothing is served; every count in the docs and the PR body was read from
  the warehouse.
- Personal data: clean. The models read a story's title, URL, outlet, places and topics. They do not read person
  names, and `organizations` stops at staging.
- Privacy and data ethics: clean. No new fetching. The list holds headlines and their links, which carry the source
  forward.
- Destructive or bulky data changes: clean. Five new relations, all additive, the largest 1,855 rows. The nightly
  step selects them by name, so it rebuilds no existing model.

## Strengths

- The place rule never guesses: a county matches on an id, a city needs both the name and the county, and a name
  that fits two governments is dropped.
- The lead list is useful without being trusted: each row has the newest headline and its link, so a person can
  check the lead in one click.
- The meeting words are a seed, so changing them is a data change with a diff.
- The unit test covers the cases that go wrong in practice, a same-named city in another state among them.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`news_place_lead.sql`, `lead_kind`: a place with videos and no channel id came out as `find_channel`.** San
   Diego had 73 videos and that label, because videos landed from another source carry no channel id. Fixed before
   the commit: `covered` when a video is dated in the last 60 days, `crawl` when a channel is known or older videos
   are held, `find_channel` only when neither. The model comment, the `schema.yml` description and the docs table
   say the same.

### 🔵 Nits / suggestions (Minor)

2. **`news_place_lead.sql` reads `bronze_event_youtube` and `bronze_youtube_channel_classification` directly from a
   mart.** The staged view `stg_youtube__event` exists in the repo but is not built in the local warehouse, and
   `event_youtube_with_jurisdiction` already reads bronze the same way with the same junk-channel gate. Worth
   moving both to the staged view once it is built.
3. **`youtube_channels` can overcount.** It counts every channel `events_channels_search` ties to the place, which
   can include a school or county channel of the same name (Tulsa shows 10 channels and no video). The docs and the
   PR body say to check the channel before acting on a `crawl` row.
4. **The meeting-word screen is rough.** "board" or "vote" can sit in a headline that is not about a meeting, and
   crime reporting makes up most stories that name a place. `meeting_stories` is a sort order, not a fact.
5. **Reach.** 680 of 1,855 stories get a place, 139 in the headline. 424 of 1,459 city tags name something that is
   no city or town in that state, and a township whose name differs from GDELT's tag is missed. The design's other
   place rules (`place_named` from the title alone, `outlet_home`) are not built yet.
6. **The list has no "built at" column.** `latest_story_at` shows how recent its news is; the 30 and 60 day windows
   are as of the build, which the nightly step now runs.
7. **`news_item` differs from the issue's contract** (extra `sources`, `story_at`, `topic_query_ids`; no state
   columns). Recorded in a dated note on #1784.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1784-news-place-leads`; `Closes #1784`; four parts present; contract changes in a dated note |
| Conventional Commits | Yes | Agent commit carries the co-author trailer |
| No fabricated data | Yes | |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | Yes | JSONB extraction and matching are dbt SQL; staging, intermediate, marts |
| Naming | Yes | `state_code` and `state` on the two models that have a state; no `dim_`/`fact_` names |
| Keys | Yes | Primary key on each mart; foreign keys to `news_item` and `jurisdictions`. Gold only, not in `public` |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | "News leads for the crawls" on the design page |
| Telemetry and logging | n/a | |
| Tests | Yes | Schema tests on every key; a unit test with known answers for the place rule |
| Shared libraries | n/a | |
| Data contracts (ODCS) | Yes | `python -m models.odcs --check` passes unchanged: nothing new is served |

## Test Coverage

Tested: the place rule's known answers (dbt unit test); uniqueness, not-null and relationships on every key;
accepted values for `match_basis` and `lead_kind`. `dbt build` on the five models passes on the local warehouse.

Checked by hand against the warehouse: all 177 county names matched by id; GDELT gives a county for every city
tag; the new relations exist only in `gold` and `seeds`; the local API answers after the build's publish hook.

Not tested: `lead_kind` has no unit test. Its three cases were read off the built table (San Diego, Tulsa,
Piperton). The nightly command was not run.

## Verdict

**approve-with-nits.** Nothing blocks the merge. The one should-fix finding was fixed before the commit; the nits
are limits of a first version and are written in the docs and the PR body.
