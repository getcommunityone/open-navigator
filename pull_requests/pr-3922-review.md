---
pr: 3922
branch: fix/1775-backup-neon-excludes-pii
title: "fix(backup): backup-neon leaves out the live app's personal tables"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve
---

# PR Review: fix(backup): backup-neon leaves out the live app's personal tables

## Summary
`make backup-neon` dumped the whole live database, including the accounts, contact messages and readers' answers the
app writes there, under a "no PII" message. It now passes `--exclude-table=public.<t>` for every `PII_EXCLUDE_TABLES`
entry, exactly as `backup-public` does. A test guards both targets, and a new `deployment/backups.md` page states what
each command copies and, plainly, that the app's own tables are now in no backup. Small, correct, documented. Approve.

## Scope of Change
- Files changed: 4 (+~110 / -~15): `Makefile`, one test file, `quickstart.md`, new `deployment/backups.md`
- Areas touched: Makefile / packages (tests) / web_docs
- Commits: 6f4ccbf fix(backup): backup-neon leaves out the live app's personal tables
- Range reviewed: `origin/main..fix/1775-backup-neon-excludes-pii`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (the target still reads `NEON_DATABASE_URL` from `.env` at run time; nothing committed).
- Fabricated data: clean.
- Personal data: improves it; personal tables leave the shareable dump.
- Destructive changes: none. No file or table is deleted; `pg_dump` stays read-only.

## Strengths
- Reuses the existing loop and list, so `RUNTIME_OWNED`, `PII_EXCLUDE_TABLES` and both dump targets stay in step under test.
- The trade-off (no backup of the app tables until a private one exists) is written down, not hidden.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `test_neon_sync_data_center_tables.py` is not `ruff format`-clean on main either; left as is to keep the diff small.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/1775-…`, `Refs #1775` (slice) |
| Conventional Commits | ✅ | trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | test only |
| Docs | ✅ | new page under `web_docs/docs/deployment/`, kebab-case, frontmatter |
| Tests | ✅ | fails on the old Makefile, passes now |

## Test Coverage
`pytest packages/hosting/tests/test_neon_sync_data_center_tables.py` 12 passed; the new test was run against the old
`Makefile` and failed. `pytest packages/hosting/tests`: 139 passed, 2 failed in `test_regenerate_bills_map.py`, which
fail identically on main in this environment. `ruff check` clean on the new code.

## Verdict
approve. Merge once the required checks are green.
