---
pr: 4657
branch: feat/3687-loading-kit-migrate
title: "feat(web_app): migrate loading states batch to loading kit (#3687)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 9d6f2dc36885957400dfb99495d5ad6c7b253284
verdict: approve
---

# PR Review: feat(web_app): migrate loading states batch to loading kit (#3687)

## Summary

Automated review (#648) for PR #4657 on `feat/3687-loading-kit-migrate`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/OpenPublicaTranscript.tsx`
- `web_app/src/components/bills/MeetingBillLinks.tsx`
- `web_app/src/components/loading/loadingKit.guard.test.ts`
- `web_app/src/pages/BillDetail.tsx`
- `web_app/src/pages/BodyDetail.tsx`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_app/src/pages/EventBillDetail.tsx`
- `web_app/src/pages/GrantDetail.tsx`
- `web_app/src/pages/MeetingByVideo.tsx`
- `web_app/src/pages/MeetingChat.tsx`
- `web_app/src/pages/MeetingCompare.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_app/src/pages/OrganizationPage.tsx`
- `web_app/src/pages/PersonDetail.tsx`
- `web_docs/docs/development/loading-states.md`

## CI Status

See the PR checks on `9d6f2dc36885`.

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
