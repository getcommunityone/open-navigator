---
title: Take action
description: The actions at the end of a story that are counted as key events, starting with Add to calendar and Send to someone on every upcoming meeting (#2305, #2353).
sidebar_label: Take action
---

# Take action

The site's goal is the key events in [Site goal and conversion funnel](./site-goal-conversion-funnel.md) (#2346). The event names
below are action codes: Google Analytics receives them as `take_action` or `share_action`, with the code in `content_type` (#4121).
Every action has two versions: one the reader takes for themselves, and the same action sent to someone they're helping,
such as a parent, a partner or a neighbour. This page defines each action, its wording and the event it fires.

## Meetings: Add to calendar and Send to someone (#2353)

Every upcoming item shows both actions: a meeting, a public hearing, a comment deadline, a scheduled bill action or a
nonprofit event. They appear in "What you can do" (`NextStepsPanel`) and on a story's Coming up screen (`UpcomingPanel`).
The component is `web_app/src/components/actions/MeetingActions.tsx`. The wording comes from
`web_app/src/utils/actionScripts.ts`, and the events from `web_app/src/utils/meetingActionEvents.ts`.

| Control | What it does | Event |
| --- | --- | --- |
| Add to calendar → Google Calendar | Opens Google's add-event page, prefilled | `add_<kind>` |
| Add to calendar → Apple or Outlook | Downloads a one-event `.ics` file | `add_<kind>` |
| Send to someone (opening it) | Shows the ways to send | `select_content`, `content_type=action_open`, `item_id=meeting` (funnel step 3) |
| Text it | Opens the phone's messages app with the message filled in. The reader picks who. | `share_<kind>` with `method=text`, and `send_text` with `content_type=<kind>` |
| Voice message script → Copy the script | A script to read aloud or leave as a voicemail | `share_<kind>`, `method=voice_script` |
| Copy the message | Copies the text message | `share_<kind>`, `method=copy` |
| Share… | The device's share sheet, where the browser has one | `share_<kind>`, `method=native` (only when the share went through) |

`<kind>` comes from `meetingConversion(kind)`. A meeting is `local_gov_meeting`, a hearing is `public_hearing`, a deadline
is `comment_deadline`, a bill action is `state_bill_action` and an event is `nonprofit_event`. An event counts as
`local_shelter_meeting` only when its host is on the served shelter list (#2285). That link lands with the shelter action,
so until then every event counts as a nonprofit event. Conferences (`add_conference`, `share_conference`) come with the
conference list's own actions.

### The words

Every value comes from the upcoming record: title (or body, or kind), date, time when recorded, location, place and the
source link. A missing field is left out, never filled in.

- **Text message:** the name, the date and time, the place, why it is listed, and the link. Why it is listed follows the
  record. Where an agenda or notice names the topic, it says "It's about data centers." Where the place only discussed
  the topic before and the agenda isn't posted yet, it says "Data centers came up here before; the agenda isn't posted yet."
- **Voice script:** the same facts in speech, with no link to read out: "Hi, it's me. I wanted to let you know there's a
  meeting where data centers could come up on Mon, Dec 7, 2026, at Madison County, MS…"
- **Calendar:** a timed event at the recorded clock time, in the meeting's local time. No end time is recorded, so none is
  invented: the event starts and ends at the same time. With no recorded time, it is an all-day event. A tentative date is
  marked `STATUS:TENTATIVE`.

### Privacy

Nothing is sent from the site. The reader's own phone, calendar or clipboard does the sending. We never ask for, see or
store a phone number or a message, and events carry only short codes (`cleanParams` in `analytics.ts`).

## Contact your officials (#2360)

On a town's story end ("What you can do", when a city is in scope), "Contact your officials" lists up to three of the
town's current local officials who have an official phone or email on record, mayor first. They come from
`GET /api/officials/contacts?state=&city=`, which reads `public.contact_official` (`office` `government` or
`executive`, current, with a phone or email). State legislators aren't listed: which one is yours depends on your
address, and we don't ask for it. The component is `web_app/src/components/actions/OfficialActions.tsx`, the wording is
in `web_app/src/utils/officialScripts.ts`, and the events are in `web_app/src/utils/officialActionEvents.ts`.

| Control | What it does | Event |
| --- | --- | --- |
| Call (opening it) | Shows the call script and the number | `select_content`, `content_type=action_open`, `item_id=representative` |
| Call → Call (number) | Opens the phone's dialer (`tel:`) | `call_representative`, `level=local` |
| Email → Write the email | Opens the mail app with a draft (`mailto:`) to the official address | `email_representative`, `level=local` |
| Send to someone → Text it / Voice script / Copy / Share… | Who to contact and how, for someone you're helping | `share_representative` with `method`. Text also fires `send_text` with `content_type=representative` |

- **Call script:** "Hello, my name is [your name] and I live in Tuscaloosa. I'm calling Mayor … about data centers.
  I'd like to know where the mayor stands, and when it will come up at a public meeting. [Say in a sentence what you'd
  like them to do.] Thank you for your time." The brackets are for the reader to fill in. We never fill them for the reader.
- **Email draft:** the subject is "Data centers in Tuscaloosa", and the body asks where they stand and when it will be
  discussed, with brackets to fill in.
- Only the official contact the source publishes is shown, never a personal address. A Call or Email button appears
  only when that contact is on record. With none on record, the section says so.
- **Where the contacts come from** (owner, 2026-12-07, #2363): the public `contact_official` view serves current
  officials' email and phone from OpenStates (state legislators and some mayors), the government's own directory pages,
  or the curated override seed (with the page each email was copied from). A former official's contacts, and any
  personal mailbox (a free-mail domain such as Gmail or Yahoo), are blank in public. The rule is in
  `publish_public_serving.sql` (`projections['contact_official']`) and tested in `tests/test_api_official_contacts.py`.
- **County, town and school-board officials** (#2480): `contact_official` also holds CivicPatch / CivicMirror Civic-Data
  officeholders (`id = 'civicpatch:<membership_id>'`; `office` is `county`, `government` or `school_board`). Counties
  are read at `GET /api/officials/county-contacts?state=&county=`, cities still at `/api/officials/contacts`. Few records
  carry a phone or email, and the list leaves out anyone without one. Many records are machine-extracted, and Texas
  county officers are the 2024 election winners, not a checked 2026 incumbent. See
  [CivicPatch Civic-Data](../data-sources/civicpatch.md).
- **Call city hall** (#2481): `/api/officials/contacts` also returns `office_contact` (`phone`, `email`, `source_url`):
  the place's general office, read from `public.jurisdiction_contact` (one row per `jurisdiction_id`). It matches the
  city or town whose name is the city as given or `<city> city|town|village`, and answers `null` when the place has no
  row, when two places share the name in the state, or while the relation isn't published. When no official has a
  direct line, the list shows "Call [city] city hall" and "Email [city] city hall" with the source link
  (`OfficeContactLine` in `OfficialActions.tsx`). With no `office_contact` it shows nothing more. The
  `jurisdiction_contact` mart (dbt, `models/marts/jurisdiction_contact.sql`) has one row per `jurisdiction_id`
  (primary key, foreign key to `jurisdictions`) with `phone`, `email`, `source_url`, `source_name`, `as_of` (a date),
  `state_code` and `state`. It is built from the state municipal leagues' city directories
  (`bronze_jurisdictions_municipalities_league`) and has no row when a place lists neither a phone nor an email. A league
  row is matched to a municipality or township by census GEOID, else by exact normalized name inside the state. A name
  shared by two places in a state, or two league rows for one place, yields no row. Still to come: league mayors in
  `contact_official`.
- The reader contacts the official from their own phone or mail app. The site never contacts anyone (AGENTS.md "Contact").

## Help listings: Call and Send to someone (#2367)

Each listing under "Find local help" on a place page (`homeless_resource`, #2314) has the same two controls as an official:
`HelpActions.tsx`, with words from `utils/helpScripts.ts`.

| Control | What it does | Event |
| --- | --- | --- |
| Call or Send to someone (opening it) | Shows the call script, or the ways to send | `select_content`, `content_type=action_open`, `item_id=shelter` or `health_center` |
| Call → Call (number), or the listed number itself | Opens the phone's dialer (`tel:`) | `contact_shelter`, or `call_health_center` under the Health care tag, with `method=tel` |
| Send to someone → Text it / Voice script / Copy / Share… | The name, number and where, for someone you're helping | `share_shelter` or `share_health_center` with `method`. Text also fires `send_text` with `content_type=shelter` or `health_center` |

- **Call script:** what to confirm before going. For a shelter: room tonight, what to bring, a time to arrive by. For a
  health center: "I'd like to book a visit", then new patients, no insurance or a sliding fee, what to bring to the
  first visit (#2306).
- **Health centers** show "Source: HRSA Data Warehouse, as of [date]. Call to confirm hours." The site never says a
  visit is booked; the reader books it on the call.
- **Text:** name, phone, address and city, website, and "Call first to check they can help". A domestic violence
  shelter's address is withheld by the record (`location_withheld`), so the text and voice script never include it.
- Call appears only when the listing has a number to dial.

## Book a health appointment (#2375)

The Access to health care story's "What you can do" screen ends with **Book a health appointment**
(`components/actions/BookHealthAppointment.tsx`, helpers in `utils/bookHealth.ts`):

- The reader types a ZIP code (5 digits, or ZIP+4). The site asks `GET /api/health-centers/nearby?zip=&limit=3` and
  lists the 3 nearest health centers, nearest first, with distance, address (never a withheld one), the "Inside" line
  and the phone. Each row has the same Call and Send to someone actions as a help listing (above), under the Health care
  tag, so the call script asks to book a visit.
- **Privacy.** The ZIP stays in the component's state: never in the page address, browser storage or analytics, and the
  route never logs it or puts it on a span (AGENTS.md, "Our users' data"). The form says "Used for this search only".
- **No guessing.** An invalid ZIP asks for 5 digits. A ZIP the gazetteer doesn't list shows the route's note. Until
  `public.zip_centroid` is published the route answers `available: false` and the section says searching by ZIP isn't
  available yet, with 211 as the way to find care. The site never says a visit is booked.

## The $1 a year ask, after the action (#4224)

Once a meeting action or a call or email to an official succeeds, one small card asks "Did this help?" and offers **Give $1 a
year**, **Use PayPal** and **Not now**. It never shows before the action, and at most once per visit. A
"Not now" is kept for 90 days. The wording, the two
payment pages and what isn't counted yet are in [Donations](./donations.md).

## Add to your phone (#2367)

At the end of "What you can do", next to Find your town:

- Where the browser offers an install prompt (Chrome, Edge, Samsung Internet on Android, desktop Chrome), the button
  shows that prompt. `lib/installPrompt.ts` keeps it from page load, because the browser fires it once, early.
- On an iPhone or iPad, which has no prompt, the button shows the steps: Share, then "Add to Home Screen".
- Once the site runs as the installed app, the button is hidden.
- Installing fires `add_to_home_screen` (the `appinstalled` event, #2323).
- The app's name in the manifest (`vite-plugin-pwa`, `vite.config.ts`) is "CommunityOne Navigator".

## Add to your AI assistant (#2307)

At the end of "What you can do", after Add to your phone, and on the Developers page: the reader picks their app
(Claude, ChatGPT, Claude Code, Codex, or Cursor, VS Code and others) and copies one line to connect the MCP server.
The steps are built by `utils/aiAssistant.ts`.

- **Hidden until live.** The button shows only when the build sets `VITE_MCP_URL` to an https address. Nothing sets
  it until the owner deploys the hosted server.
- Opening it fires `select_content` (`action_open`, `item_id=ai_assistant`). Copying fires `add_ai_assistant` with
  the app as `method`.
- Reader steps and the go-live checklist: [Add CommunityOne Navigator to your AI assistant](../integrations/mcp-server.md).

## Still to come under #2305

