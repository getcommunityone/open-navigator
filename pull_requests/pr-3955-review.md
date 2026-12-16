---
pr: 3955
branch: feat/2183-openstates-restore-cli
title: "feat(ingestion): restore the monthly OpenStates dump side by side and check it"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 8)
verdict: approve
---

# PR Review: feat(ingestion): restore the monthly OpenStates dump side by side and check it

## Summary

Adds `python -m ingestion.openstates.restore`, the package CLI named in #2183's contract. It restores a monthly OpenStates dump into a new month-named database and checks row counts against the copy in use before repointing `OPENSTATES_DATABASE_URL`. It never drops or overwrites a database, and it masks passwords everywhere it prints. A test caught one leak during the build (the `--dbname=<url>` argument in the dry run), and it is fixed. Verdict: approve. It's a new library module with a fake-backed test suite and a doc. Nothing runs unless the owner runs it.

## Scope of Change

- Files changed: 3 (+~560 / -0)
- Areas touched: packages (ingestion), web_docs
- Commits: `8f620de` feat(ingestion): restore the monthly OpenStates dump side by side and check it (#2183)
- Range reviewed: `origin/main..8f620de`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at time of writing (no frontend change) |
| Documentation Build | pending (new dev page links `../guides/open-states-legislative-data.md`, which exists) |
| Backend Tests | pending (local: new tests plus the existing download tests pass; ruff clean) |
| API Types | pending (no API change) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The test URL uses a dummy password, and a test checks that it never reaches stdout.
- Fabricated data in a served path: clean.
- Personal data: clean.
- Privacy and data ethics: clean. It reads a public bulk dump that the existing downloader already fetches.
- Destructive or bulky data changes: none. The command creates a new database and never drops one, and a test asserts that no `DROP` is issued. `data/cache/` is only read.

## Strengths

- Every check that can fail runs before anything is created (dumps, disk, target exists).
- The SQL that interpolates the target name only takes a name matching `^openstates_\d{4}_\d{2}$`.
- Repointing is opt-in and happens only after the count check passes.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The target URL (with password) is passed as a `pg_restore --dbname` argument, so it is visible in the local process list while the restore runs. That is acceptable on the owner's single-user machine. `PGPASSFILE` would hide it if that ever matters.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/2183-...`, `Refs #2183` |
| Conventional Commits | Yes | |
| New Python in `packages/` | Yes | `ingestion.openstates.restore`, argparse `main()` |
| Docs | Yes | `development/openstates-monthly-refresh.md` |
| Telemetry and logging | Yes | loguru, `logger.success` on completion |
| Tests | Yes | 11 |
| Shared libraries | Yes | Ingestion openstates tests run |

## Test Coverage

Every refusal path, the happy path, env rewriting and the CLI are covered. A real restore isn't, by design: that is the first run on the owner's machine.

## Verdict

approve. Merge when the required checks are green.
