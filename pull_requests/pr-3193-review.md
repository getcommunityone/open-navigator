---
pr: 3193
branch: test/1776-topic-links-have-place-rows
title: "test(dbt): a topic with transcript links has place rows (#1776)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: eb3f80d356ed36bc69e93d65ef1c1f2ab0496d66
verdict: approve
---

# PR Review: test(dbt): a topic with transcript links has place rows (#1776)

## Summary

Automated review (#648) for PR #3193 on `test/1776-topic-links-have-place-rows`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/tests/assert_topics_with_links_have_place_rows.sql`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `eb3f80d356ed`.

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

## Coordinator review (overnight loop, 2026-12-11 05:5x CST)

Test-only change plus one doc sentence. The test reads only refs (topic_transcript_link, topic_place_meeting), groups by topic and returns a row per topic with links but no place rows; it passes today (Traffic safety has 1,029 place rows). It checks presence per topic, not per state, which matches the Done-when line; a per-state gap would need its own rule. No model changed, nothing rebuilt or published.

Coordinator verdict: approve.
