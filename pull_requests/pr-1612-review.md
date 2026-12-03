---
pr: 1612
branch: fix/1611-hf-search-hardening
title: "fix(api): add connection pooling, input validation, and TTL caching to hf_search"
author: BlueHopper6
reviewed_at: 2026-12-02
reviewer: claude (agent /pr-review, supersedes the automated #648 pass)
verdict: approve-with-nits
---

# PR Review: fix(api): add connection pooling, input validation, and TTL caching to hf_search

## Summary

Closes #1611. `api/routes/hf_search.py` gets:
- a shared pooled `httpx.Client`;
- bounded, lock-guarded, monotonic-TTL caches for `is-valid` and search results;
- `limit` validation (1..100) and 2-letter state validation;
- copy-on-return rows, so callers can't mutate cached data.

New offline tests are in `tests/test_hf_search.py`.

## Scope of Change

- `api/routes/hf_search.py`
- `tests/test_hf_search.py`

## CI Status

Required checks green.

## Scans

No secrets, fabricated data, personal data or destructive changes. Outbound calls go only to the public HF datasets-server.

## Findings

### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
- **The module is effectively unused.** `api/routes/search.py` imports `search_organizations_hf` and `search_jurisdictions_hf` but never calls them, and nothing else references the module. The hardening is correct but has no runtime effect today. Consider removing the module and the dead import in a follow-up.
- Validation now raises `ValueError` for `limit` outside 1..100, and treats `state=""` as invalid where it used to mean "no state". Any future caller must validate or catch these before reaching the route layer.

## Verdict

**approve-with-nits**
