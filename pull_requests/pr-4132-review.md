---
pr: 4132
branch: fix/4129-grants-full-build-temp
title: "fix(dbt): build int_grants__line from scratch under the 5 GB temp limit"
issue: 4129
reviewed_at: 2026-12-16
head_sha: e9fe429ab0b6cc8915572f71b80b5f73cd37701d
verdict: approve-with-nits
---

# Review of PR #4132

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data, personal data: none found.
- Destructive data changes: none added. The delete step the owner approved in #4087 is unchanged.

## 🔵 Nits
- The real build from scratch hasn't run yet. Record its time on #4129, and the first incremental build of `grant` on #4054.
- The small test can't show a temp-space problem. Only a run on the real filings does.

## Checks
- Fixed query on all real filings, read-only: under the 5 GB limit, 33 minutes, and the same 10,054,923 rows as the current table (same count and hash over the 20 shared columns).
- `test_incremental_grants_4054.py`: 2 passed.
