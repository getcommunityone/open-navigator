---
pr: 5942
branch: feat/5938-leader-frame-analysis
title: "feat(frames): leader pros/cons by Boydstun frame and cross-jurisdiction arguments (#5938)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 3fd28f29eb1d7866252448ab03f30ac4aeaf7582
verdict: approve
---

# PR Review: feat(frames): leader pros/cons by Boydstun frame and cross-jurisdiction arguments (#5938)

## Summary

Automated review (#648) for PR #5942 on `feat/5938-leader-frame-analysis`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/policy_frames.py`
- `api/routes/policy_questions.py`
- `pull_requests/pr-5942-review.md`
- `tests/test_api_leader_frame_analysis_5938.py`
- `web_app/src/api/policyQuestions.ts`
- `web_app/src/components/frames/ArgumentLeadersPanel.tsx`
- `web_app/src/components/frames/LeaderFrameAnalysis.test.tsx`
- `web_app/src/components/frames/LeaderFrameProfileSection.tsx`
- `web_app/src/components/frames/QuestionFrameProfile.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/PersonDetail.tsx`
- `web_app/src/pages/PolicyQuestionPage.tsx`
- `web_docs/docs/development/leader-frame-analysis-design.md`

## CI Status

See the PR checks on `3fd28f29eb1d`.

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
