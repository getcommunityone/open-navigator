---
pr: 5417
branch: fix/5416-core-lib-db-and-cache
title: "fix(core-lib): resolve OPEN_NAVIGATOR_DATABASE_URL, close bronze conns, and prevent cache poisoning"
author: BlueHopper6
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 62d0e9d1b
verdict: approve
---

# PR Review: one rule for which database our tools use

## Summary

The shared database connection now looks at `OPEN_NAVIGATOR_DATABASE_URL` first, as `core_lib.db.target_url` and the API's routes already do. The
place lookup closes its connections, and a failed lookup is tried again instead of being remembered as "no such place".

## Scope of Change

`packages/core-lib/src/core_lib/db/engine.py`, `packages/core-lib/src/core_lib/jurisdictions/jurisdiction_id.py`, and tests.

## CI Status

GitHub's checks passed on the branch joined with `main`, except `Trusted author`, which can't see a private organization membership and
waits for the owner's label. They run again on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None. The automatic scan had marked "possible secret": the matches are made-up addresses in the tests (`u:p@db.example`).

### 🟡 Should fix (Important)

None. This is the change with the widest reach, so it was checked against every caller:

- About 50 data loaders use this connection. No code in the repository points `NEON_DATABASE_URL_DEV` at a different database and expects this
  connection to follow it.
- On the owner's machine both settings name the same local database, so nothing moves.
- It lowers a risk: with only `OPEN_NAVIGATOR_DATABASE_URL` set, a loader used to fall through to the production address.

### 🔵 Nit (Minor)

- The place lookup now also falls back to `DATABASE_URL`. It only reads.

## Neutrality, privacy and content safety

No text shown to readers changes. No personal data is added, and no address or password is logged.

## Verification

- 56 tests passed: the new ones, and the older ones for the connection, the target rule and the place lookup.
- The whole change was read line by line.

## Approval

The author is a member of the organization. The owner said on 29 December 2026 that the author is known, and asked for this pull request to be
reviewed, approved and merged.
