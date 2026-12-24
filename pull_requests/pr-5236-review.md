---
pr: 5236
branch: feat/2355-continuum-of-care
title: "feat(hud): load Continuum of Care contacts and the places each one covers (#2355)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: f9254d27fcef0e1595f8f2c1724da37b3e5bd598
verdict: approve-with-nits
---

# PR Review: feat(hud): load Continuum of Care contacts and the places each one covers (#2355)

## Summary
HUD's local homelessness bodies, their referral contacts, and which one covers each county, city and township.

## Checked
- Loaded and built locally: 34 of 34 steps passed. 387 CoCs, 375 with a phone and 359 with an office email, all from HUD's
  2021 list. 72,042 CoC and place rows.
- A main CoC for 3,217 of 3,222 counties. The five without one are in no area on HUD's own server. No place takes a
  neighbour's: at least a quarter of a place must be covered.
- Read by eye: Tuscaloosa and Tuscaloosa County are in AL-506, Boston in MA-500, Russell County, Alabama in GA-505.
- Privacy: staff names stay in bronze; 16 emails at personal mail services are left out.
- Polite read: about ten requests, one at a time, as open-navigator; stops on a 403 or 429. Nothing is saved if a list is short.
- Tests: 8 loader tests, 2 dbt unit tests, the county check, and 98 repository-wide model and docs checks.

## Findings
### Blocking
None.
### Nits
- The contact list is five years old. `contact_year` must be shown wherever a contact is; the docs say so.
- Not served yet: `find_help` needs it (follow-up).

## Verdict
**approve-with-nits**
