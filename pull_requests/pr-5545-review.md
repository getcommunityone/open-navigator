---
pr: 5545
branch: feat/5542-my-town-front-page
title: "feat(town): open My Town on its newest decisions and one list of what is coming up"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: c9abc01458f1974f2fd8f4efe5d5f47f11239f9b
verdict: approve-with-nits
---

# PR Review: feat(town): open My Town on its newest decisions and one list of what is coming up

## Summary

A town's front page now opens on its two newest decisions and one list of coming meetings and events, with the weekly email,
Make this my town and Save in one line under the photo. `/your-town` shows a real town as an example. Counties keep their Top
stories.

An independent reviewer (another model, read only) read the commits on top of #5534 and checked the rules against six or more
places' records from the local API. It found one blocking fault and nine to fix. All ten are fixed on this head.

## Scope of Change

Web app and docs only, on top of #5533 and #5534, which must merge first. No API, dbt or data change.

## CI Status

Read from the PR's checks on the latest commit before merging.

## Findings

### 🔴 Blocking (Critical)

None open. Fixed: "All 10 public meetings" was the length of a list capped at ten. Roseville has 97, as its Meetings tab says.
The link now uses the tab's own total, and a county shows no number.

### 🟡 Should fix (Important)

None open. Fixed on this head:

- A decision with an address in its headline only, "Mr. E.", or a name at the end of a sentence could lead the page.
- "Show more" could drop a row that was showing.
- The AI line was missing when the page fell back to the newest meetings.
- "More recent meetings" headed rows older than the cards. It says "Other meetings".
- The example town could show one kind of row as if it had none of the other.
- A county whose list of weeks failed to load showed its own commission's meetings, with no error.
- A canceled meeting could lead the page.
- With no recorded meetings and something coming up, the main column was blank.

Found by a second reading of the seven changes together, and fixed:

- A decision saved from a town's own page was kept without its town, because the card there leaves the name out. In Saved
  decisions a reader of two or three towns couldn't tell them apart. The town is now saved with it, with a test.

### 🔵 Nit (Minor)

- A few ordinary rezonings are left off the cards, because the address filter hides those addresses too. They are in the list below.
- Pressing "Get weekly updates" after typing in the box, on the same page, clears what was typed.
- The rows under the cards can still show a street address in an old headline. That was so before this change, and #5546 fixes it.

## Neutrality, privacy and content safety

- The neutral line is under the cards, on the fallback too. The cards show the record's result, never a verdict of ours.
- No private person or home address leads the page. No new third-party feed: events and news come from the routes the tabs already use.
- The pictures in the PR show public meetings and public places only.

## Verification

- `vitest`: 816 related tests pass. Scoped type check and eslint are clean.
- Local browser at 320, 390, 768, 1024, 1200 and 1440 px: no sideways scroll, one main heading, no axe findings.
- Tuscaloosa, Atlanta, Federal Way, Roseville, Northport, Chapel Hill, Banks and Tuscaloosa County, and failed loads of the
  meetings, the events and the county's weeks.
- The walk-through journeys for saving a town, subscribing without an account, and a phone visitor's main actions pass.

## Verdict

approve-with-nits
