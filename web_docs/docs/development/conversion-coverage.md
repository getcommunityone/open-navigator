---
title: Conversion coverage
description: Every page type, the action it leads to, the event it sends, and whether a real browser has walked the visitor's journey to it (#4392).
sidebar_label: Conversion coverage
---

# Conversion coverage

The site succeeds when people act ([Site goal and conversion funnel](./site-goal-conversion-funnel.md)). This page lists
each kind of page, the action it leads to and the analytics event that counts it, and says whether a real browser has
walked a visitor to that action. A component or a route that exists doesn't count. Only a journey that a test walks
through does.

The journeys are in `web_app/e2e/journeys.e2e.ts` (#4392). How to run them is under
[Accessibility: Running the checks](./accessibility.md#running-the-checks).

- ✅ built, and a browser journey reaches and presses the action
- 🟡 built, but checked only in part (the action is reached and not pressed, or a stand-in answer replaces a service
  this machine doesn't have)
- ⬜ not built yet
- 🔴 built and broken

## The matrix

| Page or record | URL | The visitor wants to | Main action | Second action | Event | Sign-in | Built | Tested |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Home | `/` | see what's happening in their town | Find your town (ZIP) | Data stories | `select_content` | no | ✅ | ✅ journeys 01, 14 |
| Town front page | `/jurisdiction/[id]` | follow their town | Get Our Town Weekly | Follow, Get alerts | `newsletter_signup_started`, `subscribe_town_newsletter` | no | ✅ | 🟡 07: the sign-up answer is a stand-in, as this machine has no email settings |
| Town meetings | `/jurisdiction/[id]/meetings` | go to the next meeting | Add to calendar | Send to someone | `take_action`, `add_to_calendar`, `share_action` | no | ✅ (#4400) | ✅ 02, 03 |
| Town government | `/jurisdiction/[id]/government` | contact an official | Email or call an official | Send to someone | `select_content`, `take_action`, `email_official`, `call_official` | no | ✅ | ✅ 04 |
| Town money | `/jurisdiction/[id]/money` | see where taxes go | read the budget | $1 a year gift | `donate_start` | no | ✅ | 🟡 09 reaches the page; the gift isn't pressed |
| Little coverage | `/jurisdiction/[id]` (e.g. Banks, AL) | still find a next step | Get Our Town Weekly | Follow | as on the town front page | no | ✅ | ✅ 15 |
| Decision | `/decisions/[id]` | act on what was decided | Contact your officials | weekly email | `action_shown`, `action_clicked`, `take_action` | no | ✅ | 🟡 13 reaches "What you can do"; the contact isn't pressed |
| Meeting | `/meetings/[id]` | act on a meeting | Add to calendar (ahead) or contact officials (past) | weekly email | `take_action`, `add_to_calendar` | no | ✅ | 🟡 checked by hand at 390 px; not in the suite |
| State bill | `/bills/[id]` | reach a state legislator | Find your state legislators | Follow the topic | `take_action` | no | ✅ | 🟡 checked by hand at 390 px |
| Topic, question | `/topics/[id]` | follow an issue | Follow the topic | weekly email | `follow` | yes | ✅ | 🟡 06 shows the sign-in choice; the follow needs a real sign-in (API tests cover it) |
| Data story | `/stories/[topic]/[state]?county=[FIPS]` | understand and share | Share this view | What you can do | `story_started`, `story_completed`, `share` | no | ✅ | ✅ 05, 12 (the shared link keeps the county) |
| Nonprofit | `/nonprofits` → `/organizations/[id]` | give to a local group | Give | none | `donate_start` | no | ✅ (#4409) | 🟡 10: giving is off on this machine, so it is switched on for the test, and Give isn't pressed |
| Near my home | `/near-home` | find help nearby | Call or get directions | weekly email | `contact_shelter`, `call_health_center` | no | ✅ | 🟡 11 finds help by ZIP; call isn't pressed |
| Search | `/search?q=` | find a record | open a result | filters | `select_content` | no | ✅ | ✅ 13 |
| Weekly email, unsubscribe | `/unsubscribe` | stop or change email | Unsubscribe | none | `unsubscribe` | no | ✅ | 🟡 08 with a bad link only: a real link needs a real email |
| Phone, every main action | the town pages at 390 px | act on a phone | as each page | | | | ✅ | ✅ 16 |
| Alerts on a person, an election or one meeting | | hear when something changes | Set an alert | | `set_alert` | yes | ⬜ (#2896) | ⬜ |
| Council districts, stations, schools on the map | | see their own district | | | | | ⬜ (#4218, #4220, #4222) | ⬜ |
| Sign up, sign in | Register/Login in the header | keep follows and alerts | Sign in | | `sign_up`, `login` | | ✅ | 🟡 needs a real sign-in; the return is covered by unit tests |

## The journeys

Last full run: 17 December 2026, a production build on this machine against the local API and warehouse, at 390 and
1280 px. 45 passed, 1 skipped (journey 16 is for phones only). The events column is what the page itself queued for Google
Analytics. The test turns analytics on in its own browser, blocks every request to Google, and reads the queue, so nothing
reaches Google.

| # | Journey | Result | Events seen |
| --- | --- | --- | --- |
| 01 | A first-time visitor finds their town by ZIP | ✅ | `select_content` |
| 02 | A resident finds the next council meeting | ✅ | none (reading only) |
| 03 | A resident adds a meeting to their calendar (downloads the `.ics` file) | ✅ | `take_action`, `add_to_calendar` |
| 04 | A resident contacts their representative ("Write the email") | ✅ | `select_content`, `take_action`, `email_official` |
| 05 | A visitor finds a local data center proposal | ✅ | `select_content`, `story_started` |
| 06 | A visitor follows an issue, signed out | 🟡 | the sign-in choice appears |
| 07 | A visitor asks for Our Town Weekly without an account | 🟡 | `newsletter_signup_started`, `action_shown` |
| 08 | A subscriber unsubscribes | 🟡 | a bad link gets a plain message |
| 09 | A visitor finds where their taxes go | ✅ | none (reading only) |
| 10 | A visitor finds a nonprofit and reaches Give | 🟡 | Give shown, not pressed |
| 11 | A visitor finds help near home by ZIP | ✅ | none (reading only) |
| 12 | A visitor shares a county story | ✅ | `story_started`, `share` |
| 13 | A visitor searches for a decision and reaches what to do | ✅ | none until an action is pressed |
| 14 | A returning visitor sees their town in the header | ✅ | `select_content` |
| 15 | A visitor sees a town with little coverage and still has a next step | ✅ | none |
| 16 | A phone visitor reaches each main action, each at least 24 px tall | ✅ | none |

Every journey also checks that the page doesn't scroll sideways. A width check loads the home page, a town's front,
Government and Money tabs, Near my home, a data story and search at 320, 375, 390, 768, 1024 and 1440 px. axe (WCAG 2.2 AA,
serious and critical) runs on the same pages at 390 px. All pass.

## What the journeys found and fixed

- A town's Meetings tab had no meetings ahead and no calendar button: **Coming up**, from the posted calendars (#4400).
- The nonprofit search didn't link to our organization page, so Give couldn't be reached from a search (#4409).
- A shared data story link dropped `?county=` (#4392).
- The header's home link and the map's DC and territory pills had names that didn't start with their visible text
  (WCAG 2.5.3, the axe rule `label-content-name-mismatch`). That failed on every page (#4392).
- A town's "Get alerts" link was too small to tap on a phone (#4392).

## Not covered, and why

- **No real email, donation or sign-in.** Tests never send email or money, and never create an account. Where this machine
  lacks the service (email settings, the giving switch, the signing key for unsubscribe links), the test replaces that one
  answer and says so in its note.
- **A decision card in search results** opens by click or Enter but isn't a plain link, so it can't be opened in a new tab.
  The decision's own page has a normal address that can be shared.
- **Search speed** depends on the database. Locally it answered in about 3 seconds. Fewer queries per search is #4139.
