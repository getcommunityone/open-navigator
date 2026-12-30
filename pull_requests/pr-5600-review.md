---
pr: 5600
branch: feat/5566-home-decisions-first
title: "feat(home): decisions first, photo cards with topic and result, next meetings and one weekly email button"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: bc2def6647a977b1354c7b8159374e8b4f6a6562
verdict: approve-with-nits
---

# PR Review: Home is short until a town is known, then opens on its decisions

## Summary

With no town known, Home is one screen: the search, the weekly email and one card of topics. With a town, its decisions come
first, with the next public meetings and the weekly email beside them.

![Home with no town, on a computer](assets/5600/home-no-town-computer.png)

![Home with no town, on a phone](assets/5600/home-no-town-phone.png)

![Home with a town, on a computer](assets/5600/home-town-computer.png)

![Home with a town, on a phone](assets/5600/home-town-phone.png)

![Home for a reader with three towns, drawn with a pretend sign-in](assets/5600/home-three-towns-computer.png)

## Scope of Change

Home, its feed and its cards; `api/decision_topics.py`, `api/routes/next_meetings.py` and new fields and filters in
`api/routes/meeting_browse.py`; tests and docs. No dbt model or table changes. Two parts nothing uses any more are removed
(`HomeAbout.tsx`, `TaxBillCard.tsx`): the mission page and the spending page hold what they showed.

## CI Status

The checks run on the commit that adds this file.

## Findings

A second reviewer, who did not write it, read the branch and used it in a browser beside the three mockups. Their fixes are in
this pull request: three older tests that had broken, the newest shape of the short Home, the weekly email as a button, an old
answer that kept the email reading as off, a card that named the wrong place, sermons and ball games leading cards, and office
closures listed as meetings. I read the API changes again, and fixed the topic card, which showed one topic and an empty cell
while its list loaded.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- **Not tested with a real sign-in.** The signed-in views were drawn with pretend answers in the reviewer's own browser.
- **Three of the six topics have no page switched on** (gun control, pickleball, water fluoridation), so the card shows three.

### 🔵 Nit (Minor)

- A town's Home shows the data center count twice: on the row in the feed, and on the quotes further down.
- About 4 of 1,500 headlines still read oddly, because the record wrote them in capitals.
- Most next meetings have no time, because we don't hold one.
- On a first visit the page moves a little for under half a second while the fonts load, as every page does.

## Neutrality, privacy and giving

- Every result badge has the same look, and the word is always there. No topic is called rising or hottest.
- The neutral line is on the page. Meetings of a place of worship never lead a card marked "Public meeting".
- Calendar titles pass the content safety filter and the redaction, and the new route is on the privacy test's list.
- No email address is asked for before a town is known.

## Verification

- 408 web tests and 201 API tests with today's `main`; 94 web tests on the last change; type check clean.
- At 320, 390, 768 and 1440 px: no sideways scroll, no console errors. The first decision is on the first screen.
- The count on the card equals the count on the page it opens: 2,297 speakers at 149 local governments.
