---
pr: 4578
branch: fix/4569-decision-page-outcome-ai-voice
title: "fix(decisions): label the outcome, say when only discussed, flag the AI and machine transcript, keep goals out of our voice (#4569)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 43076c9cf068ac77d38ffbf0dc7676d19cef75dd
verdict: approve
---

# PR Review: fix(decisions): label the outcome, say when only discussed, flag the AI and machine transcript, keep goals out of our voice (#4569)

## Summary

Automated review (#648) for PR #4578 on `fix/4569-decision-page-outcome-ai-voice`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/neutral_voice.py`
- `api/routes/decisions.py`
- `packages/llm/tests/test_policy_prompt_neutral_voice.py`
- `prompts/policy_analysis_part_1.md`
- `prompts/policy_analysis_part_2.md`
- `pull_requests/pr-4578-review.md`
- `tests/test_api_decision_site_voice.py`
- `web_app/src/components/MeetingPlayer.test.tsx`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/pages/DecisionDetail.test.tsx`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_docs/docs/development/decision-page-wording.md`
- `web_docs/docs/development/reader-reports.md`

## CI Status

See the PR checks on `43076c9cf068`.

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
