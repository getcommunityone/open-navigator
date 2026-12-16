---
pr: 3985
branch: feat/1775-runtime-tables-backup
title: "feat(hosting): private dated backup of the tables the live app writes"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2, the session that wrote the change)
verdict: approve
---

# PR Review: feat(hosting): private dated backup of the tables the live app writes

## Summary

Adds the CLI that #1775's contract names: a read-only `pg_dump` of only the `RUNTIME_OWNED` tables to a dated file,
keeping 30 days of its own files. Refs #1775 (where to keep the files, the schedule and a real restore are the owner's).

## Scope of Change

- Files changed: 4, plus this review
- Areas touched: packages (hosting), web_docs
- Range reviewed: `origin/main..feat/1775-runtime-tables-backup`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. The test URL's password is a dummy; the CLI masks the password in its dry-run output.
- **Fabricated data:** none; nothing is served.
- **Personal data:** the dump holds personal data by design. The CLI refuses a folder inside the checkout, and the docs
  say to keep the file private. Nothing personal is logged.
- **Destructive changes:** the database is only read. Pruning deletes only files matching
  `runtime_tables_<target>_<date>.dump` in the given folder; a test proves other files are left alone and that a failed
  dump deletes nothing.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- A dump to a folder outside the checkout can still be put somewhere shared; the docs say not to, the code can't tell.
- The restore steps are written but haven't been run on a real file; the page says so.

## Compliance

| Rule | Result |
|---|---|
| Issue first | Branch `feat/1775-…`, `Refs #1775`; the issue has the four parts |
| Conventional Commits | yes, with co-author trailer |
| New Python in `packages/` | yes, a `python -m hosting.backup.runtime_tables` CLI with argparse `main()` |
| Telemetry and logging | loguru |
| Docs | `web_docs/docs/deployment/backups.md` |
| Tests | 9 new tests |
| Shared libraries | `packages/hosting` tests: 162 passed; the CLI only imports `RUNTIME_OWNED` |

## Verdict

approve. Merge once the required checks are green. Not an owner-only merge: it adds a command, runs nothing and
deletes no data.
