---
pr: 4302
branch: feat/4294-delete-account
title: "feat(settings): readers can delete their own account, and a hidden name stays hidden"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 3500f465138881e5a71b3557b625e1d12f3ad49e
verdict: approve
---

# PR Review: feat(settings): readers can delete their own account, and a hidden name stays hidden

## Summary

Automated review (#648) for PR #4302 on `feat/4294-delete-account`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/account_deletion.py`
- `api/main.py`
- `api/models.py`
- `api/routes/account.py`
- `api/routes/data_deletion.py`
- `packages/hosting/scripts/neon/migrations/132_speaker_claim_outlives_account.sql`
- `tests/db/test_account_deletion_db_4294.py`
- `tests/test_account_deletion_4294.py`
- `tests/test_api_oauth_and_contact.py`
- `web_app/src/components/settings/DeleteAccountPanel.test.tsx`
- `web_app/src/components/settings/DeleteAccountPanel.tsx`
- `web_app/src/lib/account.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/Settings.tsx`
- `web_docs/docs/development/account-deletion.md`
- `web_docs/docs/legal/data-deletion.md`
- `web_docs/docs/legal/privacy-policy.md`

## CI Status

See the PR checks on `3500f4651388`.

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
