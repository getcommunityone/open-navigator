---
pr: 5087
branch: fix/5086-nickname-check-race
title: "fix(api): place search total is 0 for a nickname right after the API starts"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: eb71828f1f0eab153cab4b6e2f74bb3c6ceb8351
verdict: approve
---

# PR Review: fix(api): place search total is 0 for a nickname right after the API starts

Checked against the code and the local API.

## Scans

Secrets, fabricated data, personal data, privacy, neutrality, content safety: nothing found. No data change.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Checked, no change: the future is answered and removed in `finally`, so a cancelled or failed check can't leave later callers waiting. Because `CancelledError` isn't caught by `except Exception`, `finally` still answers False.
- Checked, no change: `tests/conftest.py` replaces `_NICKNAMES_SERVED` with a dict that has no `pending` key. The code reads it with `.get`, so the 208 search and district tests pass unchanged.
- Reproduced before the fix: on the freshly restarted local API, `q=tinseltown` listed Los Angeles with `type_totals.jurisdictions: 0`.

### 🔵 Nit (Minor)

None.

## Verdict

approve: merge when the required checks pass.
