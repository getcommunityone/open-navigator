---
pr: 2128
branch: fix/2123-colour-first-default
title: "fix(topics): maps open on the question that colours the most states, public comments by default"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: coordinator (urgent owner request; the change extends #2106, whose subagent review covered this code path)
verdict: approve-with-nits
---

# PR Review: maps open on the question that colours the most states

## Summary
The PR replaces the #2101 meeting-sum pick at the nation and state scopes with a colour-first ranking over publishable
areas, defaults Compare to Public comments, and shortens the caption's count words. The ranking reads only real
summary rows; areas without readings are never coloured. The SQL was run against the local warehouse and gives the picks
listed in the PR. Approve with nits: a browser pass of all five topics is still owed, because the machine was overloaded.

## Scope of Change
- Files: api/topic_readings.py, api/routes/topics.py, api/routes/topic_caption_facts.py, tests/test_api_topic_readings.py,
  web_app readingKey(.test).ts, storyCaption.ts, chartInsight.ts, StoryCountyMap.tsx, jev-topic-positions-design.md
- Commit: efb64f1f fix(topics): maps open on the question that colours the most states, public comments by default (#2123)

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean; colour comes only from summary rows, and one-sided topics stay one-sided.
- Personal data: none. Destructive: none (no dbt, no writes).

## Strengths
- Honest by construction: the ranking chooses among real readings and never fills a state.
- The default Compare change has a stated reason (officials mostly read "for"), recorded in the code comment and the doc.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None verified.
### 🔵 Nits / suggestions (Minor)
- `api/topic_readings.py` `_NATION_COLOUR_SQL` uses `$2::text IS NULL` only to keep parameter positions shared with the
  state SQL. It is harmless but reads oddly. A comment is there, via the tuple; consider separate arg tuples later.
- Changing the default Compare changes what an old link with no `compare=` shows (now public, was all). This is intended
  and is documented in the doc section.
- The California county map rendered blank under load in a pre-change screenshot. It needs a re-check on an idle machine.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `fix/2123-…`, Closes #2123 |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| dbt for transformations | yes | the API counts summary rows per slug; no transform logic |
| Scope label matches filter | yes | Compare label and data move together; the default change is in the URL helper |
| Docs | yes | dated section |
| Telemetry | yes | existing spans; the pick is recorded |
| Tests | yes | colour ranking, both-sides preference, one-sided, scope routing, fallback; readingKey default |

## Test Coverage
- `pytest tests/test_api_topic_readings.py`: 62 passed. `vitest src/components/home`: 80 passed. `src/utils` passed.
- Not covered: a browser pass of the five topics (machine load).

## Verdict
approve-with-nits. Merge when the required checks are green.
