---
pr: 5522
issue: 5486
branch: fix/5486-unknown-zip-no-places
title: "fix(web_app): a ZIP we don't know offers no places"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude-code (self-review)
verdict: approve-with-nits
---

# PR Review: a ZIP we don't know offers no places

## Summary
Closes #5486. `resolveZipToChoices` uses a geocoder answer only when its own postcode is the ZIP that was typed, so an unknown ZIP no longer offers towns it isn't in.

## Findings
### 🔴 Blocking
None. This removes made-up answers (`CLAUDE.md`, "No Fabricated Data") and adds no request.
### 🟡 Should fix
None.
### 🔵 Nits
- A PO box ZIP whose centre point reverse-geocodes to another postcode can lose its city and offer only the county. The issue's rule asks for this.
- The change reaches all four boxes that look up a ZIP. Each already has words for "not found".

## Tests
3 new tests with a faked geocoder; 2 failed before the fix. With `findMyTown.test.ts` and `HomeHero.test.tsx`: 52 passed. The type check is clean.

## Verdict
approve-with-nits
