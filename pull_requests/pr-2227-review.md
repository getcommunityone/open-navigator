---
pr: 2227
branch: feat/2221-claude-ant-profile
title: "feat(llm): Claude calls use the ant auth login profile when ANTHROPIC_API_KEY is unset"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: ff2ce116b1be68893ce84cb471b20b03155a9fa9
verdict: approve
---

# PR Review: feat(llm): Claude calls use the ant auth login profile when ANTHROPIC_API_KEY is unset

## Summary

Automated review (#648) for PR #2227 on `feat/2221-claude-ant-profile`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/chat_meetings.py`
- `packages/llm/src/llm/claude/text_client.py`
- `packages/llm/src/llm/gemini/genai_text_client.py`
- `packages/llm/tests/test_claude_light_analysis.py`
- `tests/test_chat_meetings.py`
- `web_docs/docs/development/meeting-chat-model.md`

## CI Status

See the PR checks on `ff2ce116b1be`.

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
