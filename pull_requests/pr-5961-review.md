---
pr: 5961
branch: fix/5958-plain-reason-copy
title: "fix(ui): remove the word \"frame\" from reader-facing reason copy (#5958)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 430468f300a72fb536b31c452803471194285adc
verdict: approve
---

# PR Review: fix(ui): remove the word "frame" from reader-facing reason copy (#5958)

## Summary

Automated review (#648) for PR #5961 on `fix/5958-plain-reason-copy`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/frames/ArgumentLeadersPanel.tsx`
- `web_app/src/components/frames/LeaderFrameAnalysis.test.tsx`
- `web_app/src/components/frames/LeaderFrameProfileSection.tsx`
- `web_app/src/components/frames/QuestionFrameProfile.tsx`
- `web_app/src/components/frames/everydayReasonLabels.ts`
- `web_app/src/pages/PolicyQuestionPage.tsx`
- `web_docs/docs/development/frame-analysis.md`
- `web_docs/docs/development/leader-frame-analysis-design.md`

## CI Status

See the PR checks on `430468f300a7`.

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
