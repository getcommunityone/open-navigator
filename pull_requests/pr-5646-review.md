---
pr: 5646
branch: feat/5632-officials-votes
title: "feat(places): show how each official voted on our topics"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 91ae43124f6ebb0412b1227be8d7e425d812b5e3
verdict: approve-with-nits
---

# PR 5646 review

## Summary
A town's Government tab lists recorded votes on our topics, split votes first, with each member under Yes or No. The votes
come from Legistar (120 places) and from the Tuscaloosa City Clerk's meeting record (833 votes, read by rules).

![The Government tab on a computer](https://github.com/getcommunityone/open-navigator/blob/724ddb76be0f4ef46965b4740095bbb47a873f59/pull_requests/assets/5646/government-tab-desktop.png?raw=true)
![The same block on a phone](https://github.com/getcommunityone/open-navigator/blob/724ddb76be0f4ef46965b4740095bbb47a873f59/pull_requests/assets/5646/government-tab-phone.png?raw=true)

## Scope of Change
- Ingestion: `ingestion.meetings.clerk_record`, which writes two new bronze tables. No model is called and nothing existing changes.
- dbt: two staging models, one intermediate, three served tables with keys, contracts and tests, two macros and one data test.
- API: `GET /api/places/{jurisdiction_id}/official-votes`. Types regenerated.
- Web: `OfficialVotes` on the Government tab.
- Docs: `web_docs/docs/development/officials-votes.md`.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None open. One fixed in this pull request: if the privacy step gave nothing back, the route fell back to the title it was given.
It now serves "A recorded vote (title not shown)", with a test.

### 🔵 Nits
- A vote opens the meeting, not the moment of the vote. The issue asked for the moment; #5645 covers it.
- The safety word list errs toward leaving an item out, so a vote on a suicide prevention line isn't listed.
- Names are printed as each record has them: Legistar gives full names, the Tuscaloosa clerk gives surnames.

## Neutrality and privacy
- **No verdict on anyone.** The route has no total, score or rank for an official, and a test checks for one. Yes and No use the
  vote colours, not the colours for sides on a topic. The neutral line is under the block.
- **Nothing is filled in.** A member is named only where the record lists them as present and says the vote was unanimous, or names
  everyone who voted no. A member who left or came late, a denied motion with no names, or a form the rules don't know names no one.
- **What a Yes meant.** The recorded action is shown when it wasn't an approval ("Tabled", "Introduced").
- **Residents.** Titles leave out house numbers, owners, petitioners and applicants, then pass the same privacy step as a place's
  decisions. Bronze keeps the record whole.
- **Children and unsafe material.** Items with those words are left out; a dbt test checks the word list and the served rows.

## Verification
- Every split vote in Tuscaloosa was compared with the clerk's own words.
- All 2,677 votes the route serves for the 112 places (up to 100 a place) were read by a script: no house number, no mention of a
  child or student, no odd name, and every split vote has members on both sides.
- `pytest`: reader 42, route 16, contracts and publish lists: 122 passed in all. `vitest`: 94 passed, 0 failed. `npx tsc --noEmit`: exit 0.
- dbt on the local warehouse: 42 of 42.
- The page was opened at 1440 and 390 wide: no page errors and no sideways scroll. The route answers in 4 to 25 ms.
