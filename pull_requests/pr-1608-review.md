---
pr: 1608
branch: fix/1607-guard-test-pg-dsn
title: "fix(tests): failure-grid SQL tests run only against a database named *test"
author: jcbowyer
reviewed_at: 2026-12-02
reviewer: claude (agent /pr-review, supersedes the automated #648 pass)
head_sha: 7b9d66e0b3548735f135225fb2cec3a00f6c4181
verdict: approve-with-nits
---

# PR Review: fix(tests): failure-grid SQL tests run only against a database named *test

## Summary

Closes #1607. The `conn` fixture in `tests/test_failure_grid_800.py` drops and recreates the whole `bronze` schema. On
2026-11-30 it ran against the live warehouse and wiped bronze. This PR makes the fixture skip unless `TEST_PG_DSN`
names a database whose name ends in `test`. It adds a pure test proving the guard refuses `open_navigator` (with and
without query params, and with a `test_` prefix), and records the incident in
`web_docs/docs/development/bronze-drop-incident-2026-11-30.md`.

## Scope of Change

- `tests/test_failure_grid_800.py`: `is_disposable_dsn()` guard, `test_guard_refuses_a_real_warehouse`, fixture skip.
- `web_docs/docs/development/bronze-drop-incident-2026-11-30.md`: incident record (docs with the change).

## CI Status

Required checks were re-run on `7b9d66e0` after the held runs were approved on 2026-12-02. The merge waits until all four
required checks pass on this SHA.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **no real secret.** The automated pass matched `postgresql://u:p@localhost:5433/...` in the
  new guard test. These are dummy literals (`u` / `p`) used as test inputs, not credentials. **False positive.**
- Fabricated data / personal data: none.
- Destructive data changes: this PR **reduces** destructive risk and adds no new schema or table removals.

## Strengths

- Fails safe: no DSN or a non-`test` database name means the SQL checks skip, never run.
- Same rule as `packages/scrapers/tests/test_meetings_doctext.py`, so the repo has one convention.
- The guard is itself tested, including the `test_open_navigator` prefix case.
- Incident documented under `web_docs/docs/development/` per AGENTS.md.

## Findings

### 🔴 Blocking (Critical)

None. The automated finding was a false positive (dummy `u:p` DSNs in test inputs).

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `endswith("test")` also accepts names like `open_navigator_latest` or `contest`. No such database exists on the
  local cluster today (checked 2026-12-02), so this is not exploitable now. A follow-up could require the suffix
  `_test` (or the exact name `test`) in both this file and `test_meetings_doctext.py`.
- Defence in depth is already in place outside the repo: a local Claude Code hook now blocks `TEST_PG_DSN` pointed at
  `open_navigator` / port 5433 and any schema-drop command.

## Verdict

**approve-with-nits**
