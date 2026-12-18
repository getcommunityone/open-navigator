---
title: Analytics events and conversions
sidebar_label: Analytics events
description: The Google Analytics 4 events the site sends, their parameters, which are conversions, and what is never sent.
---

# Analytics events and conversions (#2323)

The site's goal is these key events, read as a funnel from a visit to an action: see
[Site goal and conversion funnel](./site-goal-conversion-funnel.md) (#2346).

The site reports what readers do to Google Analytics 4 (property `G-5EQV815915`), so the actions on the site can be
measured as conversions. Every event goes through `track()` in `web_app/src/lib/analytics.ts`.

## When GA loads

`web_app/index.html` loads GA only when all of these hold:

- the site is on a real host, not `localhost`, `127.0.0.1` or `*.local`, so local runs and tests never send hits;
- the browser hasn't sent Do Not Track or Global Privacy Control (`navigator.globalPrivacyControl`).

Google Signals and ad personalisation are off. To check events, add `?ga_debug=1` to any page, on any host, and watch
**Admin → DebugView** in GA.

### Sign-in pages wait (#4306)

A finished sign-in comes back with the session token in the address, and GA sends the address it finds. So on that one
page `index.html` holds the GA script back (`window.__gaStart`) until the app has taken the token out of the address bar,
then loads it (`startHeldAnalytics()`). The `sign_up` or `login` event waits in the queue and goes out with the clean
address. Check it with `node web_app/e2e/sign-in-analytics.check.mjs`.

## What is never sent

`track()` accepts only the event names and parameter keys below. Each value is a short code: a topic slug, a two-letter
state, or an action name. Values with spaces, `@`, `+` or seven or more digits are dropped, so no message text, phone
number, email or address can go out by mistake (AGENTS.md, "Our users' data"). No URL on the site carries an address,
phone number or email.

## Events

### Conversions (key events)

**Decision (owner, 2026-12-16, [#4121](https://github.com/getcommunityone/open-navigator/issues/4121)):** one key event per kind of conversion, with the details as parameters. The main ones are
donations and the town newsletter. It replaces one name per action (2026-12-07), because Google allows only 30 key events
per property and that list had filled them.

| Key event | When | Parameters |
| --- | --- | --- |
| `donation_completed` | A donation made through Every.org after an action (#2348), or a completed Zeffy / PayPal gift to CommunityOne (#4234). Sent by the server from the matching webhook, through the Measurement Protocol. Needs `GA_MEASUREMENT_API_SECRET`. | `value`, `currency`, `content_type` (the action event, when known), `method` (`communityone`, `nonprofit`, `zeffy` or `paypal`), `topic`, `state_code` |
| `subscribe_town_newsletter` | The server says a place's weekly email was turned on (#3577): on a new place follow (alongside `follow`), from the email switch on the place page or in Settings → Following, or when a reader with no account confirms their address on `/newsletter/confirm` (#4251). Check it against `public.email_subscription_daily_count`. | none |
| `set_alert` | The server says an alert was turned on. Today only a topic's (#3578): on a new topic follow (alongside `follow`), or from the alerts switch. Counted in the same view. | `content_type` (`topic`; `place` and `person` once those alerts exist) |
| `follow` | A signed-in reader follows a place, a local leader or a topic (#3569). Only after the API confirms a new follow (`created: true`), never on the click. Check it against `public.follow_daily_count` ([Follows and subscriptions](./follows-and-subscriptions.md)). | `content_type` (`place`, `leader`, `topic`), `item_id` (the place's `jurisdiction_id` or topic slug; an official's id has a `/` and is dropped by `cleanParams`), `state_code` |
| `sign_up` | A reader signs in for the first time, creating an account (#2595). The API's OAuth callback says so in its redirect (`auth=sign_up`), and the app sends the event once, then removes the parameter. | `method` (the sign-in provider, such as `google`) |
| `take_action` | A reader does something for themselves. | `content_type` (the action's code, below), and that action's own parameters |
| `share_action` | A reader sends an action to someone they're helping: a parent, a partner or a friend. | `content_type` (the action's code, below), `method`: `text` (a prefilled text message), `voice_script` (a script to read or leave as a voicemail), `copy` or `native` (the device's share sheet) |

That is 7 key events. With GA's own `purchase`, 8 of 30 places are used.

#### Action codes

`track()` takes the code (`ConversionAction` in `analytics.ts`) and sends `take_action` or `share_action` with the code as
`content_type`. `donation_completed` uses the same codes for the action that prompted it. A new action needs nothing in GA.

| For yourself (`take_action`) | On behalf of someone (`share_action`) | When | Parameters |
| --- | --- | --- | --- |
| `add_local_gov_meeting` | `share_local_gov_meeting` | A city, county or school board meeting (upcoming `kind=meeting`), added to a calendar or sent to someone with its date, place and how to speak. | `topic`, `state_code`, `method` |
| `add_local_shelter_meeting` | `share_local_shelter_meeting` | A nonprofit event held by an organization in the served shelter and housing resources (#2285). | `topic`, `state_code`, `method` |
| `add_public_hearing` | `share_public_hearing` | A public hearing (`kind=hearing`). | `topic`, `state_code`, `method` |
| `add_comment_deadline` | `share_comment_deadline` | A public comment deadline (`kind=deadline`), as a calendar reminder. | `topic`, `state_code`, `method` |
| `add_state_bill_action` | `share_state_bill_action` | A scheduled action on a state bill (`kind=bill_action`), such as a committee hearing. | `topic`, `state_code`, `method` |
| `add_nonprofit_event` | `share_nonprofit_event` | Any other nonprofit event (`kind=event`). | `topic`, `state_code`, `method` |
| `add_conference` | `share_conference` | A conference from the topic's conference list. | `topic`, `method` |
| `call_representative`, `email_representative` | `share_representative` | Calling or emailing an elected official at their official contact, or sending someone the contact and a call script. | `topic`, `state_code`, `level`, `method` |
| `contact_shelter` | `share_shelter` | Calling or opening a shelter or housing resource, or sending it to someone. | `state_code`, `method` |
| `call_health_center` | `share_health_center` | Calling a health center to book a visit, or sending its number and a booking script. | `state_code`, `method` |
| `add_to_home_screen` | n/a | Adding the site to a phone (the browser's `appinstalled` event). | none |
| `add_ai_assistant` | — | Copying the steps to add the MCP server to an AI assistant (#2307). Shown only once the hosted address is live. | `method` (the app: `claude`, `chatgpt`, `claude_code`, `codex`, `other`) |
| `ask_city` | n/a | A reader opens a question to a city in their email, phone or clipboard (#4059, [Ask the city](./ask-the-city.md)). We can't see whether it was sent. | `topic`, `state_code`, `method` (`email`, `call`, `copy`) |
| `city_reply_sent` | n/a | A reader sends us the city's reply. Fired only after the API confirms it is stored. | `topic`, `state_code` |

A text also sends `send_text`, with its own `content_type` (the meeting kind, such as `local_gov_meeting`, or
`representative`, `shelter`, `health_center`). It is not a key event: the same text is already a `share_action` with
`method=text`. Never add the two together.

Funnel step 3 is `select_content` with `content_type=action_open` and `item_id` = the action family (`meeting`, `representative`).
The meeting code is picked by `meetingConversion(kind, isShelter)` in `analytics.ts`.

#### Reports across the change

Until the first deploy with #4121, the live site sent each action under its own name, and `subscribe` for follows, weekly
emails and alerts. That data stays in GA under the old names. To compare periods, add the old event name to the new event
with the same `content_type`. The `content_type` breakdown starts only when the dimension was registered (2026-12-16).

### Engagement (not conversions)

| Event | When | Parameters |
| --- | --- | --- |
| `select_content` | Starting a story (`content_type=story_start`), opening a state's story from the map (`story_from_map`), or following a way in from "What you can do" (`meeting_source`, `government`, `nonprofit`). | `content_type`, `item_id`, `topic`, `state_code` |
| `share` | Sharing a story through the share sheet, or copying its link. | `method`, `content_type` |
| `login` | An existing reader signs in, including linking another provider to their account (#2595). Only completed sign-ins count, so a failed or cancelled one sends nothing. | `method` (the sign-in provider) |
| `map_drill` | The map drilled into a state, opened on a county (`level` is `county`; the county itself isn't sent, #4254), or back out to the country. | `level`, `state_code` |
| `story_started` | A data story was opened (#4256). Once per story; changing its place or screen is the same story. | `topic` |
| `story_completed` | Its "What you can do" screen stayed open for a second (#4256). Once per story. | `topic` |
| `report_mistake` | A reader's report was saved (#4284). Never on the click, and never the words, the page or which record. | `record_type` (`meeting_summary`, `transcript`, `decision`, `chat_answer`, `page`), `content_type` (the kind of mistake) |
| `donate_start` | Opening a donate link after an action (#2348): Zeffy or PayPal for CommunityOne (#4224), Every.org for another nonprofit. | `content_type` (the action event), `method` (`communityone` or `nonprofit`), `topic`, `state_code` |
| `newsletter_signup_started` | A signed-out reader sent their address for a town's weekly email (#4251). No address and no place is sent. `subscribe_town_newsletter` follows only if they confirm, so the gap between the two is how many never press the link. |
| `action_shown` | A page's main action, or the weekly email box, stayed on the reader's screen for a second (#4253). Once per record. | `record_type`, `action_type`, `method` (`block` on the page, `bar` at the bottom of a phone) |
| `action_clicked` | The reader pressed a button or link in one of those actions (#4253). What came of it is the action's own event. | the same |
| `call_official`, `email_official`, `ask_city`, `add_to_calendar` | Sent beside `take_action`, right after it, so each kind of action has its own name (#4253). | the same as `take_action` |
| `donation_to_nonprofit`, `donation_to_communityone` | Sent by the server beside `donation_completed` (#4253), saying who received the gift. No amount, so summing `value` never counts a gift twice. | the same, without `value` and `currency` |
| `unsubscribe` | A reader stopped email from a stop link on `/unsubscribe`, after the API confirmed it (#3576), or turned a place's weekly email off with the switch on the place page or in Settings → Following, after the API said it changed (#3577), or turned a topic's alerts off with its switch, or stopped all email in Settings → Following (`all_email`), after the API said it changed (#3578). The page sends no automatic page view (the link's address carries a token), and it moves the token out of the address bar before anything is sent. | `content_type` (`weekly_email`, `topic_alert` or `all_email`); never an id, a token or an address |

**Record pages (#4210).** The decision, meeting, governing-body, question, topic-browse and organization pages end in one "What you can do" block, built from `RecordActions`. It reuses the controls that already count, so it adds no event and no name:

| Page | Offers | Events (sent by the reused control) |
| --- | --- | --- |
| Decision, meeting | Contact your officials, then follow the place, for a city or town | `call_representative`, `email_representative`, `share_representative`, and `subscribe` (follow) after the server confirms |
| Governing body | Contact your officials, then follow the place | the same |
| Meeting by recording | The same, only when Open Publica's record names the place | the same |
| Question, topic browse | Follow the topic, for a curated topic | `subscribe`, `set_alert` |
| Organization | "Give to [name]" through Every.org, for a nonprofit with a 9-digit EIN, once giving is on | `donate_start` on the click |

The block loads its data when it is near the screen, or straight away on a phone. A record with no matching action shows no block at all.

Page views come from GA's enhanced measurement ("Page changes based on browser history events"). It must stay on in
**Admin → Data streams → Web → Enhanced measurement**, because the app changes pages without reloading.

## Marking key events in GA (automatic)

[#4101](https://github.com/getcommunityone/open-navigator/issues/4101). `hosting.analytics.key_events` reads `KeyEvent` in `analytics.ts`, compares it with Google Analytics, and adds the key
events that are missing. It also adds the custom dimensions reports use (`content_type`, `topic`, `state_code`, `level`,
`method`, `record_type`, `action_type`). An event can be added before its first hit. It unmarks only the names in its own `RETIRED_EVENTS` list, and GA
keeps the data already collected for them. It leaves every other key event alone.

```bash
python -m hosting.analytics.key_events           # list what is missing
python -m hosting.analytics.key_events --apply   # add it
```

The deploy script runs it with `--apply` after each push. A failure there is a warning and never fails the deploy.

**Set up once (owner).** It acts as a Google service account through your own `gcloud` sign-in, so there is no key file:

```bash
P=<google-cloud-project>; SA=ga-key-events@$P.iam.gserviceaccount.com
gcloud services enable analyticsadmin.googleapis.com iamcredentials.googleapis.com --project $P
gcloud iam service-accounts create ga-key-events --project $P --display-name "GA key events sync"
gcloud iam service-accounts add-iam-policy-binding $SA --project $P \
  --member "user:<your-google-account>" --role roles/iam.serviceAccountTokenCreator
```

Then in GA, go to **Admin → Property access management**, add the service account's email with the **Editor** role, and set
`GA_ADMIN_SERVICE_ACCOUNT` to that email in `.env`.

If GA answers "This email doesn't match a Google Account", it is refusing a new service account. On December 16, 2026 it refused
`ga-key-events` and accepted one created in April, `communityone-api`, which the sync uses now. For an older account, skip the
`create` line and run the last command with its email.

Run `--apply` with a deploy, not before one: until the new site is live, it still sends the old names. In the 10 to 15
minutes the Space takes to build, those few hits are collected but not counted as key events.

**Google allows 30 key events per property.** The sync changes nothing when the result would pass 30, and a test fails when
the site's list would.

## How well the site turns readers into action (#4253)

**No baseline exists yet.** The events below start with the release that carries #4253, so there is nothing to compare with
before it. Read the first four full weeks as the baseline, and compare rates after that, never counts: visits change from week
to week.

| Question | Measure | Break down by |
| --- | --- | --- |
| Do readers see what they can do? | sessions with `action_shown` ÷ sessions with a page view of a record page | `record_type`, device |
| Do they press it? | `action_clicked` ÷ `action_shown` | `record_type`, `action_type`, `method` |
| Do they finish? | `take_action` ÷ `action_clicked`, for calling, emailing and calendar | `content_type` |
| Do they ask for the weekly email? | `newsletter_signup_started` ÷ `action_shown` with `action_type=newsletter` | page |
| Do they confirm it? | `subscribe_town_newsletter` on `/newsletter/confirm` ÷ `newsletter_signup_started` | week |
| Do they follow or set alerts? | sessions with `follow` or `set_alert` ÷ all sessions | `content_type` |
| Do they give? | `donation_completed` ÷ `donate_start` | `method` (us or another nonprofit) |
| Do they come back? | readers returning within 28 days, for those with a key event against those without | first key event |

`action_clicked` can pass `action_shown` on a page whose reader presses several controls, so read it by session.

**One act, two events.** `take_action` is the conversion. `call_official`, `email_official`, `ask_city` and `add_to_calendar`
name its kind and are not key events. Never add the two together.

**Names people ask for, and what we send.** We kept the names already collecting data, because a renamed event starts again
from zero.

| Asked for | What we send |
| --- | --- |
| `place_selected` | `map_drill` for the map; a page view of `/jurisdiction/…` for the rest |
| `record_viewed` | The page view of the record's address, and `action_shown` with its `record_type` |
| `calendar_added` | `add_to_calendar` |
| `official_call_clicked`, `official_email_clicked` | `call_official`, `email_official` |
| `city_question_submitted` | `ask_city` |
| `donation_started` | `donate_start` |
| `newsletter_signup_completed` | `subscribe_town_newsletter` |

## Adding an event

1. For something a reader does, add its code to `ConversionAction` and `ACTIONS`; it is counted under `take_action` or
   `share_action` with no change in GA. For anything else, add the name to `AnalyticsEvent`. Add any new parameter key to `AnalyticsParams` and `KEYS`, in `analytics.ts`.
2. Call `track()` where the reader acts, after the action succeeds (for example after the share sheet resolves).
3. Add a row to the tables above. A new key event goes in `KeyEvent`, and the next deploy marks it in GA. Add one only for a
   new kind of conversion; a new variety of an existing kind is a `content_type`.
