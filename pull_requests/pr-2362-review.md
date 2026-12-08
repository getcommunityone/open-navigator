---
pr: 2362
branch: feat/2360-contact-official
title: "feat(actions): contact your officials, for yourself or someone else"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: c1cb7409eedf3302ecc25c716f88a23d546d3281
verdict: approve
---

# PR Review: feat(actions): contact your officials, for yourself or someone else

## Summary

Automated review (#648) for PR #2362 on `feat/2360-contact-official`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/official_contacts.py`
- `tests/test_api_official_contacts.py`
- `web_app/src/api/officialContacts.ts`
- `web_app/src/components/actions/OfficialActions.tsx`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/utils/officialActionEvents.ts`
- `web_app/src/utils/officialScripts.test.ts`
- `web_app/src/utils/officialScripts.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/take-action.md`

## CI Status

See the PR checks on `c1cb7409eedf`.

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
