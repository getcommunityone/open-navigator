---
title: Weekly email and alerts
description: Design for sending the weekly place paper by email, on by default when a reader follows a place, and topic alerts that land in the same weekly email unless the reader asks for daily.
sidebar_label: Weekly email and alerts
---

# Weekly email and alerts

Issues: [#3576](https://github.com/getcommunityone/open-navigator/issues/3576) (sending and unsubscribe),
[#3577](https://github.com/getcommunityone/open-navigator/issues/3577) (weekly place paper email),
[#3578](https://github.com/getcommunityone/open-navigator/issues/3578) (topic alerts). Story CIV-6.2. This is
project 2 of the [Weekly edition](weekly-edition-design.md) design; it builds on [Follows](follows-and-subscriptions.md)
(#3569) and the Azure email service in [Azure services for launch](azure-services.md) (#3570).

The sender moves from Azure to Resend in early 2027, and text alerts follow: [Text and email
providers](text-and-email-providers-decision.md).

Status: approved (owner delegated review, 2026-12-14). Built: #3576 (sending and unsubscribe), #3577 (the weekly
place paper email; see "As built (#3577)") and #3578 (topic alerts; see "As built (#3578)"). No real email has gone
out: the owner steps below come first.

## What the owner asked for

"Alerts, with a weekly summary that is on by default" (2026-12-13). Owner answers on 2026-12-14:

| Question | Answer |
| --- | --- |
| Email service | Azure Communication Services Email, which Terraform already created (`acs-opennav-prod-en8vh`, `ecs-opennav-prod-en8vh`). |
| Sender | `support@communityone.com`, shown as "CommunityOne Navigator". |
| Postal address in the footer (CAN-SPAM) | 5617 Lakeridge Court, Tuscaloosa, AL 35406. |

## Decisions

1. **One email a week per reader, not one per place.** It holds every place the reader gets, then their topic alerts.
2. **On by default, said out loud.** Following a place turns its weekly email on. The follow button says so before the
   click: "Follow · you'll get Our Town Weekly for [place] by email on Mondays". The reader can turn it off on the place page,
   in Settings → Following, or from any email.
3. **Follows made before this ships stay off.** Those readers never saw that line, and AGENTS.md says never email a
   person who hasn't asked. Settings → Following shows them the switch.
4. **Signed-in readers, or an email address confirmed by link (#4251).** Sign-in addresses come from Google, Facebook,
   GitHub or Hugging Face, which have already checked them (`user.is_verified`), so no extra confirmation email is
   needed. A reader with no account can type only an email address on a town page, its weekly edition or the edition
   archive (see "Email-only sign-up" below). Nothing is sent until they press the link in one confirmation email.
5. **Alerts go in the weekly email by default.** A reader who follows a topic gets "Your topics this week" in the Monday
   email. They may switch alerts to daily: one email on any day with a new match, and none on other days.
6. **An alert is a confirmed agenda item only.** A row of `public.topic_upcoming` whose `match_basis` is `agenda_text`
   or `official_notice`, in a place the reader follows. `place_discussed_before` and `hosted_by_org` are guesses or
   other people's events and never alert. A reader who follows topics but no place sees "Follow a place to get alerts
   for this topic" on the topic page.
7. **No radius alerts: #2896's radius alerts are dropped.** #2896 asked for "anything within N miles of a point". An
   exact map point is more personal data than a jurisdiction: it can be a reader's home. Keeping one breaks AGENTS.md
   "Our users' data" (collect only what a feature needs; a looked-up address is used, not stored), and a followed place
   already covers the need. `POST /api/alerts/proximity` and the points it already stored are left as they are; nothing
   calls the route, and retiring it (and deleting those rows) is a separate owner call.
   *Update (owner, 2026-12-16, #4216):* a reader can look up what is within a mile of a home address. The address is used
   for that one answer and never stored. A neighborhood can be followed by its Census block group only, an area of
   about 600 to 3,000 people, never by a point. Following shows it on `/near-home`; it sends no email or alert.
   *Update (owner, 2026-12-17, #4340):* no page asks for a street address any more. The lookup takes the device's location
   or a ZIP code, and only a location answer offers to follow the neighborhood.
8. **Nothing new is written.** The email shows the same served fields as the web edition (#3555): the top decision's
   title as its own page shows it, up to 3 lines each of Decisions made, Meetings held and Coming up, each linked to its
   record. Titles go through the site's privacy filter before they are sent (#5551).
   No AI text, no transcript passages, no speaker names.
9. **No email in a quiet week.** The weekly email goes only when at least one of the reader's places has a meeting, a
   decision or a coming-up item that week, or the reader has a topic alert. Places with nothing that week get one
   line: "[Place]: no meetings recorded this week."

## Sending

One module, `packages/core-lib/src/core_lib/email/`, used by every job. It knows nothing about the API's models.

- `send(message) -> SendResult`, where `message` holds to, subject, HTML, plain text and the unsubscribe URLs.
- **Transport `smtp`.** Azure Communication Services accepts SMTP at `smtp.azurecomm.net`, port 587 with STARTTLS. The
  user name is `<ACS resource name>.<Entra app client id>.<tenant id>` and the password is that app's client secret.
  Python's `smtplib` does this, so no new package. Switching to another service later means changing settings only.
- **Transport `console`** for local work. It writes the subject, the size and the headers to the log with the address
  replaced by `[recipient]`, and sends nothing. This is the default when `EMAIL_TRANSPORT` is unset.
- **Transport `fake`** for tests. It keeps messages in memory.

Every message carries, and `send` refuses to build one without:

- `From: CommunityOne Navigator <support@communityone.com>` (`EMAIL_FROM`) and `Reply-To` (`EMAIL_REPLY_TO`, default
  the same address);
- a footer that says why the reader gets it ("You follow Tuscaloosa on CommunityOne Navigator"), the postal address
  (`EMAIL_POSTAL_ADDRESS`), a link per place or topic to stop it, and "Stop all email from CommunityOne Navigator";
- `List-Unsubscribe: <https://…/api/unsubscribe?token=…>` and `List-Unsubscribe-Post: List-Unsubscribe=One-Click`
  (RFC 8058), which Gmail and Yahoo require of bulk senders. That token stops all email.

Settings (all in `.env.example`, values in Key Vault for production): `EMAIL_TRANSPORT`, `SMTP_HOST`, `SMTP_PORT`,
`SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `EMAIL_REPLY_TO`, `EMAIL_POSTAL_ADDRESS`, `EMAIL_TOKEN_SECRET`,
`PUBLIC_SITE_URL`. The `SMTP_*` names are the ones `.env.example` already lists.

**Sending limits.** Azure starts a custom domain at 30 emails a minute and 100 an hour. The job sends at that pace,
stops at the hour's limit, and the next run picks up where it stopped (see "Never twice"). Before more than about
100 people sign up, the owner asks Azure support to raise the limit.

## Unsubscribe

A token is an HMAC-SHA256 signature, made with `EMAIL_TOKEN_SECRET`, over the user id, the scope (`place`, `topic` or
`all`) and the place or topic key. It holds no email address and never expires: CAN-SPAM requires that an unsubscribe
link work for at least 30 days, and a link that stops working is worse.

- `GET /api/unsubscribe?token=` answers what the token would stop ("Stop Our Town Weekly for Tuscaloosa?") for the page
  `/unsubscribe?token=`, which has one button. Public, no sign-in, `Cache-Control: no-store`.
- `POST /api/unsubscribe` with the token does it at once. Mail apps' one-click button calls this.
- Stopping takes effect before the next send and is recorded in `email_unsubscribe_event`.
- A bad or altered token gets a plain "This link isn't valid; sign in to change your email settings" and a 400.

## Data

One migration, `packages/hosting/scripts/neon/migrations/120_email_and_alerts.sql`, on the API database.

| Table or column | What it holds |
| --- | --- |
| `social_follows.notify boolean NOT NULL DEFAULT false` and `notify_changed_at timestamptz` | For a place, it is in the weekly email. For a topic, it alerts. `CHECK (notify = false OR target_type IN ('place','topic'))`. |
| `user_email_pref` | PK and FK `user_id` (ON DELETE CASCADE); `alert_frequency text NOT NULL DEFAULT 'weekly' CHECK (alert_frequency IN ('weekly','daily','site'))` (`site` since #4295); `all_off_at timestamptz` (stop all email); `updated_at`. |
| `email_send` | PK `email_send_id`; FK `user_id` (CASCADE); `kind CHECK (kind IN ('weekly','alert_daily'))`; `period_key date` (the week's Monday, or the day); `status CHECK (status IN ('sent','failed'))`; `provider_message_id text`; `sent_at timestamptz`. `UNIQUE (user_id, kind, period_key)`. |
| `alert_match` | PK `alert_match_id`; FK `user_id` (CASCADE); `topic_slug text`; `topic_upcoming_id text`; `jurisdiction_id text`; `item_date date`; `matched_at timestamptz`; FK `email_send_id` (nullable, SET NULL). `UNIQUE (user_id, topic_upcoming_id)`. |
| `email_unsubscribe_event` | PK `email_unsubscribe_event_id`; FK `user_id` (CASCADE); `scope CHECK (scope IN ('place','topic','all'))`; `target_uid text`; `via CHECK (via IN ('link','one_click','settings'))`; `created_at`. |
| view `public.email_subscription_daily_count` | Readers with email on by kind and day. No user ids, no targets, no addresses. |

No email address is copied anywhere: the job reads `user.email` at send time. Deleting the account deletes all of
these rows.

**Never twice.** The job inserts the `email_send` row in the same transaction that claims the send, and the unique key
`(user_id, kind, period_key)` stops a second run, a retry or a parallel run from sending the same week again. A failed
send is stored as `failed` with no address and is retried once on the next run.

## API

All signed-in routes use `require_auth` and send `Cache-Control: no-store`; none is on the response-cache allowlist.

- `POST /api/follows` for a place now sets `notify = true` and says so in its answer (`"weekly_email": true`).
- `PUT /api/follows/notify` `{target_type, target_uid, on}`: turns one place's weekly email, or one topic's alerts, on
  or off.
- `GET` and `PUT /api/me/email-prefs` `{alert_frequency, all_off}`.
- `GET /api/me/alerts` and `POST /api/me/alerts/read` (#4295): the reader's alerts on the website, and marking them read.
- `GET` and `POST /api/unsubscribe` (public, above).

GA gets `subscribe_town_newsletter` or `set_alert` (`content_type=topic`) after the server confirms, and `unsubscribe` with
`content_type` = `weekly_email` or `topic_alert`. None carries an id or an address. Names changed in #4121.

## Jobs

Both run on GitHub Actions (free), never on paid compute.

- `python -m core_lib.notify.weekly_email --week YYYY-MM-DD`. Dry run is the default: it prints how many readers would
  get an email and how many places each holds, and writes nothing. `--send` sends; `--only-user N` sends to one reader
  (the owner's own account, for a test). It reads readers and follows from the API database (`API_DATABASE_URL`) and
  editions from the serving database (`EDITIONS_DATABASE_URL`).
- `python -m core_lib.notify.alerts`: records new `alert_match` rows since the last run, then sends the daily alert
  emails for readers who chose daily. Same dry-run default.
- Workflow: a second job in `.github/workflows/weekly-edition.yml`, after the editions are published. It is started by
  hand with dry run on until the owner approves the Monday schedule, the same rule as the editions. As built, the daily
  alerts job has its own workflow, `.github/workflows/topic-alerts.yml` (see "As built (#3578)").

## Privacy

- Logs, spans and GA never hold an address, a token or a user id. Jobs log counts only ("weekly email: 41 sent,
  0 failed").
- The email holds only public records and the reader's own follows.
- Account deletion removes follows, preferences, sends, matches and unsubscribe records (FK cascade), with a test.

## Owner steps before the first real email

1. Add the DNS records for communityone.com at GoDaddy ([Azure services](azure-services.md#dns-at-godaddy-what-the-owner-adds-for-email)),
   then press Verify in the Azure portal.
2. Approve the Terraform change that links communityone.com to the Communication Service and adds the sender name
   `support`, then run `make deploy-all`.
3. Create the Entra app for SMTP (the Terraform change adds it with the "Communication and Email Service Owner" role
   on the resource) and put its secret in Key Vault and in the repository secrets.
4. Add the repository secrets `API_DATABASE_URL`, `SMTP_PASSWORD` and `EMAIL_TOKEN_SECRET`, plus
   `EDITIONS_DATABASE_URL` from project 1.
5. Run the weekly email job with `--only-user` for your own account, and check the email in Gmail and Outlook.
6. Say yes to the Monday schedule.

## Build order

| Pull request | Issue | Holds |
| --- | --- | --- |
| 1 | #3576 | `core_lib.email`, tokens, unsubscribe routes and page, migration 120, Terraform for the sender name, domain link and SMTP app (applied by the owner). |
| 2 | #3577 (built) | Weekly email job, `notify` on follow, `PUT /api/follows/notify`, the follow button line, Settings → Following switches, the workflow job. |
| 3 | #3578 (built) | Alert matching, daily alerts, `email-prefs`, "Your topics this week", the topic follow button. |

## As built (#3577)

- **API** (`api/routes/follows.py`). `POST /api/follows` for a place stores `notify = true` and `notify_changed_at`, and
  answers `weekly_email`, read back from the stored row: a place followed before migration 120 stays off, also when it
  is followed again. `GET /api/follows` gives each follow's `notify`. `PUT /api/follows/notify`
  `{target_type: place|topic, target_uid, on}` answers `{target_type, target_uid, on, changed}`; 404 when the reader
  doesn't follow that target; turning it off records `email_unsubscribe_event` with `via='settings'` only when it
  changed something. All send `Cache-Control: no-store`; none is on the response cache allowlist. The follow routes now
  need migration 120 on the API database.
- **Web.** The place follow button reads "Follow · you'll get Our Town Weekly for [place] by email on Mondays" before the
  click (`FollowTargetButton.tsx`). Once followed, the place page shows the switch "Our Town Weekly for [place] by email on
  Mondays: on/off" (`WeeklyEmailSwitch.tsx`), and Settings → Following shows the same switch for every followed place.
  The switch shows only the server's setting; while it is unknown, nothing is shown.
- **GA.** A new place follow that the server says turned the email on fires `follow` (`content_type=place`) and
  `subscribe_town_newsletter` (no id). The switch fires `subscribe_town_newsletter`, or `unsubscribe` with
  `content_type=weekly_email`, when the server says it changed (#4121).
- **Job** (`packages/core-lib/src/core_lib/notify/`): `weekly_email.py` (readers, the claim, pacing, the CLI),
  `editions.py` (the place paper's served fields) and `weekly_render.py` (HTML and plain text through
  `core_lib.email`). `--week` takes the Monday of the edition week and defaults to the last full week. Readers need a
  verified, active sign-in (`user.is_verified`, Decision 4). Places with news come first, then quiet places; at most 10
  are shown, then "And N more places you follow" with a link to Settings → Following. Each shown place has its own stop
  link. A followed place with no edition that week counts as quiet. The claim re-reads the reader's places, so a stop
  that arrives during the run takes effect before that send.
- **Retry once: migration 121.** `email_send` had no count of tries, so a second failure could not be told from the
  first. `121_email_send_attempts.sql` adds `attempts smallint NOT NULL DEFAULT 1 CHECK (attempts >= 1)`. A retry claims
  the `failed` row by raising `attempts` to 2. After that, the row is left alone.
- **Pace.** `EMAIL_RATE_PER_MINUTE` (30) spaces sends 2 seconds apart. `EMAIL_RATE_PER_HOUR` (100) is counted over
  every `email_send` row of the last hour, so two runs in one hour share the limit. At the limit, the run stops and
  says how many readers are left for the next run.
- **Workflow.** Job `weekly-email` in `.github/workflows/weekly-edition.yml`, after the editions job. It runs only by
  hand, with `email_dry_run` on by default. It also takes `email_week` and `email_only_user`. It needs the secrets
  `API_DATABASE_URL`, `EDITIONS_DATABASE_URL`, `SMTP_PASSWORD` and `EMAIL_TOKEN_SECRET`, and the secret `SMTP_USER`
  to send. Without them it warns and stops. The Monday schedule stays commented out.
- **Retries and the rest need a rerun of the same week.** A failed send's one retry, and the readers left at the hour's
  limit, go only when the job runs again with the same `--week`. Without `--week` it takes the last full week, which
  moves on each Monday. The summary line says when a rerun is needed ("Run again with --week ..."). Before the Monday
  schedule is approved, the owner decides how that rerun happens: a second scheduled run later the same day with the
  week set, or the job waiting out the hour's limit inside one run.
- **A crash after Azure accepts a message can send it twice.** The claim, the send and the record share one
  transaction (as "Never twice" says). If the run dies, or the commit fails, after Azure accepted the message, the claim
  rolls back and a rerun sends it again. Committing the claim first would turn that duplicate into a lost email. The
  design prefers the rare duplicate.
- **Owner steps added by this build:** apply migrations 120 and 121 to the production API database before this API
  deploys (place follows write `notify`), and add the secret `SMTP_USER`.

## As built (#3578)

- **What alerts** (`packages/core-lib/src/core_lib/notify/topic_alerts.py`). A row of the serving database's
  `public.topic_upcoming` with `match_basis` `agenda_text` or `official_notice`, dated today or later, on a topic the
  reader follows with alerts on, in a place the reader follows. Any place follow counts, whether or not that place's
  weekly email is on: the reader asked for the topic there. `place_discussed_before` and `hosted_by_org` never alert,
  and the basis is checked again when the email is built, so an item the mart now holds only as a guess drops out.
  Readers need a verified, active sign-in and no "stop all email".
- **No new table, no migration.** Migration 120 already holds what alerts need: `social_follows.notify` for a topic,
  `user_email_pref.alert_frequency`, `alert_match` (one row per reader and item, `UNIQUE (user_id,
  topic_upcoming_id)`) and `email_send` kind `alert_daily`. `topic_upcoming_id` is `md5(topic_id | item_key)`, stable
  across mart rebuilds, so a rebuilt mart doesn't make a sent item new again. The view
  `email_subscription_daily_count` already counts `topic_alert` (topic follows with alerts on), with no identities.
- **A topic follow turns its alerts on.** `POST /api/follows` for a topic stores `notify = true` and answers
  `topic_alerts`, read back from the row, as places do with `weekly_email`. A topic followed before this shipped stays
  off. The button says so before the click: "Follow · you'll get an alert when an agenda in a place you follow lists
  [topic]" (#4566). Once followed, the switch "Alerts for [topic]: on/off" (`TopicAlertSwitch.tsx`) shows under it; if
  the reader follows no place, "Follow a place to get alerts for this topic" links to the places list. The button sits
  in the Overview of every story page (`TopicStory.tsx`, `DataStory.tsx`), without a count.
- **API.** One topic's alerts go on or off with `PUT /api/follows/notify` (built in #3577). The issue's
  `PUT /api/follows/alerts` contract was not built: this design's API section governs, and one route does both places
  and topics. `GET` and `PUT /api/me/email-prefs` (`api/routes/email_prefs.py`): `{alert_frequency, all_off}`;
  `PUT` takes either or both and answers `{alert_frequency, all_off, changed}`. A reader with no row has the defaults
  (`weekly`, all on) and a `GET` writes nothing. `all_off: true` records `email_unsubscribe_event` (`scope='all'`,
  `via='settings'`) when it changed something; `all_off: false` turns email back on with each place's and topic's own
  setting as it was. Sign-in required, `Cache-Control: no-store`, never on the response cache allowlist. The web client
  sends the token to `/me` (`AUTH_PATH_PREFIXES`).
- **Settings → Following** shows the email settings above the tabs (topic alerts "In my Monday email" or "In a separate
  email on days with something new", and "Email from CommunityOne Navigator: on/off"), and a Topics tab with each followed
  topic's alerts switch.
- **No place alerts.** The issue also named place alerts ("a new meeting record of the place"). This design gives a
  followed place its weekly email instead (Decisions 1 and 2), so there is no separate place alert and no GA
  `place_alert`.
- **GA.** A new topic follow that the server says turned alerts on fires `follow` (`content_type=topic`) and
  `set_alert` (`content_type=topic`, no id). The topic switch fires `set_alert`, or `unsubscribe` with `topic_alert`, when the server says it changed. Stopping all email in Settings fires `unsubscribe` with `all_email`.
- **"Your topics this week"** in the Monday email (`alert_render.py`, `weekly_render.py`). For readers who keep alerts
  weekly: their matches no email has carried yet, still dated today or later, grouped by topic, up to 5 lines a topic
  soonest first, then "And N more on [topic]" linked to its story page. Only the listed lines are marked as sent; the
  others go in the next email while they are still to come. Each line is the government (and board), the
  item's title as the source wrote it (else the board, else what the link is), its date and time, "(date tentative)"
  when the source says so, and the link to the agenda or notice. No matched passage, no AI text. Each topic has its own
  stop link ("Stop alerts for [topic]", the same words the unsubscribe page uses). A week with a topic alert is not a
  quiet week (Decision 9): a reader whose places were all quiet, or whose places' weekly email is off, still gets the
  email, with the subject "Your topics this week: [topic]" and no past week's dates in its heading. The mart leaves
  `jurisdiction_name` empty on `agenda_text` rows, so the government's name comes from the served `jurisdictions`
  table; topic names come from `civicsearch_topic` (curated rows), else the slug's words. A send run of the weekly job records new matches first, so
  it never depends on the daily job having run.
- **Daily alerts** (`python -m core_lib.notify.alerts`). Records new matches, then sends one email to each reader who
  chose daily and has a match no email has carried yet ("Coming up on [topic] in [place]", or "Coming up on your topics:
  N new items"); nothing on a day with nothing new. It ends with "Get these in your Monday email instead", linked to
  Settings. Dry run by default (`--dry-run` says so explicitly); `--send`, `--day YYYY-MM-DD`, `--only-user N`. The
  issue's `python -m <lib>.alerts.match --dry-run` is this one command, as the design's Jobs section names it.
- **A match goes out once.** The weekly and daily jobs share the claim from #3577 (`deliver` and `claim_and_send` in
  `weekly_email.py`): the `email_send` row, the send, its record and `alert_match.email_send_id` are written in one
  transaction, and the matches are read again and locked (`FOR UPDATE`) inside it, so a stop, an unfollow or a change
  of frequency that came in during the run takes effect before that send. A failed send leaves its matches unmarked:
  the one retry (a rerun the same day or week) or the next email carries them. An item whose date passed before any
  email carried it is never sent.
- **Pace.** The daily email uses the same pace and the same hourly count as the weekly email.
- **Workflow.** `.github/workflows/topic-alerts.yml`: by hand only, `dry_run` on by default, inputs `day` and
  `only_user`, the same secrets as the weekly email. The daily schedule is a commented-out cron until the owner
  approves it. The weekly email job in `weekly-edition.yml` now records matches and sends "Your topics this week" too.
- **If the serving database has no `topic_upcoming`,** the jobs log one warning and carry on without alerts; the
  weekly place email still goes.
- **Unsubscribe without sign-in.** The topic stop links and the `List-Unsubscribe` header use the tokens and routes
  from #3576 (scope `topic` sets that follow's `notify` to false; RFC 8058 one-click stops all email). Nothing new.
- **`POST /api/alerts/proximity`** is left as it is (Decision 7); its module now says why.
- **Owner steps added by this build:** none beyond the ones above for the weekly email. Approve the daily schedule
  for `topic-alerts.yml` when the Monday one is approved.

## Alerts on the website (#4295)

A signed-in reader sees their topic alerts on the site, whatever they chose about email. The owner asked for alerts "just on
the alerts in website" and "some sort of toast thing" (2026-12-16).

- **What shows.** The same confirmed items as the emails, with the same rules (`core_lib.notify.site_alerts` calls
  `topic_alerts.match`). One difference: a reader who stopped all email, or whose address isn't verified, still sees their
  alerts here, because nothing is sent to anyone.
- **No waiting for a job.** `GET /api/me/alerts` records the reader's new matches in `alert_match`, then lists every one
  still to come, soonest first, with how many are new. Today is Hawaii's date, so tonight's meeting never drops off early.
- **Read.** `alert_match.read_at` (migration 133) is set by `POST /api/me/alerts/read`, which the page calls when it shows
  them. An item already emailed still counts as new on the site until the page is opened.
- **`site` as a frequency.** "Only on this website, no email" in Settings → Following. The weekly and daily jobs pick
  readers by their own frequency, so they skip `site`. A place's weekly email is a separate switch and keeps coming. The
  view `email_subscription_daily_count` leaves these topic alerts out.
- **On the page.** The header's bell (`AlertBell.tsx`) links to `/alerts` and shows how many are new. One message a visit
  says so at the bottom of the screen. It leaves after ten seconds, or stays while the reader is on it, and never shows on a
  story or on `/alerts`. Each alert has its agenda or notice, Add to calendar and Send to someone (`MeetingActions`).
- **If the API can't answer** (migration 133 not applied, or the database is down) it says 503, the bell stays away, and
  `/alerts` offers Try again. **Apply migration 133 before deploying this**, or no reader has alerts on the site.
- **An email's stop link** for a topic turns that topic's alerts off everywhere, the website included.
- **Not yet:** alerts on people, elections and single meetings (#2896).

## Texts (#3783, in progress)

Readers will be able to get a text when something they follow is coming up. The owner chose Twilio, starting after the
January 1, 2027 launch ([Text and email providers](text-and-email-providers-decision.md)). The full contract (tables
`user_phone` and `text_send`, the `/api/me/phone` routes, the incoming webhook and the
`python -m core_lib.notify.text_alerts` job) is in #3783. Built so far:

- **Sending module** `packages/core-lib/src/core_lib/sms/` (the contract named `core_lib/text/`, but `core_lib.text`
  is already the text-helpers module, so the package is `core_lib.sms`; decision 2026-12-15): `send(OutgoingText(to, body)) -> SendResult`, with
  transports `console` (the default: logs the segment count and length only, sends nothing), `fake` (in memory, for
  tests) and `twilio` (the Messages API with an API key, through the Messaging Service). `OutgoingText` refuses a
  number that isn't E.164, an empty body, a body without the word STOP, or a body longer than 3 SMS segments.
  `SendResult` carries the segment count, so `text_send.segments` can be stored. A failed delivery is a result with
  the exception's class name only.
- **Incoming signature check** `core_lib.sms.is_valid_signature(auth_token, url, params, signature)`: Twilio's
  HMAC-SHA1 over the URL and the sorted POST parameters. It is False when the token or the header is missing, so the
  incoming route can refuse an unsigned request.
- **Settings** (in `.env.example`): `TEXT_TRANSPORT`, `TWILIO_ACCOUNT_SID`, `TWILIO_API_KEY_SID`,
  `TWILIO_API_KEY_SECRET`, `TWILIO_AUTH_TOKEN` (checks incoming signatures only), `TWILIO_MESSAGING_SERVICE_SID`,
  `TEXT_MONTHLY_LIMIT` (unset means the job sends nothing).
- **Tests:** `packages/core-lib/tests/test_sms.py`. No test reaches Twilio; logs hold no number or body.
- **Tables** (migration `122_user_phone_and_text_send.sql`, models `UserPhone` and `TextSend` in `api/models.py`):
  `user_phone`, one row per reader (PK and FK `user_id`, ON DELETE CASCADE; `phone_e164` UNIQUE and checked as E.164;
  `consent_at`, `consent_version`, `confirmed_at`), and `text_send`, one row per reader and day (`UNIQUE (user_id,
  period_key)`, `status` `sent` or `failed`, `segments`), which never holds a number. The confirm code is never
  stored: `user_phone` keeps its HMAC-SHA256 (`confirm_code_hash`, keyed with the API's signing secret and bound to
  the reader and the number), when it expires, when it was sent and the wrong tries (`confirm_code_expires_at`,
  `confirm_code_sent_at`, `confirm_attempts`); confirming clears them. Both tables are runtime-owned (never mirrored
  to Neon) and `public_reader` can't read them.
- **Phone routes** (`api/routes/phone.py`, signed in, `Cache-Control: no-store`):
  - `GET /api/me/phone` answers `{has_phone, confirmed, last_digits, can_text}` (the last two digits only).
    `can_text` is true only when `TEXT_TRANSPORT=twilio`, so Settings offers texts only where a code can arrive.
  - `PUT /api/me/phone` `{phone, consent_version}` stores the number unconfirmed and texts a 6-digit code (202). US
    numbers only, typed any common way (`core_lib.sms.normalize_us_phone`); anything else is 422. The same number,
    already confirmed, is 200 and texts nothing. A new code at most once a minute and 5 times a UTC day per account, whatever the number, so one account can't text many strangers (429 with `Retry-After`; counted in `codes_sent_on`, `codes_sent_count`). A number
    another account has is 409. A new number must be confirmed again. A failed text is 502 and can be retried at once.
  - `POST /api/me/phone/confirm` `{code}`: the right code sets `confirmed_at`. A wrong one is 400 with
    `attempts_left`; after 5 wrong tries or 10 minutes the code is spent (410).
  - `DELETE /api/me/phone` deletes the row at once (204), the same as STOP.
  - Tests: `tests/test_phone_routes_3783.py` (fake transport, SQLite with foreign keys on, no number or code in the
    logs) and `tests/db/test_user_phone_db_3783.py` (the migration on Postgres: keys, CHECKs, the cascade).

Decisions (cloud worker 8, 2026-12-16): US numbers only, since the sender is a US 10DLC number; the code lasts 10
minutes, allows 5 wrong tries and can be re-sent once a minute, 5 a day per account; a number another account has answers 409 (sign-in is
required to ask, so this tells a stranger nothing they can use at scale); `GET /api/me/phone` is added so Settings can
show the state without sending the number back.

- **Incoming replies** (`api/routes/twilio_incoming.py`): `POST /api/webhooks/twilio/incoming`, called by Twilio.
  - A request without a valid `X-Twilio-Signature` is refused (403) before its fields are used. With no
    `TWILIO_AUTH_TOKEN` every request is refused. The signed URL is `TWILIO_WEBHOOK_URL` (the address entered in
    Twilio) or, when unset, the request URL with the proxy's `X-Forwarded-Proto` and `Host`.
  - STOP and Twilio's other opt-out words (STOPALL, UNSUBSCRIBE, CANCEL, END, QUIT, OPTOUT, REVOKE), or
    `OptOutType=STOP`, delete the sender's `user_phone` row at once. Twilio sends the confirmation and blocks further
    texts itself, so the answer is an empty TwiML `<Response/>`. A database error answers 500, so Twilio retries.
  - HELP or INFO answers who we are, how to stop and where to manage texts. START (UNSTOP, YES) turns nothing back on:
    the reply says to add the number again in Settings, which sends a new code.
  - Anything else gets no reply, and the body is not stored. Logs carry the kind of reply only.
  - Tests: `tests/test_twilio_incoming_3783.py` (signed in the test with Twilio's algorithm, no number or body in the
    logs).

- **The job** `python -m core_lib.notify.text_alerts [--send] [--only-user N]`
  (`packages/core-lib/src/core_lib/notify/text_alerts.py`). Dry run by default: it counts the matches it would record
  and the texts it would send, and writes nothing. Meant to run hourly, so each place's window is met.
  - **Who:** readers whose `user_phone.confirmed_at` is set, with a verified, active sign-in. Stopping all email
    (`user_email_pref.all_off_at`) doesn't stop texts; STOP does, by deleting the number. The job records these
    readers' matches itself (`topic_alerts.match` with its own reader query), since the email job records only readers
    email may reach.
  - **What:** one confirmed item per text, by the email alerts' rule (`match_basis` `agenda_text` or
    `official_notice`, a topic followed with alerts on, in a followed place, dated today or later where the item is):
    the soonest match no text has carried. The text is the topic, the item's own title, the government, the date (and
    time), the item's link, how many more are waiting, and "Reply STOP to end", for example `CommunityOne Navigator, Data
    centers: Regular meeting, Testville, AL, Dec 16 6:00 PM. https://… +1 more. Reply STOP to end`. Every word is
    copied from the `topic_upcoming` row or the topic's name. It aims at one SMS segment: curly quotes and accents are
    made plain so one character can't force a 70-character segment, then the time is dropped, then the title is
    shortened or dropped; the link is never changed, and an item whose link alone passes 3 segments is not texted.
  - **Once:** migration `124_alert_match_text_send.sql` adds `alert_match.text_send_id` (FK to `text_send`, ON DELETE
    SET NULL). The job reads and writes it with raw SQL; it is left off the `AlertMatch` ORM model until the owner
    applies migration 124, so an unmigrated database never breaks an API read. The send sets it in its transaction, so a match is texted
    once; the other matches wait for the next day's text. `email_send_id` is separate, so an item can go out by email
    and by text.
  - **One a day:** `text_send (user_id, period_key)` is claimed in the transaction that sends. Any row for the day,
    sent or failed, means no text that day: a failed text isn't retried the same day, and its item stays untexted for
    the next day's.
  - **9:00 to 20:00 where the place is:** the zone comes from the item's state (`core_lib.meeting_calendar
    .state_time_zone`, states wholly in one zone), and `period_key` is the date there. An item outside its window
    waits for a later run.
  - **Monthly limit:** `TEXT_MONTHLY_LIMIT` counts texts (messages, not segments): `text_send` rows with status
    `sent` whose day falls in the run's calendar month (UTC). Unset means none are sent. When it is reached the job
    stops and its summary (and a warning) says how many readers were left out. Readers are taken soonest item first,
    so the limit cuts the latest ones. The segments of each text are stored on its row.
  - **Logs:** counts only (readers, texts, segments, left out, the month's count). Never a number, a code, a body, a
    user id, a topic or a place; a failed delivery logs the exception's class name only.
  - **Tests:** `packages/core-lib/tests/test_text_alerts.py` (the text, the window, the CLI) and
    `tests/db/test_text_alerts_db_3783.py` (the job on Postgres with the fake transport: confirmed readers only, one a
    day, quiet hours, an unknown zone, the monthly limit and the left-out count, an unset limit, a failed text, a dry
    run that sends and writes nothing, no number or body in the logs).

- **Settings → Following switch** (`web_app/src/components/settings/TextAlertsPanel.tsx`, `web_app/src/lib/phone.ts`),
  below the Email panel:
  - Off by default. Turning it on shows what the reader will get (one confirmed item a text, with its link, at most
    one a day, 9:00 to 20:00 where the place is) and how to stop (reply STOP or turn it off; either deletes the number
    at once; HELP for help), then asks for a US mobile number. The consent wording (version `TEXT_CONSENT_VERSION`,
    `2026-12-17`, sent as `consent_version`) sits right above the "Agree and text me a code" button, with links to the
    Terms of Service and Privacy Policy (#4290).
  - Then the 6-digit code, naming only the number's last two digits, with "Send a new code" and "Remove this number".
    No alert goes out until it is confirmed. Once confirmed, the switch is on and says which number ending texts go
    to; turning it off calls `DELETE /api/me/phone`.
  - The server's errors are said in plain words (wrong code with tries left, expired code, too many codes, a number
    on another account, a failed send). The typed number is cleared once sent; nothing logs or tracks it or the code.
  - Hidden while `GET /api/me/phone` loads or fails, and while `can_text` is false for a reader with no number.
  - Tests: `web_app/src/components/settings/TextAlertsPanel.test.tsx`.
- **Public page** `/text-alerts` (`web_app/src/pages/TextAlerts.tsx`, #4290): what the texts are, the four sign-up steps,
  the consent wording and how to stop, readable without an account because the phone carriers review it. Each step is the
  Settings view (`TextAlertsView`) drawn inert, so it can't send anything. The wording submitted to the carriers is in
  [Text alerts carrier registration](text-alerts-carrier-registration.md).

Decision (cloud worker 4, 2026-12-16): the Settings switch stays hidden until the API can really text
(`TEXT_TRANSPORT=twilio`, the owner's Twilio step), so no reader is asked to wait for a code the console transport only
logs. A reader who already has a number still sees it and can remove it.

Decisions (2026-12-16, the job):

- **Unknown time zone.** A place in a state split across zones (Texas, Florida, Indiana and others) or with no state is
  texted only while it is 9:00 to 20:00 in every zone it could be in: Eastern and Pacific for the lower 48 (12:00 to
  20:00 Eastern), Alaska and Hawaii-Aleutian for Alaska. A shorter window, but never early or late for anyone.
- **The monthly limit counts messages,** since the setting is the most texts a month and nearly every text is one
  segment.
- **One item a text,** the soonest, with a count of the rest, so a text stays one segment and every item it names has
  its link.
- **A failed text isn't retried the same day:** `text_send` has no attempts count, and a second try the same day could
  double-text a reader if the first did arrive.

Not built yet: the Settings → Following switch.

## Tests

- Fake transport: the headers, the footer, the postal address, and refusal to send without them.
- Tokens: round trip, a changed byte fails, scope `all` stops everything.
- Opt-in: a new place follow is on; a follow from before migration 120 stays off; turning off stops the next send.
- No email in a quiet week; no second email for the same week after a rerun.
- Alerts: `agenda_text` matches; `place_discussed_before` never does; a topic in a place the reader doesn't follow
  doesn't match; a match is never sent twice. As built: `tests/db/test_topic_alerts_db.py` (matching, the daily
  email, the weekly section, a topic stop link, an unfollow during the run, a serving database without
  `topic_upcoming`), `packages/core-lib/tests/test_topic_alerts.py` (lines, links, escaping, stop-link tokens),
  `tests/test_email_prefs_routes.py`, `tests/test_follows_routes.py` (a topic follow turns alerts on) and
  `web_app/src/components/TopicAlertSwitch.test.tsx`.
- No address in logs (`caplog` holds no `@`).
- Account deletion removes every row above.

## Email-only sign-up (#4251)

How it works, in plain words. A reader who is not signed in types an email address on a town page and taps once. We
store a pending row in `public.newsletter_signup` (migration 130) and send one email, "Confirm Our Town Weekly ·
Tuscaloosa", with one link: `<site>/newsletter/confirm?token=...`. The token is random; only its SHA-256 is stored.
Opening the link shows a page with a button. The page's button sends `POST /api/newsletter/confirm`; a GET (a mail
scanner following the link) changes nothing. Pressing it finds the account with that address (any letter case) or makes
one (verified, active, no sign-in provider, so a later Google or other sign-in with the same address joins the same
account), turns on that one place's weekly email and deletes the pending row. It signs nobody in and shows no account
data. A deactivated account is never turned back on (the link answers 410).

**The button (#5385, owner 2026-12-25).** Every place this is offered starts as one **Subscribe** button
(`NewsletterSignup.tsx`); no address is asked for first. Signed out, the tap shows the address field and says how often
the email comes and how to stop it. Signed in, the tap asks to confirm: `POST /api/follows` (and
`PUT /api/follows/notify` for a place followed with email off), with no confirmation email. "You're subscribed" shows
only when the server says the email is on, and not for a reader who stopped all email. When `available` is false, a
signed-out tap says we can't sign them up by email alone and offers sign-in.

As of 25 December 2026 nothing sends the email by itself: the weekly job has no Monday schedule and has never run in
`weekly-edition.yml`, and `www.communityone.com` answers 404 to `/api/newsletter/status`.

- `GET /api/newsletter/status` answers `{available}`. True only when the transport is not `console` and
  `EMAIL_TOKEN_SECRET`, `PUBLIC_SITE_URL`, `EMAIL_FROM` and `EMAIL_POSTAL_ADDRESS` are all set. When false the Subscribe
  button offers sign-in and shows no form.
- `POST /api/newsletter/subscribe` `{email, jurisdiction_id, consent_version, website}` always answers 202
  `{"status":"check_email"}`: the same for a new address, one with an account, one already subscribed, one pending, and
  a filled honeypot (`website`, which sends and stores nothing). 422 means malformed input, 404 a place we don't serve,
  503 that real email can't be sent, 429 (with `Retry-After`) a limit. The mail goes after the response. An address
  already subscribed to that place gets no mail; a pending one gets a new link at most 3 times in all, at least 10
  minutes apart (each new link replaces the old one).
- Limits, per API process: 10 an hour per IP (burst 5), 6 an hour per address (burst 6), 300 an hour overall (burst 300).
  Every well-formed request counts, whatever it would have done, so a 429 never tells anyone whether an address has an
  account.
- Pending rows are deleted 7 days after their last confirmation email, on each subscribe call, and a link older than that
  answers 410.
- If the reader had earlier chosen "stop all email", confirming clears that, but their other places and topics are turned
  off in the same step (an unsubscribe record is kept for each), so only the confirmed place mails again.
- The confirmation email is a separate message type, `core_lib.email.ConfirmationEmail`. It has the same sender,
  Reply-To and postal address checks, no stop links (there is no account yet) and the footer "If you didn't ask for this,
  ignore this email and nothing more will come." `OutgoingEmail` and its checks are unchanged. Every weekly email after
  that carries the usual stop links.
- No address, token, or place with an address is logged or put in a span; spans carry an outcome word only. Account deletion
  removes the address's pending row. The weekly job needs no change: a confirmed sign-up is an ordinary `social_follows`
  row with `notify` on, which `READERS_SQL` already reads (test: `tests/test_newsletter_routes_4251.py`).

Where the box shows (`web_app/src/components/NewsletterSignup.tsx`): at the end of a town's Front Page, Meetings and Show me
my money pages (the "Get Our Town Weekly" button at the top of every town page opens it), on each weekly edition and its
archive, and on the "What you can do" screen of a data story when the reader has picked a town. A signed-in reader gets the
one-press follow there instead. A browser that has confirmed a place isn't asked about it again; it keeps the place id only.

Roll back. Switch it off without touching data: set `NEWSLETTER_EMAIL_SIGNUP=off` on the API. The status route then answers
`available: false`, the pages show the follow button as before, and subscribe answers 503. Never unset `EMAIL_TOKEN_SECRET`
to do this: the stop links in emails already sent need it. To remove the
table, drop `public.newsletter_signup` (pending sign-ups are lost; those readers sign up again). Confirmed
subscriptions are `social_follows` rows and stay; a reader turns one off from any email or from Settings.

What the owner must set on production. Apply migration 130 (the owner's call, never an agent). Set `EMAIL_TRANSPORT=smtp`
with its `SMTP_*` values, `EMAIL_TOKEN_SECRET` (32 or more characters), `PUBLIC_SITE_URL`, `EMAIL_FROM` and
`EMAIL_POSTAL_ADDRESS` (see "Owner steps before the first real email"). Until all are set the form never shows. The limits
live in memory in each API process, so with several processes each keeps its own count.


## Not in this design

- Email-only sign-up with no confirmation step (it always needs the link, Decision 4).
- Partner embeds and API keys (project 3).
- AI-written top stories.
- Bounce and complaint handling beyond Azure's own suppression list.
