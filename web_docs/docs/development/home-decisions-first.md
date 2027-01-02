---
title: Home, decisions first
description: Home is short until a town is known, then opens on decisions with the next meetings and the weekly email beside them; one list of topics names each decision and filters the feed.
---

# Home, decisions first

29 December 2026. Issue [#5566](https://github.com/getcommunityone/open-navigator/issues/5566). The owner compared the site
with the newest prototypes and said features were missing and Home was too long. The prototypes changed twice that day, and
the issue with them: Home now follows ChatGPT version 19, Claude version 64 and Gemini version 2.10. This page says what Home is
now. Where the [top navigation decision](./top-navigation-decision.md) says something else about Home, this page stands.

## Three shapes

| Who | What Home is |
| --- | --- |
| No town known | The picture card (heading, one line, search, **Get weekly email**, **See a sample**), **What people are talking about** with a picture card for each topic that asks a question, picture tiles for Reels and Maps, and one quiet link to decisions across the U.S. (#5764). |
| A town known, picked or signed in | Topic buttons and decision cards. Beside them: next public meetings, the weekly email, my towns, shortcuts, topics. The quotes and the three tiles come after the feed. |
| Everyone's decisions, picked on purpose (`?scope=national`) | The same page for the whole country. A reader with no town reads **National** and has the two tabs. A reader with a town reads **Everywhere**, with **Back to** their town over the list. |

- `homeShape` in `web_app/src/utils/feed.ts` chooses the shape.
- On a phone the weekly email, the next meeting and the Reels strip come right after the first decision, and how the town's
  officials voted after the second (#5633).
- **The Reels tile for a reader with no town** has one fixed picture, the Bartow, Florida city commission from its own
  recording, picked by eye. The newest clip's picture could carry a broadcaster's "LIVE" badge or cut off a head (#5764).
- **The topic cards' pictures** are stills from public meetings where the topic came up (#5771, `topicStills.ts`), picked by eye:
  officials at their table, no resident as the subject, no broadcaster's badge. A line under the cards names the places. A
  topic with no chosen still keeps its illustration and its AI credit.
- **The quiet link** isn't in the prototypes. It is there because a reader with no town has no other link to the whole
  country's decisions.
- **What people are talking about** lists up to six topics (`TALKING_TOPICS`): data centers, license plate cameras, short-term
  rentals, gun control, pickleball and water fluoridation. One shows only when it is switched on in the topic catalog, so it
  has a page and real meetings. Today that is the first three. No topic has a count beside it.

**No National for a reader with a town** (owner, 29 December 2026, #5637): it was confusing beside their own town. The tabs are
gone for them, on Home and on [Reels](./reels-design.md). One quiet link at the end of their list, **Decisions from
everywhere**, keeps the whole country's lists in reach (`Feed.tsx`).

## Local first: 30 December 2026 (#5633)

Feedback on the prototypes asked for more on local decisions and on how a reader's own officials vote, and less that is
regional or national ([#5633](https://github.com/getcommunityone/open-navigator/issues/5633)). For a reader with a town:

- **How your officials voted** is on Home and on the town's front page: the first two votes of the Government tab's list
  (split votes first), with every member's own vote and a link to all of them. On a computer it is beside the feed, under
  the next meetings; on a phone it comes after the second decision. It is the list's own town, so a list of a whole state
  or the country has none, and neither does a town whose votes we don't hold. See [How officials voted](./officials-votes.md).
- **What people say at meetings** has the reader's state's own speakers, and its label, count and link name that state. A
  state with no topic that has both sides on record gets the whole country's, labelled National. The API says which it was
  (`state_code`), and the page follows the answer, never the request.
- **What people are talking about**, between two decisions, counts the reader's town, its county and its school boards, and
  names the town (#5831). With no speaker on record there it isn't shown: it never widens to the state or the country. On a
  state's address it counts that state, or the whole country when the state has no speaker on record. See
  [A town's page](./what-people-say-page.md#a-towns-page-5831).
- **Maps** opens on local issues: see [The Maps tab opens the map](./top-navigation-decision.md#the-maps-tab-opens-the-map-5505).
- **On a phone, a town's own news and dates come before its state's bills.** The laws and bills are last of the three.

In `web_app/src/utils/feed.ts`, `homeState` gives the state for the quotes and `talkingAbout` the place for the count of
speakers. On National, and with no town, both give the whole country.

## My block is for signed-in readers only: 2 January 2027 (#6101)

The owner: "when I sign out I should not see My block". This ends the signed-out tab of
[#5960](https://github.com/getcommunityone/open-navigator/issues/5960). Don't bring it back without the owner's word.

- Signed out, Home has no **My block** tab, and a reader with a town sees that town's list with no tabs over it.
- `/?scope=block` shows a signed-out reader the same page as `/` (`withoutBlock` in `web_app/src/utils/feed.ts`), so signing out
  on My block leaves it at once.
- Reels follows the same rule ([My block in Reels](./reels-design.md#my-block)).
- `/near-home` still gives a one-time look to a reader who goes there, signed in or not.

## My block opens first: 1 January 2027 (#6054)

The owner: "this should be default tab when logged in but it is really slow". For a signed-in reader with a town and a saved
neighborhood, Home's plain address (`/`) opens on **My block**. Their towns' list is one press away, on its own address,
`/?scope=towns`, and its filters stay there.

- With no neighborhood saved, or when it can't be read, Home opens on the towns' list, with My block beside it.
- With none saved, a signed-in reader is asked for it over that list: "Set up My block", with one button to `/near-home`
  ([#6103](https://github.com/getcommunityone/open-navigator/issues/6103)). There, **Save as My block** is right under the answer.
- **Reels does the same** (owner, 2 January 2027: "my block is supposed to be the default location when signed in"). See
  [Clips near the reader](./reels-design.md#clips-near-the-reader).
- Picking a town in the header while Home is open shows that town's list.
- A place, National, a topic or a filter in the address still wins.
- "What is around your block" is drawn as soon as the saved area is known. The decisions come in under it. Before, both waited
  for the list of officials whose names may be shown in full, which the API builds again after each start and data change. That
  list now takes 2.0 seconds of processor time, not 7.4, for the same 69,557 names and 11,760 places.

## My block: 31 December 2026 (#5624)

A signed-in reader with a town has a **My block** tab beside it (`/?scope=block`,
[#5624](https://github.com/getcommunityone/open-navigator/issues/5624)). It lists the newest decisions on record around the
neighborhood saved with their account, and says how far that reaches ("within a mile of the middle of your neighborhood").

- The saved neighborhood is read from the account (`GET /api/me/neighborhood`). It is never in the address, browser storage or a
  log. Only the Census block group is kept, never a street address.
- With none saved, it offers to choose one, and says what is kept first. With no decisions there, it says so and links to the
  town's. It never fills in with another place's.
- **Watch Reels near you** opens the same neighborhood in [Reels](./reels-design.md#my-block).
- Signed out, there is no My block ([#6101](https://github.com/getcommunityone/open-navigator/issues/6101)).

## Fewer filters, no dead end: 30 December 2026 (#5798)

- **No meeting on record.** The next meetings' card says so in one line and goes last, under the weekly email, which stands second
  beside the feed so its button is on the first screen (#5861). Its one link
  is the town's own schedule (`participation.meetings_page_url` in `GET /api/places/{id}/upcoming-meetings`), else the town's
  Meetings page.
- **One row of topic buttons** on a computer: All, Split votes and three topics, then **More topics** (`TOP_TOPICS`).
- **On a phone** (31 December 2026, #5863, #5960): All and the topic picked, each whole, then **More topics**, which holds Split
  votes (owner: it doesn't need to be at the top on a phone). Until then
  the row scrolled sideways and was cut through a word. A headline over 90 letters is one size smaller, in the same words, and
  the summary has two lines, so the weekly email's button is nearer the first screen. The card says the email is free.
- **"Because you follow Tuscaloosa"** is on a card only when the list has more than one town. With one, the heading names it.

## How much is on record: 30 December 2026 (#5815)

Before a town is known, three figures sit under the question on Home, in place of a sentence about the site: local
governments, meeting transcripts and local officials. The same figures open the Places page (`/jurisdictions`), with the number
of each kind of government.

- Both pages draw `components/record/RecordTotals.tsx`, from `GET /api/coverage/totals`, so they always agree.
- **Governments** have at least one meeting on record in `meeting_source_map` or `place_platform_meeting`. This is more than the
  governments behind a story, which need a transcript.
- **Transcripts** are the same query as `GET /api/coverage/recorded-meetings`. **Officials** follow `coverage_daily`'s
  `officials_local`.
- On a phone the labels lose "local" and "meeting" to fit, except **local officials**
  ([#5888](https://github.com/getcommunityone/open-navigator/issues/5888)): the **Officials** button under the search bar has a
  larger number, because it counts every office on record, state legislators included.
- A figure we can't read is left out, never shown as zero. The ⓘ says what each one counts.
- The kinds are plain words, not buttons: the page's own list also holds places with no meeting on record, so a button's number
  would not match the list it opened.

## The weekly email is one button

We never ask for an email address before a town is known and the reader has pressed the button (`WeeklyBox.tsx`).

| Reader | The button |
| --- | --- |
| No town | **Get weekly email** opens the town picker. After a pick, Home opens at that town's box, at the next step. |
| Signed out | **Get weekly email** opens the sign-up step, which asks for the address. Where sign-up by email isn't open, one line says so, with **Sign in to get it**. |
| Signed in | **Turn on** or **Turn off**, in one press. The box says which address it goes to. Turning it on also follows the town, and the box says so first. |
| Signed in, all our email stopped | No button: a line says nothing is sent, with a link to Settings. |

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
| `GET /api/meetings/next` | (At `/api/meetings/upcoming` until [#5596](./meetings-page.md).) Meetings to come from `public.upcoming_meeting`: place, title, date, time when we have it, agenda link. Days the offices are closed, news releases and bid openings are left out, and a meeting two calendars list shows once. For one town the total is the town page's own, which counts every entry. |

All three pass through `redact_response`.

## Choices

- **Each place's newest first.** The National and state lists use `sort=places`, and say so in a line. With the newest first,
  one busy town filled the whole first page.
- **Split votes** replaces "Disputed decisions" on Home. It means one thing: at least one No vote on record. The old
  address `?feed=contested` opens it.
- **Followed topics stay in the reader's towns.** The country's meetings on those topics are in everyone's list, **Topics you
  follow**.
- **Result badges** use the site's result colours (`TONE_CLASS`), the same as Reels and a decision's page, and the word is
  always there. Until 31 December 2026 every result had one colour, so "Denied" looked like "Approved" (#5861). "Not stated"
  and the like get no badge.
- **Watch at 7:26** shows only when we hold the moment. Otherwise the button says **Watch meeting**.
- **A card with no recording** shows the town's own photo with its credit, or a drawing marked as an illustration.
- **The count in What people are talking about** is the count of the page it opens, `/what-people-say`
  ([What people are talking about](./what-people-say-page.md)), from the same request.
- **Only a government's decision leads a card.** A town's channel also carries church services, ball games and history talks, and
  our reading filed 21 of them as decisions. `_CAN_LEAD` in `api/routes/meeting_browse.py` leaves them out.
- **A card names the town its link opens**, in the place table's words. A recording's channel can leave the town out.
- **A headline is lower-cased only when all of it can be.** Otherwise it stays as recorded.
- **My towns never waits for a followed topic.** A topic's search can take seconds, so the towns' decisions show first and the
  topic's meetings join them.

## Where the parts that left Home are

| Was on Home | Now |
| --- | --- |
| How it works (`/#how-it-works`) | `/about`, Our mission (#5845) |
| Our mission (`/#impact`) and the strategic plan | `/about#impact` and `/about` |
| The search section (`/#search`, `/?q=`) | `/search`, with the same words and place |
| Government spending | Beside the feed only, not before a town is known |
| The quotes (`/#quotes`) and the three picture tiles | After the feed. With no town known, `/#quotes` opens `/what-people-say` |
| Where your taxes go (the card) | A shortcut beside the feed |
| Saved decisions (in the towns card) | A shortcut beside the feed |

Old addresses still work: `web_app/src/utils/homeSections.ts` sends each one on.

## Code and tests

`web_app/src/pages/HomeV9.tsx`, `web_app/src/components/feed/` (`HomeFeed`, `Feed`, `FeedPostCard`, `NextMeetings`, `WeeklyBox`,
`FeedRails`), `web_app/src/components/home/` (`HomeHero`, `HomeTalking`, `HomeQuotes`, `HomeTiles`),
`api/routes/meeting_browse.py`, `api/routes/next_meetings.py`. Each has its test beside it, and the API's are
`tests/test_api_home_decisions_5566.py` and `tests/test_api_next_meetings_5566.py`.
