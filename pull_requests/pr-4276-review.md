---
pr: 4276
issue: 4183
branch: fix/4183-cache-version-after-rebuild
title: "fix(api): move the data version locally when warm_api has no admin secret"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(api): move the data version locally when warm_api has no admin secret

## Summary

`hosting.warm_api` used to skip the version move at DEBUG level when `API_CACHE_ADMIN_SECRET` was unset, then warm the
pre-rebuild answers again. It now always moves the version first: the admin push with the secret; the local stamp file
against a localhost API; a WARNING naming the secret against any other API. The test that wrote `v2` into the real
`data_version.txt` is isolated (own middleware registry per test, plus a fixture that asserts the real stamp is
unchanged), and the warm_api `main()` tests write to a tmp stamp. Both governed docs are updated.

## Rubric

- Secrets: none added. `API_CACHE_ADMIN_SECRET` is only read by name; tests use `monkeypatch.delenv`.
- Fabricated data / personal data / destructive changes: none. No served path changes; no data deleted.
- Issue's Done when:
  - warm_api against a local API serves rebuilt data with no manual step: yes (stamp file), proven by
    `tests/test_warm_api_local_version_4183.py`.
  - Cached-before answer not served after warm_api without a secret against localhost: same test, real
    `ResponseCacheMiddleware`, fake transport.
  - Test suite leaves the real stamp unchanged: autouse hold fixture in `tests/test_cache_version_admin_3551.py`;
    full backend run checked with a per-test watcher.
  - `rate-limits.md` and `api-warm-up.md` match the code: yes. No new setting, so "Settings" is unchanged.
- New code in `packages/`, Conventional Commit, `Closes #4183`: yes.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `warm_api.local_stamp_file` duplicates `api.data_version.version_stamp_file` (hosting can't import `api`).
  `test_local_stamp_path_matches_the_api` pins the two together under four env settings.
- `ruff format` rewrapped a few pre-existing lines in `warm_api.py` and the 3551 test file.
- The local path only works when warm_api runs with the same `API_DATA_VERSION_FILE` / `API_RESPONSE_CACHE_SHARED_DIR`
  as the API; documented in api-warm-up.md.

## Verdict

**approve-with-nits**
