---
pr: 3378
branch: fix/1776-topic-count-phrases
title: "fix(topics): the story's ⓘ lists the phrases a meeting's transcript must use to count (#1776)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (open-navigator-ba), against .claude/review-rubric.md
verdict: approve-with-nits
---

# PR Review: fix(topics): the story's ⓘ lists the phrases a meeting's transcript must use to count (#1776)

## Summary
Done-when line 2 of #1776. A curated topic counts a meeting when its transcript uses one of the topic's phrases, and
the ⓘ now says so and lists them. The API sends `phrases` with the caption facts, and the volume, state-ranking and
rising captions add one sentence. Lines 3 (candidate phrases) and 4 (load timing) stay open on the issue, so the PR
says `Refs`, not `Closes`.

## Scope of change
- `api/routes/topic_caption_facts.py`: `phrases: list[str] | null` from `civicsearch_topic.keyword_stats`, for curated
  topics other than data centers.
- `web_app/src/utils/storyCaption.ts`: `phraseNote()`, used in `volumeBasis`, through `coverage(facts)` in the
  ranking captions, and in the rising `method`.
- Types (`api/topics.ts`, regenerated `api.types.ts`), tests, `story-captions.md`.

## Rubric checks
- **Issue and branch**: `fix/1776-…`, `Refs #1776`; the issue has its four parts.
- **No fabricated data**: the phrases are the warehouse's own list. A query showed `int_topic_phrase` drops none of the
  curated keywords (no empty tsquery, none on the boilerplate list), so the list shown is exactly what links meetings.
  Without phrases the old general wording stays, and nothing is guessed.
- **Every claim proved**: the count's definition now sits behind the ⓘ, as AGENTS.md "Plain words up front" asks. The
  headline is unchanged.
- **Data centers**: their count comes from `data_center_meeting_mention`, not phrases. The API sends null and a test
  checks it.
- **Surfaces**: story cards (`HomeTopicStoryCard`, `TopicStory`, `DataStory`) go through `pickCaption`. Candidate
  cards are CivicSearch themes, with no ⓘ and no phrases, so they're unaffected.
- **Sentence split**: `howCalculatedLines` splits only after `.`/`!`/`?`, so a comma-joined quoted list stays one bullet.
- **Contract and docs**: an additive, nullable response field; `api.types.ts` was regenerated; `story-captions.md`
  documents it.
- **Scans**: no secrets, personal data or destructive SQL in the diff.
- **Tests**: 2 API and 4 vitest tests are new; the affected suites pass (79 pytest, 564 vitest); tsc is clean.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
None.

### Nits
- Traffic safety lists 21 phrases, so its ⓘ grows by one long bullet. That's acceptable for now. If a topic's list
  grows past about 30, consider "… and N more" with a link to Browse topics.
- `keyword_stats` comes back with each request through `RESOLVE_SQL`. It's tiny (one row), so the cost is nothing.
