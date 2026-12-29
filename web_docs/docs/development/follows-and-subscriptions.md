---
title: Follows and subscriptions
description: One follow model for places, local leaders and topics, the API, the Follow button, how follows are counted, the privacy rules, and what isn't built yet.
---

# Follows and subscriptions

The two launch products count success in follows. **My Places** counts subscriptions to places and follows of local
leaders. **Data Stories** counts topic alerts, which build on the same model (#3578). This page describes that one model
(#3569, fix 2 of the 2026-12-14 conversion audit).

## The model

A follow is one row in `public.social_follows`, the table that already holds user, organization and tag follows
([Social follows](./social-follows.md)). A row holds the reader's `follower_id`, the `target_type`, the target's id and
`created_at`. Nothing more.

| `target_type` | `target_uid` holds | Example page |
|---|---|---|
| `place` | `jurisdictions.jurisdiction_id` | `/jurisdiction/:jurisdictionId` |
| `leader` | `person_government.person_id`, the official's own id (the one `/person/:id` and the leader search results use) | `/person/:id` |
| `topic` | the curated topic slug (`curated_topics.csv` `query_id`), for example `data-centers` | `/stories/:storyId` |

- **Stable ids only.** A leader is keyed by the official's id, never by a card's position in a list. People Finder used
  to send the position (`index + 1`) to a route that didn't exist; it now sends the official's id to `/api/follows`.
- **One row per reader and target.** The partial unique index `uq_social_follow_uid` (`follower_id`, `target_type`,
  `target_uid`) enforces it. Following twice changes nothing.
- **Keys.** Primary key `id`. Foreign key `follower_id` → `user.user_id`, `ON DELETE CASCADE`, so deleting an account
  deletes its follows. The target ids point at served marts (views), so they can't carry a database foreign key. The API
  checks each one on follow instead (404 for an unknown place, leader or topic).
- **Migration** `packages/hosting/scripts/neon/migrations/118_follows_place_leader_topic.sql` widens the
  `social_follows_target_type_check` CHECK to allow the three types. It also adds the count index and the daily count
  view. It is safe to run twice, and it works on a database that never ran 117. Apply it to the local API DB and Neon dev
  only. Production is the owner's call.

## API

`api/routes/follows.py`, mounted at `/api/follows`.

| Method and path | Sign-in | Answer |
|---|---|---|
| `POST /api/follows` with body `{target_type, target_id}` | required | `{target_type, target_id, following: true, follower_count, created, weekly_email, topic_alerts}`. `created` is true only when this call stored a new row. `weekly_email` is true when the reader gets this place's weekly email: a new place follow turns it on (#3577). `topic_alerts` is true when the reader gets this topic's alerts: a new topic follow turns them on (#3578). |
| `DELETE /api/follows?target_type=&target_id=` | required | `{…, following: false, follower_count, created: false}`. Unfollowing something you don't follow is not an error. It skips the target check, so a reader can always drop a follow. |
| `GET /api/follows?target_type=&target_id=` | required | `{follows: [{target_type, target_id, label, url, created_at, notify}]}`, newest first. Both filters are optional. A page uses them to ask "do I follow this?". `label` and `url` are null for a target the site no longer serves. `notify` is whether a place's weekly email (or a topic's alerts) is on. |
| `PUT /api/follows/notify` with body `{target_type, target_uid, on}` | required | `{target_type, target_uid, on, changed}`. `target_type` is `place` or `topic`. Turns one followed place's weekly email, or one topic's alerts, on or off (#3577). 404 when the reader doesn't follow that target. Turning it off records an `email_unsubscribe_event` with `via='settings'`, only when it changed something. |
| `GET /api/me/email-prefs`, `PUT /api/me/email-prefs` with body `{alert_frequency?, all_off?}` | required | `{alert_frequency, all_off}` (`PUT` adds `changed`). `weekly` (the default) puts topic alerts in the Monday email; `daily` sends them on their own. `all_off` stops all email, recorded as an `email_unsubscribe_event` with `via='settings'` (#3578). |
| `GET /api/follows/count?target_type=&target_id=` | public | `{target_type, target_id, follower_count}`: the real number of rows, 0 when there are none, and nothing about who. 404 for a target the site doesn't serve. |

Without sign-in, the three private routes answer 401. `/api/social/*` now does the same: those routes used to answer 500
when signed out.

**Never cached.** Every answer sends `Cache-Control: no-store`, and nginx stores an `/api` answer only when the API asks
it to. None of these routes is on the response cache allowlist in `api/main.py`.
`tests/test_response_cache_allowlist_3540.py` classifies `/api/follows` and `/api/follows/notify` as never and
`/api/follows/count` as short (it changes with every follow). The web client sends the sign-in token to `/follows` (`AUTH_PATH_PREFIXES` in
`web_app/src/lib/api.ts`).

## Follow button

`web_app/src/components/FollowTargetButton.tsx`, with the data hook in `web_app/src/lib/follows.ts`.

- **Where it appears:** every page of a place (`/jurisdiction/:jurisdictionId`, under its name; [Your town pages](./your-town-pages.md)), the person
  page (`/person/:id`, under the name), every People Finder card (`/people`), and the Overview of every story page
  (`/stories/:storyId`, a topic follow with no count, #3578). Settings → Following lists followed places, topics and
  leaders, each with Unfollow, each place with its weekly email switch (#3577) and each topic with its alerts switch,
  under the reader's email settings (#3578).
- **Topic alerts (#3578):** on a story page, the button reads "Follow · you'll get an alert when an agenda in a place
  you follow lists [topic]" before the click (the topic in lower case mid-sentence, #4566). Once the reader follows, the switch "Alerts for [topic]: on/off"
  (`TopicAlertSwitch.tsx`) shows under it, and "Follow a place to get alerts for this topic" when the reader follows no
  place. Those alerts show on the website (`/alerts` and the header's bell, #4295), and by email unless the reader chose
  "Only on this website".
- **Weekly email (#3577):** on the place page, the button reads "Follow · you'll get Our Town Weekly for [place] by email on
  Mondays" before the click. Once the reader follows, the switch "Our Town Weekly for [place] by email on Mondays: on/off"
  (`WeeklyEmailSwitch.tsx`) shows under it. The switch shows only the server's setting, and nothing while it loads.
- **Counts:** the count beside the button is the server's number. While it loads, or when it can't be loaded, nothing is
  shown. People Finder cards show no count. The old random follower count (`Math.random() * 500`) is gone (CLAUDE.md "No
  Fabricated Data").
- **Counts for signed-in readers only.** The page asks for the count only when the reader is signed in. An anonymous
  page view, or a crawler running the page, then never wakes the database, so cached pages stay database-free (#3544,
  #3547). A signed-out reader sees the button with no count. `GET /api/follows/count` itself stays public.
- **Signed out:** a click opens a small sign-in prompt (Google, Facebook, GitHub). It says what following turns on: a
  town's weekly email, or a topic's alerts. Signing in returns to the same page, with the follow made (next section).
- **Not a leader:** for a signed-in reader, the person page hides the button when the count answers 404, for example for
  a non-official MDM person on the private API.
- **Lists:** People Finder loads the reader's leader follows once and passes each card's state, rather than making one
  call per card.

## A follow pressed before signing in

29 December 2026, [#5593](https://github.com/getcommunityone/open-navigator/issues/5593). A reader who presses Follow
signed out, then signs in, comes back with it followed. This covers every Follow button, "Sign in to get it" for a town's
weekly email, and Follow in Reels.

- **What is remembered:** the kind (`place`, `topic` or `leader`), the id, the name and the time. No email, address or
  token.
- **Where:** the browser's session storage, key `pending-follow`: this tab only, never sent to us
  (`web_app/src/lib/pendingFollow.ts`).
- **When:** only when the reader presses a sign-in provider. Opening or closing the prompt stores nothing.
- **For how long:** until they are back, and 15 minutes at most. It leaves storage as it is read, so a reload can't send
  it twice. A failed or cancelled sign-in, a refused account, a plain Sign in from the header and signing out each drop it.
- **On return** `web_app/src/hooks/useKeptFollow.ts` sends it once through the same `POST /api/follows`. A reader who
  already followed it is told so, and nothing changes, their email setting included.

## The message with Undo

29 December 2026, #5593. Every follow and unfollow shows one short message, for example "Following Atlanta. Its weekly
email is on." `showNotice({ text, undo, link })` in `web_app/src/lib/notice.ts` shows it and
`web_app/src/components/Notice.tsx` draws it: in `Layout`, and in the pages outside it (Home, Maps, Reels). Settings draws
it inside its own panel.

- **One at a time:** the newest replaces the last, and the "new alerts" message waits for it. It stays about 8 seconds, and
  as long as the pointer or the keyboard is on it or a dialog covers it. On a phone it sits above the bottom bar.
- **Undo of a follow** takes it out, only if that press made it. A reader who already followed gets no Undo.
- **Undo of an unfollow** follows again with the weekly email (or alerts) as it was: on if it was on, off if it was off.
  The setting is read from the server just before the unfollow. If it can't be read, there is no Undo. If the email can't
  be turned back off, the follow is taken out again, so no email comes that the reader had stopped.
- **If an Undo fails,** the message says so and says what is true now, and the button shows the same. An answer that is lost
  on the way back isn't a failure by itself: the follow is read again, an email the reader had off is turned off, and the
  message says "We couldn't undo that" only when the follow or its email isn't as Undo should have left it.
- **It never outlives what it says.** Turning the email on or off at its switch takes the message away.
- **What Undo can't put back:** the follow is a new row, so its date is new and it is first in the Settings list. Turning
  an email back off adds a row to `email_unsubscribe_event`, as the switch does.
- Undo sends nothing to GA.

## Counting

- **GA (#4121):** three key events, sent only after the API says something changed, never on the click
  ([Analytics events](./analytics-events.md)). `follow` is a new follow, with `content_type` = `place`, `leader` or `topic`,
  plus `item_id` and `state_code`. `subscribe_town_newsletter` is a place's weekly email turned on, by a new follow or the
  switch. `set_alert` with `content_type=topic` is a topic's alerts turned on, the same way. Turning either off sends
  `unsubscribe` with `content_type` = `weekly_email` or `topic_alert`. GA undercounts, because it doesn't load for Do Not Track or
  Global Privacy Control readers.
- **Our own database:** the view `public.follow_daily_count` has one row per (`target_type`, `follow_date`), with
  columns `target_type`, `follow_date` (UTC) and `follows`. It holds no user ids, target ids or emails. It counts follows
  that still exist, because an unfollow deletes the row. Compare it with GA's `subscribe` totals:

  ```sql
  SELECT target_type, follow_date, follows FROM public.follow_daily_count ORDER BY follow_date DESC, target_type;
  ```

## Privacy

Rules from AGENTS.md "Our users' data" and [Privacy and data ethics](./privacy-and-data-ethics.md):

- **Collect only what's needed.** A follow stores the user id, the target and the time. It stores no email, location or
  device data. The targets are public: a place, a public official in their role, or a topic.
- **Delete on request.** Unfollow deletes the row. Deleting the account deletes every follow (`ON DELETE CASCADE`). A
  deletion request is handled by deleting the user, or by deleting their `social_follows` rows.
- **Never log emails.** The routes log only the target type ("follow stored: place"), never the user, the target id or an
  email. GA gets only coded values: `cleanParams` drops anything with `@`, spaces or long digit runs.
- **Public counts are aggregates.** `/api/follows/count` and `follow_daily_count` return numbers, never who follows.
- `social_follows` is a runtime table. It holds personal data, so it stays out of `make backup-public`.

## Email and unsubscribe (#3576)

Built: the sender module, unsubscribe links and the tables the weekly email and alerts need. No email goes out yet:
the weekly job is #3577 and alerts are #3578. Design:
[Weekly email and alerts](https://github.com/getcommunityone/open-navigator/pull/3618) (on PR #3618 until it merges).

- **Sender.** `packages/core-lib/src/core_lib/email/`: `send(OutgoingEmail(...)) -> SendResult`, through Azure
  Communication Services SMTP (`EMAIL_TRANSPORT=smtp`), the log only (`console`, the default) or memory (`fake`, for
  tests). It refuses to build a message without From, Reply-To, a footer with the reason, the postal address
  (`EMAIL_POSTAL_ADDRESS`), a stop link per place or topic and "Stop all email from CommunityOne Navigator", and the
  `List-Unsubscribe` and `List-Unsubscribe-Post: List-Unsubscribe=One-Click` headers (RFC 8058).
- **Tokens.** HMAC-SHA256 with `EMAIL_TOKEN_SECRET` over the user id, the scope (`place`, `topic` or `all`) and the
  place or topic key. No email address inside, no expiry, checked in constant time.
- **Unsubscribe.** `GET /api/unsubscribe?token=` says what the link stops; `POST /api/unsubscribe` stops it (the page's
  button, or a mail app's one-click button, recorded as `via=one_click`). Scope `place` or `topic` sets that follow's
  `notify` to false; scope `all` sets `user_email_pref.all_off_at`. A stop that changes something adds a row to
  `email_unsubscribe_event`. A bad token gets a 400 and "This link isn't valid; sign in to change your email settings".
  Public, `Cache-Control: no-store`, never on the response cache allowlist. The page is `/unsubscribe?token=`
  (`web_app/src/pages/Unsubscribe.tsx`): what stops, one button, then a confirmation.
- **Data.** Migration `120_email_and_alerts.sql` adds `social_follows.notify` (off by default, so follows made before it
  stay off; only a place or topic can be on) and `notify_changed_at`, the tables `user_email_pref`, `email_send`,
  `alert_match` and `email_unsubscribe_event`, and the view `public.email_subscription_daily_count` (readers with email
  on, by kind and day; no ids, targets or addresses). Every row cascades with its user. No email address is copied:
  the jobs read `user.email` at send time. Applied to the local API DB. Production is the owner's call. Since #3577 the
  follow routes read and write `notify`, so 120 (and 121, the job's retry counter) must run before that API deploys.
- **Privacy.** Logs, spans and GA hold no address, token or user id. The API blanks `token=` in uvicorn's access log and
  in request spans; the page sends GA no automatic page view and moves the token out of the address bar.

## Weekly email (#3577)

Built: a new place follow turns that place's weekly email on, the switch on the place page and in Settings → Following,
`PUT /api/follows/notify`, and the job `python -m core_lib.notify.weekly_email`. The job sends one email a week per
reader with all their places, and none in a week when all of them were quiet. It never sends the same week twice and
paces itself to Azure's limits. It runs by hand from `.github/workflows/weekly-edition.yml`, with dry run on by
default. Follows made before migration 120 stay off until the reader turns them on. Details:
[Weekly email and alerts](weekly-email-and-alerts-design.md#as-built-3577). No real email goes out until the owner
finishes the steps on that page.

## Topic alerts (#3578)

Built: a new topic follow turns that topic's alerts on, the follow button and switch on story pages and in Settings →
Following, `GET`/`PUT /api/me/email-prefs`, "Your topics this week" in the Monday email, and the job
`python -m core_lib.notify.alerts`, which records matches and sends the daily alert email to readers who chose daily.
An alert is a confirmed agenda item only (`topic_upcoming.match_basis` `agenda_text` or `official_notice`) on a
followed topic in a followed place; never a `place_discussed_before` guess. Each alert goes out once. There are no place
alerts (a followed place has its weekly email) and no radius alerts (#2896's are dropped: an exact point is more
personal data than a place). Details: [Weekly email and alerts](weekly-email-and-alerts-design.md#as-built-3578).

## Not built yet

| What | Issue | Why not yet |
|---|---|---|
| The daily schedule for topic alerts | owner decision | `topic-alerts.yml` runs by hand until the owner approves it, with the Monday schedule. |
| The Monday schedule for the weekly email | owner decision | The job runs by hand until the owner approves the schedule, the same rule as the editions. |
| Limits: follows per reader, emails per week | owner decision | Listed in the audit's owner decisions. |
