---
title: Home, decisions first
description: Home is short until a town is known, then opens on decisions with the next meetings and the weekly email beside them; one list of topics names each decision and filters the feed.
---

# Home, decisions first

29 December 2026. Issue [#5566](https://github.com/getcommunityone/open-navigator/issues/5566). The owner compared the site
with the newest prototypes (ChatGPT version 16, Claude version 63, Gemini version 2.8) and said features were missing and
Home was too long. This page says what Home is now. Where the
[top navigation decision](./top-navigation-decision.md) says something else about Home, this page stands.

## Three shapes

| Who | What Home is |
| --- | --- |
| No town known | The picture card (heading, one line, search, **Get weekly email**, **See a sample**), **What people are talking about**, three quote cards, then Reels, Maps and Weekly email. A link to recent decisions across the U.S. is the last line. |
| A town known, picked or signed in | Topic buttons and decision cards. Beside them: next public meetings, the weekly email, my towns, shortcuts, topics. The quotes and the three tiles come after the feed. |
| National, picked on purpose | The same page for the whole country, labelled National. |

- `homeShape` in `web_app/src/utils/feed.ts` chooses the shape.
- On a phone the weekly email, the next meeting and the Reels strip come right after the first decision.
- We never ask for an email address before a town is known. **Get weekly email** opens the town picker. After a pick, Home
  opens at the weekly email box for that town. Where sign-up by email isn't open, the box says so in one line.

## Topics

`api/decision_topics.py` holds the one list: 12 short names with plain keyword rules over `primary_theme`. The label on a
card and the filter both read it, so a button can't show a card with another label. On 29 December 2026 the rules named
12,488 of the 12,840 decisions we hold (97.3%). The rest have no label. The buttons are in the list's own order. It is not a
ranking, and nothing is called rising.

## What the API gives

| Request | What it adds |
| --- | --- |
| `GET /api/meetings` | `lead_decision.topic_label` and `lead_decision.start_seconds` (from `decision_clip`). Filters `topic`, `decided` and `split` (a No vote on record). `sort=places` gives each place's newest first. |
| `GET /api/meetings/topics` | The topics with a decision on record, for the country, a state, a city or one `jurisdiction_id`. |
| `GET /api/meetings/upcoming` | Meetings to come from `public.upcoming_meeting`: place, title, date, time when we have it, agenda link. For one town it has the same total as the town's Meetings tab. |

All three pass through `redact_response`.

## Choices

- **Each place's newest first.** The National and state lists use `sort=places`, and say so in a line. With the newest first,
  one busy town filled the whole first page.
- **Split votes** replaces "Disputed decisions" on Home. It means one thing: at least one No vote on record. The old
  address `?feed=contested` opens it.
- **Followed topics stay in the reader's towns.** The country's meetings on those topics are under National, **Topics you
  follow**.
- **Result badges** have one look for every result, and the word is always there. "Not stated" and the like get no badge.
- **Watch at 7:26** shows only when we hold the moment. Otherwise the button says **Watch meeting**.
- **A card with no recording** shows the town's own photo with its credit, or a drawing marked as an illustration.
- **The count in What people are talking about** is the data center topic page's own count, from the same request. It opens
  `/what-people-say` once that page is on the site ([#5567](https://github.com/getcommunityone/open-navigator/issues/5567)),
  and the quotes on Home until then.

## Where the parts that left Home are

| Was on Home | Now |
| --- | --- |
| How it works (`/#how-it-works`) | `/how-it-works`, also linked under the feed |
| Our mission (`/#impact`) and the strategic plan | `/about#impact` and `/about` |
| The search section (`/#search`, `/?q=`) | `/search`, with the same words and place |
| Government spending | Beside the feed only, not before a town is known |
| Where your taxes go (the card) | A shortcut beside the feed |
| Saved decisions (in the towns card) | A shortcut beside the feed |

Old addresses still work: `web_app/src/utils/homeSections.ts` sends each one on.

## Code and tests

`web_app/src/pages/HomeV9.tsx`, `web_app/src/components/feed/` (`HomeFeed`, `Feed`, `FeedPostCard`, `NextMeetings`, `WeeklyBox`,
`FeedRails`), `web_app/src/components/home/` (`HomeHero`, `HomeTalking`, `HomeQuotes`, `HomeTiles`),
`api/routes/meeting_browse.py`, `api/routes/next_meetings.py`. Each has its test beside it, and the API's are
`tests/test_api_home_decisions_5566.py` and `tests/test_api_next_meetings_5566.py`.
