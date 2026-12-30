---
pr: 5650
branch: fix/5615-topic-one-reading
title: "fix(api): a topic's public side, meeting count and votes come from one reading"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: c7ff6948bf00c4550b71deb62003797779631195
verdict: approve
---

# PR Review: fix(api): a topic's public side, meeting count and votes come from one reading

## Summary

Automated review (#648) for PR #5650 on `fix/5615-topic-one-reading`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/topic_outcomes.py`
- `api/routes/topic_policy.py`
- `api/routes/topic_reading_meetings.py`
- `api/routes/topic_relevance.py`
- `api/routes/topic_timeline.py`
- `api/routes/topics.py`
- `api/topic_actions.py`
- `api/topic_readings.py`
- `tests/db/test_student_event_exclusions_2030.py`
- `tests/db/test_topic_one_reading_5615.py`
- `tests/test_api_data_center_meeting_mentions.py`
- `tests/test_api_data_center_positions.py`
- `tests/test_api_meeting_headline.py`
- `tests/test_api_passage_speakers.py`
- `tests/test_api_story_map_quotes.py`
- `tests/test_api_topic_outcomes.py`
- `tests/test_api_topic_policy.py`
- `tests/test_api_topic_readings.py`
- `tests/test_api_topic_said.py`
- `tests/test_api_topic_timeline.py`
- `web_app/src/api/topics.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/trend-measures.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `c7ff6948bf00`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
