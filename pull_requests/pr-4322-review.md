---
pr: 4322
branch: feat/4216-follow-neighborhood
title: "feat(near-home): follow my neighborhood by its Census block group"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-code (the session that wrote it)
head_sha: eda0f01eae73ad6d8556a079d95ccc00067f72ac
verdict: approve-with-nits
---

# PR Review: follow my neighborhood by its Census block group

## Summary

A signed-in reader saves one Census block group and sees what is near its middle without typing an address again. Closes #4216.

## Scans

- **Secrets, fabricated data, bulky or destructive changes:** none. Stand-in names and points are in tests only.
- **Personal data:** the area is roughly where a reader lives, so it was traced end to end. It is saved only on a press, after
  the page says what is saved. The request refuses any other field. It is in no URL, log, span, analytics event or browser
  storage. It is off every list that copies or publishes tables (`RUNTIME_OWNED`, the Makefile's backup list, migration
  119) and out of the response cache. Stopping clears it, and deleting the account cascades.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix (found in review, fixed here)

- The new table was missing from migration 119's list and from the Makefile's backup list. Both are fixed; two tests guard them.
- After following, a return within five minutes would have said the neighborhood can't be shown. The save now re-reads it.
- The Census file has no state abbreviation, so `state_code` loaded empty. It now comes from the shared FIPS list.

### 🔵 Nit

- A block group can cross a city line. "Tuscaloosa makes the local decisions here" is then about the area's middle, not
  every home in it. The model's description says so; the page doesn't.
- In a very large rural area the search stops at 10 miles, so it can miss the edges. The page says how far it looked.

## Update after #4340 (2026-12-17)

Main changed `/near-home` to take the device's location or a ZIP, never a street address (owner, #4340). This branch was
merged with it: "Follow my neighborhood" now follows a location answer (a ZIP answer has no block group), and every
"address" in its words, API docstrings and docs now says "location". Checked again after the merge: 1,455 web tests and
357 Python tests pass, and `gold.census_block_group` built locally with its test (242,298 block groups).

## Checks

- Postgres tests of migration 134 and the three routes; API, loader and web tests; type check.
- Browser at 320, 390 and 1280 px with stand-in answers: follow, come back, stop, and signed out.
- The block group file loaded twice into the local warehouse: 242,298 rows each time.
- The model's query on AL, CT, MA and TN (16,307 areas): every one has a government.
- Not checked: a real signed-in account.
