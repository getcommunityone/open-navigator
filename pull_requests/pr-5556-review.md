---
pr: 5556
branch: fix/5551-edition-email-privacy
title: "fix(privacy): the weekly edition, its email, topic alerts, money and legislation pages use the name and address filter"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 800e852112655b8c7a58467210105777717242d4
verdict: approve-with-nits
---

# PR Review: fix(privacy): the weekly edition, its email, topic alerts, money and legislation pages use the name and address filter

## Summary

The weekly edition, the weekly email, topic alerts, the alert bell, the money lens, local legislation and past editions in search now
use the same name and address filter as a decision's own page. The filter's shared part moved to `core_lib.privacy.served`.

## Scope of Change

The branch holds the commits of #5555 too, so #5555 merges first. On top of them: `core_lib/privacy/` (`served.py`, `names.py`),
`core_lib/notify/` (`editions.py`, `topic_alerts.py`, `site_alerts.py`), the edition, legislation, money, search and alert routes,
their tests, and three docs pages. Nothing stored changes, no field is added or removed, and no email is sent.

## CI Status

Read from the PR's checks on the latest commit before merging.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None open. Two independent reviews of earlier versions found these, and they are fixed, each with a test:

- **"June 9" was served as "a student 9"** for a school board.
- **The email's fallback queries lost the school check**, so a school board's line could name a private person there.
- **A search match was cut before it was filtered**, so half an address could stay.

Found while fixing them:

- **A date before "County Fiscal Court" was read as a house number**, which garbled the title. An address after the date still goes.

### 🔵 Nit (Minor)

- One real chapter number looks like an address and is left out (`event_bill` 3409cc92).
- The site's lists of meetings still to come show each title as the agenda has it. The filter would change 8 of 4,222, none of them a
  private person's.

## Neutrality, privacy and content safety

- This closes a gap in a rule of `AGENTS.md`: a private person is "First L." at most, with no home address, in anything we serve. An
  email can't be taken back, so this belongs in place before the weekly email goes out.
- If the list of officials can't be read, every name is shortened: the safe side.
- No name or address from a record is quoted in the PR, the commits, the code or the tests.

## Verification

- The test files for the names, page text, filter, students, editions, legislation, money, newsletters, alerts and email fallback
  pass, and so do the weekly email and alert tests on a throwaway Postgres.
- On the local database: 58 of 475 edition lines, 18 of 200 legislation pages and 219 of 641 matching lines from past editions now
  have an address hidden.
- Date rule on 332,370 meeting titles: 1,145 had something taken out as an address before, 392 do now.
- The email's titles match the site's for the same week, and every fallback query returns the same 422 rows.

## Verdict

approve-with-nits
