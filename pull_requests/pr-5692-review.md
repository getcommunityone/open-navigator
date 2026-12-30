---
pr: 5692
branch: feat/5595-town-who-decides
title: "feat(town): the town page shows who decides, what the council decided by topic, and where taxes go"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 394b735cd1c02056574d1c51d2c0dfab0ab5068c
verdict: approve-with-nits
---

# PR Review: a town's page shows who decides, what was decided by topic, and where taxes go

![The new sections on Tuscaloosa's page, on a computer and a phone](assets/5692/town-page-sections.png)

## Summary

A town's front page gains three sections and a plainer results bar, in the order of the ChatGPT prototype. It adds one API
route (`GET /api/places/{id}/decision-topics`) and exact-id filters on two others. Two separate reviewers read the first
version and tried it on 571 places. Everything they found is fixed below.

## Scope of Change

| Area | Files |
| --- | --- |
| API | `place_decision_topics.py` (new), `decision_browse.py`, `governing_bodies.py`, `lenses.py`, `local_finance.py`, `privacy_redaction.py` |
| Web | `WhoDecides`, `DecisionTopics`, `WhereTaxesGo`, `LatestResults`, `TownLinks`, `PhoneFold` (new); `TownFrontPage`, `MemberCards` |
| Docs | `your-town-pages.md` |

No dbt model changes.

## What the reviewers found, and what changed

| Finding | What changed |
| --- | --- |
| 🔴 One official could have two or three cards, and count as many (Boston, Charlotte, Winston-Salem) | The API gives one person's rows one id and one name. Two people of one name with districts of their own stay two |
| Two mayors shown as current (81 places), or a lone mayor shown as the council (405) | The newest mayor whose term has begun is kept. With no dates, both names are said and neither has a card. A lone mayor comes with "We don't have the members … on file yet" |
| `GET /api/lenses` served the result text without cleaning | It is cleaned like the headline. Both routes share one list of fields |
| "Spends the most on" was said of a tie, and of figures from 1967 | The title names the year, makes no claim within one point, and figures before 2020 aren't shown |
| A share of 166.7% (one government with a negative area) | No chart when a share is outside 0 to 100% |
| "Latest" results from 2017 | The dates are shown, and the section is left out when the newest meeting is over a year old |
| A topic's list didn't say why a decision was in it | Each row has the decision's summary once a topic is pressed |
| The phone page was longer than the issue allows | 7,483 pixels, measured again; the limit is 7,755 |
| No test looked at what the page asks for | Three tests check the exact requests, and one draws a county's page |

## CI Status

Opened on 2026-12-30. Merge only when every required check is green on the newest commit.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

1. `components/place/DiscussionBreakdown.tsx` (the pink chart) and its test are no longer used, and are still in the tree: this
   machine doesn't let agents delete files. The meeting page has its own chart of that name in `components/meeting/`.
2. The list of members can miss someone or be behind an election. The section says so behind its ⓘ.
3. `item_interestingness` goes stale when recordings are moved to another place. The docs say to rebuild it after.

## Neutrality and privacy

- Members are drawn alike, in the Government tab's order, with no score or rating.
- The page has "For information and research only" once. A town with no lead cards gets it under the decisions.
- Results and summaries pass the same name and address filter as headlines. A test puts an address in a result on both routes.
- The picture shows officials' own published photos and no resident.

## Verification

- 678 Python tests in the files that touch the changed routes and the filter pass, and 27 in the two files this PR adds to.
- 323 web tests in the 25 files that use the changed parts passed before the last tests were added; `townSections` (58) and `town` pass after.
- `npx tsc --noEmit` is clean. `eslint` gives 7 warnings and no error.
- Opened at 1440 and 390 pixels wide on the local database: no page error.
- Not checked: the signed-in "Manage towns and topics" link in a browser (a test covers it).
