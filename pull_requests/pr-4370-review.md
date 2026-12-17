---
pr: 4370
branch: fix/4351-drop-address-routes
title: "fix(api): stop serving parcel owner names and home addresses"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 27616b96c1e3d8eca9bde653da629f2017c9faae
verdict: approve
---

# PR Review: fix(api): stop serving parcel owner names and home addresses

## Summary

Automated review (#648) for PR #4370 on `fix/4351-drop-address-routes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/addresses.py`
- `packages/hosting/src/hosting/neon/sync_bronze_tables.py`
- `packages/hosting/tests/test_sync_bronze_excludes_addresses_4351.py`
- `tests/test_api_addresses_removed_4351.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `27616b96c1e3`.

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
