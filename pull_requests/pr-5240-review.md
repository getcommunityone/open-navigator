---
pr: 5240
branch: feat/5239-shelter-local-contact
title: "feat(help): give the local homelessness contact when someone asks for shelter (#5239)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 1edcc7e1855d6fd912f00f47a25fc25b4f063365
verdict: approve-with-nits
---

# PR Review: feat(help): give the local homelessness contact when someone asks for shelter (#5239)

## Summary
A place's homeless services lead agency contact is now served by the API and by `find_help` when the need is shelter.

## Checked
- Local build of the two tables and their tests: 24 of 24 steps passed, and the local public views were published.
- The endpoint on a branch API with real places: Tuscaloosa gives AL-506; Russell County, AL gives GA-505, which covers
  99.9% of it across the state line; Dixie County, FL gives `available: false`, because HUD's map has a gap there.
- 160 tests pass. `find_help` was checked by its tests, not by a call to a running MCP server.
- Privacy: these are official work contacts HUD publishes for each agency. No resident data is served.
- The answer carries the contact's year (2021) and its source link.

## Findings
### Blocking
None.
### Nits
- Every contact dates from 2021, so some will be out of date. The year is in the answer; a newer HUD list would be better.

## Verdict
**approve-with-nits**
