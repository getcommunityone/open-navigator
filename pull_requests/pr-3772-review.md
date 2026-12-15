---
pr: 3772
branch: feat/3770-entertainment-topic
title: "feat(topics): make Entertainment an active launch topic"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: dc783311b532a52613007a78a5fb0412cd4de75d
verdict: approve
---

# PR Review: feat(topics): make Entertainment an active launch topic

## Summary

Automated review (#648) for PR #3772 on `feat/3770-entertainment-topic`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/curated_topic_link_rule.csv`
- `dbt_project/seeds/curated_topics.csv`
- `dbt_project/seeds/pass2_question.csv`
- `dbt_project/seeds/question_reason.csv`
- `dbt_project/seeds/topic_activation.csv`
- `packages/hosting/src/hosting/warm_api.py`
- `packages/llm/src/llm/claude/tests/test_side_reasons.py`
- `packages/llm/src/llm/claude/topic_screen.py`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/src/llm/gemini/topic_gate.py`
- `packages/llm/src/llm/typesafe/propositions.py`
- `packages/llm/tests/test_meeting_digest_3556.py`
- `packages/llm/tests/test_propositions.py`
- `packages/llm/tests/test_question_seed.py`
- `packages/mcp-server/src/navigator_mcp/help.py`
- `pull_requests/pr-3772-review.md`
- `tests/test_api_news_paste.py`
- `tests/test_topic_registry.py`
- `web_app/src/utils/homeTopicTiles.ts`
- `web_docs/docs/development/meeting-digest.md`
- `web_docs/docs/development/meeting-reading-tables.md`
- `web_docs/docs/development/news-paste-refresh.md`
- `web_docs/docs/development/topic-activation.md`
- `web_docs/docs/development/topic-questions-rule.md`

## CI Status

See the PR checks on `dc783311b532`.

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
