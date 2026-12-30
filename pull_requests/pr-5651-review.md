---
pr: 5651
branch: feat/5633-local-first
title: "feat(web_app): Home, a town's page and Maps start with the reader's own officials and state"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: db91117310b2dc5738e9740d82392ad4d07bb65f
verdict: approve-with-nits
---

# PR 5651 review

## Summary
A reader with a town now sees how their own officials voted on Home and on the town's page, quotes and counts from their own state, and
Maps on local issues. The whole country is one press away.

![The votes card on Home, on a town's page and on a phone](https://github.com/getcommunityone/open-navigator/blob/13ec5d10d13dfcc2e1c419ce3864b5053ec54f43/pull_requests/assets/5651/votes-card.png?raw=true)

![Maps opens on local issues, in the reader's state](https://github.com/getcommunityone/open-navigator/blob/13ec5d10d13dfcc2e1c419ce3864b5053ec54f43/pull_requests/assets/5651/maps-local.png?raw=true)

## Scope of Change
- API: `GET /api/meeting-quotes/home` takes `state` and answers with `state_code`. The same rules pick the quotes. No table or model changes.
- Web: `VotesCard` (new), `HomeFeed`, `Feed` (`between` replaces `afterFirst`), `HomeQuotes`, `HomeTalking`, `TownFrontPage`, `mapsEntryHref`,
  `homeState`, and the space between words in headings.
- Docs: Home, officials' votes, the navigation decision, rate limits.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.

The code scan flagged one line of a test, which escaped only the first `&` of a link; fixed.

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None.

### 🔵 Nits
- The issue said "No new route or field". The parameter and the field were added to it in a dated comment.
- The two votes shown are the newest split ones, so a town's card can stay the same for weeks.
- An item's title is the record's own ("Adopted Ordinance No. …"), which is long on a narrow card. It is cut at three lines; the meeting has it whole.
- The heading spacing is site-wide. Home and the town page were looked at; other pages were not.

## Neutrality and privacy
- Every official is shown the same way, in the record's order, with no total, score or rank. Both sides use the vote colours, never the
  colours for sides on a topic. The neutral line is on both pages.
- Only officials acting in their role are named. Titles come from the same route as the Government tab, after its name and address steps.
- Each topic still has one speaker for and one against. A state that has only one side for a topic doesn't show it, and a state with no
  pair gets the whole country's quotes, labelled National.
- Only a 2-letter state goes to the server, never a town, for the quotes.

## Verification
- `pytest`, every test file that touches the quotes route: 153 passed. `vitest` on what changed: 437 passed over two runs (2 header tests
  that expected the old Maps address were corrected, then passed). `npx tsc --noEmit`: exit 0. `eslint` on the changed files: clean.
- In a browser at 1440 and 390 wide, as a Tuscaloosa reader: the card says 138 votes, its link lands on the tab's list, which says 138,
  and the two make one request. No card on National or with no town. No page errors, no sideways scroll.
- On real data, Alabama, Georgia and Wyoming each get their own quotes.
