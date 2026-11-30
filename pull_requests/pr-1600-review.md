---
pr: 1600
branch: feat/1072-bill-meeting-pages
title: "feat(bills): show meeting-bill links on the bill, meeting and decision pages"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: b018780a2546335b364c6423efcb702d1f2ed65a
verdict: approve
---

# PR Review: feat(bills): show meeting-bill links on the bill, meeting and decision pages

## Summary

Automated review (#648) for PR #1600 on `feat/1072-bill-meeting-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/bills_neon.py`
- `api/routes/meeting_bill_links.py`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/tests/test_neon_sync_data_center_tables.py`
- `tests/test_api_meeting_bill_links.py`
- `web_app/src/components/bills/MeetingBillLinks.tsx`
- `web_app/src/pages/BillDetail.tsx`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/utils/meetingBillLinks.test.ts`
- `web_app/src/utils/meetingBillLinks.ts`
- `web_docs/docs/development/meeting-bill-links.md`

## CI Status

See the PR checks on `b018780a2546`.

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
