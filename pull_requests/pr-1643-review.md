---
pr: 1643
issue: 1630
branch: fix/1630-ingestion-iso-timestamps
title: "fix(ingestion): uscm and leagueofcities loaders bind ISO strings to timestamptz"
reviewed_at: 2026-12-03
reviewer: claude (self-review against .claude/review-rubric.md)
head_sha: bd39bfeb0fc494506c22b62ef58f16f06d6d368f
verdict: approve-with-nits
---

# PR Review: fix(ingestion): uscm and leagueofcities loaders bind ISO strings to timestamptz

## Summary
Two row-model fields change from `str | None` to `datetime | None`, so pydantic parses ISO strings (`Z`, `+00:00`)
into aware datetimes and asyncpg can bind them to `TIMESTAMPTZ`. Six offline tests cover both formats and a missing
value. Full suite: 3763 passed, 79 skipped.

## Scope of Change
- Areas: packages/ingestion (2 source files, 2 test files)

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none. Fabricated data: none (test values are timestamp literals from the issue). Personal data: none.
- Destructive changes: none; tables unchanged.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits
- The issue's third "Done when" (load cached JSON into local bronze, record row counts) was not run: no database or
  cache here. It needs a local run by the owner.
- An unparseable timestamp string now fails row validation instead of failing at insert; arguably better, and the
  loaders already reject invalid rows.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1630, `Closes #1630` |
| Conventional Commits | ✅ | trailers present |
| New Python in packages/ | ✅ | nothing in scripts/ |
| Tests | ✅ | failing first, then passing; none touch DB/network |
| Docs | n/a | no behaviour or contract change |

## Verdict
**approve-with-nits.** Nothing blocking.
