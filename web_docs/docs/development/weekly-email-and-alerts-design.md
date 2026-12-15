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

Status: approved (owner delegated review, 2026-12-14). Built: #3576 (sending and unsubscribe) and #3577 (the weekly
place paper email; see "As built (#3577)"). Not built yet: #3578 (topic alerts). No real email has gone out: the owner
steps below come first.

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
   click: "Follow · you'll get This week in [place] by email on Mondays". The reader can turn it off on the place page,
   in Settings → Following, or from any email.
3. **Follows made before this ships stay off.** Those readers never saw that line, and AGENTS.md says never email a
   person who hasn't asked. Settings → Following shows them the switch.
4. **Signed-in readers only.** Sign-in addresses come from Google, Facebook, GitHub or Hugging Face, which have already
   checked them (`user.is_verified`), so no extra confirmation email is needed. An email-only sign-up without an
   account needs bot protection and double opt-in. It is a later issue, not this design.
5. **Alerts go in the weekly email by default.** A reader who follows a topic gets "Your topics this week" in the Monday
   email. They may switch alerts to daily: one email on any day with a new match, and none on other days.
6. **An alert is a confirmed agenda item only.** A row of `public.topic_upcoming` whose `match_basis` is `agenda_text`
   or `official_notice`, in a place the reader follows. `place_discussed_before` and `hosted_by_org` are guesses or
   other people's events and never alert. A reader who follows topics but no place sees "Follow a place to get alerts
   for this topic" on the topic page.
7. **No radius alerts.** #2896 asked for "anything within N miles of a point". Keeping a point breaks the rule that a
   looked-up address is used, not stored, and a followed place already covers it. `POST /api/alerts/proximity` is left
   as it is; deleting it is a separate owner call.
8. **Nothing new is written.** The email shows the same served fields as the web edition (#3555): the top decision's
   title word for word, up to 3 lines each of Decisions made, Meetings held and Coming up, each linked to its record.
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
- a footer that says why the reader gets it ("You follow Tuscaloosa on Open Navigator"), the postal address
  (`EMAIL_POSTAL_ADDRESS`), a link per place or topic to stop it, and "Stop all email from Open Navigator";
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

- `GET /api/unsubscribe?token=` answers what the token would stop ("Stop This week in Tuscaloosa?") for the page
  `/unsubscribe?token=`, which has one button. Public, no sign-in, `Cache-Control: no-store`.
- `POST /api/unsubscribe` with the token does it at once. Mail apps' one-click button calls this.
- Stopping takes effect before the next send and is recorded in `email_unsubscribe_event`.
- A bad or altered token gets a plain "This link isn't valid; sign in to change your email settings" and a 400.

## Data

One migration, `packages/hosting/scripts/neon/migrations/120_email_and_alerts.sql`, on the API database.

| Table or column | What it holds |
| --- | --- |
| `social_follows.notify boolean NOT NULL DEFAULT false` and `notify_changed_at timestamptz` | For a place, it is in the weekly email. For a topic, it alerts. `CHECK (notify = false OR target_type IN ('place','topic'))`. |
| `user_email_pref` | PK and FK `user_id` (ON DELETE CASCADE); `alert_frequency text NOT NULL DEFAULT 'weekly' CHECK (alert_frequency IN ('weekly','daily'))`; `all_off_at timestamptz` (stop all email); `updated_at`. |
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
- `GET` and `POST /api/unsubscribe` (public, above).

GA gets `subscribe` with `content_type=weekly_email` or `topic_alert` after the server confirms, and `unsubscribe`
with the same values. Neither carries an id or an address.

## Jobs

Both run on GitHub Actions (free), never on paid compute.

- `python -m core_lib.notify.weekly_email --week YYYY-MM-DD`. Dry run is the default: it prints how many readers would
  get an email and how many places each holds, and writes nothing. `--send` sends; `--only-user N` sends to one reader
  (the owner's own account, for a test). It reads readers and follows from the API database (`API_DATABASE_URL`) and
  editions from the serving database (`EDITIONS_DATABASE_URL`).
- `python -m core_lib.notify.alerts`: records new `alert_match` rows since the last run, then sends the daily alert
  emails for readers who chose daily. Same dry-run default.
- Workflow: a second job in `.github/workflows/weekly-edition.yml`, after the editions are published. It is started by
  hand with dry run on until the owner approves the Monday schedule, the same rule as the editions.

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
| 3 | #3578 | Alert matching, daily alerts, `email-prefs`, "Your topics this week", the topic follow button. |

## As built (#3577)

- **API** (`api/routes/follows.py`). `POST /api/follows` for a place stores `notify = true` and `notify_changed_at`, and
  answers `weekly_email`, read back from the stored row: a place followed before migration 120 stays off, also when it
  is followed again. `GET /api/follows` gives each follow's `notify`. `PUT /api/follows/notify`
  `{target_type: place|topic, target_uid, on}` answers `{target_type, target_uid, on, changed}`; 404 when the reader
  doesn't follow that target; turning it off records `email_unsubscribe_event` with `via='settings'` only when it
  changed something. All send `Cache-Control: no-store`; none is on the response cache allowlist. The follow routes now
  need migration 120 on the API database.
- **Web.** The place follow button reads "Follow · you'll get This week in [place] by email on Mondays" before the
  click (`FollowTargetButton.tsx`). Once followed, the place page shows the switch "This week in [place] by email on
  Mondays: on/off" (`WeeklyEmailSwitch.tsx`), and Settings → Following shows the same switch for every followed place.
  The switch shows only the server's setting; while it is unknown, nothing is shown.
- **GA.** A new place follow that the server says turned the email on fires `subscribe` twice: `content_type=place`
  (as before) and `content_type=weekly_email` (no id). The switch fires `subscribe` or `unsubscribe` with
  `content_type=weekly_email` when the server says it changed.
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

## Tests

- Fake transport: the headers, the footer, the postal address, and refusal to send without them.
- Tokens: round trip, a changed byte fails, scope `all` stops everything.
- Opt-in: a new place follow is on; a follow from before migration 120 stays off; turning off stops the next send.
- No email in a quiet week; no second email for the same week after a rerun.
- Alerts: `agenda_text` matches; `place_discussed_before` never does; a topic in a place the reader doesn't follow
  doesn't match; a match is never sent twice.
- No address in logs (`caplog` holds no `@`).
- Account deletion removes every row above.

## Not in this design

- Email-only sign-up without an account.
- Partner embeds and API keys (project 3).
- AI-written top stories.
- Bounce and complaint handling beyond Azure's own suppression list.
