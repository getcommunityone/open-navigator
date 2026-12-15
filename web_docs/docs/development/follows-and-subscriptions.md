---
title: Follows and subscriptions
description: One follow model for places, local leaders and topics, the API, the Follow button, how follows are counted, the privacy rules, and what isn't built yet.
---

# Follows and subscriptions

The two launch products count success in follows. **My Places** counts subscriptions to places and follows of local
leaders. **Data Stories** will count topic alerts, which build on the same model. This page describes that one model
(#3569, fix 2 of the 2026-12-14 conversion audit).

## The model

A follow is one row in `public.social_follows`, the table that already holds user, organization and tag follows
([Social follows](./social-follows.md)). A row holds the reader's `follower_id`, the `target_type`, the target's id and
`created_at`. Nothing more.

| `target_type` | `target_uid` holds | Example page |
|---|---|---|
| `place` | `jurisdictions.jurisdiction_id` | `/jurisdiction/:jurisdictionId/meetings` |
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
| `POST /api/follows` with body `{target_type, target_id}` | required | `{target_type, target_id, following: true, follower_count, created}`. `created` is true only when this call stored a new row. |
| `DELETE /api/follows?target_type=&target_id=` | required | `{…, following: false, follower_count, created: false}`. Unfollowing something you don't follow is not an error. It skips the target check, so a reader can always drop a follow. |
| `GET /api/follows?target_type=&target_id=` | required | `{follows: [{target_type, target_id, label, url, created_at}]}`, newest first. Both filters are optional. A page uses them to ask "do I follow this?". `label` and `url` are null for a target the site no longer serves. |
| `GET /api/follows/count?target_type=&target_id=` | public | `{target_type, target_id, follower_count}`: the real number of rows, 0 when there are none, and nothing about who. 404 for a target the site doesn't serve. |

Without sign-in, the three private routes answer 401. `/api/social/*` now does the same: those routes used to answer 500
when signed out.

**Never cached.** Every answer sends `Cache-Control: no-store`, and nginx stores an `/api` answer only when the API asks
it to. None of these routes is on the response cache allowlist in `api/main.py`.
`tests/test_response_cache_allowlist_3540.py` classifies `/api/follows` as never and `/api/follows/count` as short (it
changes with every follow). The web client sends the sign-in token to `/follows` (`AUTH_PATH_PREFIXES` in
`web_app/src/lib/api.ts`).

## Follow button

`web_app/src/components/FollowTargetButton.tsx`, with the data hook in `web_app/src/lib/follows.ts`.

- **Where it appears:** the place page (`/jurisdiction/:jurisdictionId/meetings`, under the place's name), the person
  page (`/person/:id`, under the name), and every People Finder card (`/people`). Settings → Following lists followed
  places and leaders, each with Unfollow.
- **Counts:** the count beside the button is the server's number. While it loads, or when it can't be loaded, nothing is
  shown. People Finder cards show no count. The old random follower count (`Math.random() * 500`) is gone (CLAUDE.md "No
  Fabricated Data").
- **Counts for signed-in readers only.** The page asks for the count only when the reader is signed in. An anonymous
  page view, or a crawler running the page, then never wakes the database, so cached pages stay database-free (#3544,
  #3547). A signed-out reader sees the button with no count. `GET /api/follows/count` itself stays public.
- **Signed out:** a click opens a small sign-in prompt (Google, Facebook, GitHub). Signing in returns to the same page.
- **Not a leader:** for a signed-in reader, the person page hides the button when the count answers 404, for example for
  a non-official MDM person on the private API.
- **Lists:** People Finder loads the reader's leader follows once and passes each card's state, rather than making one
  call per card.

## Counting

- **GA:** one key event, `subscribe`, with `content_type` = `place`, `leader` or `topic`, plus `item_id` and
  `state_code`. It fires only after the API answers `created: true`: never on the click, and never for a follow that was
  already there ([Analytics events](./analytics-events.md)). GA undercounts, because it doesn't load for Do Not Track or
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

## Not built yet

| What | Issue | Why not yet |
|---|---|---|
| Email delivery: a provider, sender, one-click unsubscribe and CAN-SPAM footer | #3576 | Designed in [Weekly email and alerts](weekly-email-and-alerts-design.md): Azure email from support@communityone.com (owner, 2026-12-14). |
| Weekly place paper email sign-up and the Monday send | #3577 | Needs email delivery and rebuilt local editions (#3555). |
| Topic and place alerts on this model | #3578 (see also #2896) | Needs email delivery. Alerts go only for confirmed agenda items, not guesses. |
| Follow button on story pages (topic follows) | #3578 | The API accepts `topic` today. The button comes with alerts, so a topic follow does something. |
| Limits: follows per reader, emails per week | owner decision | Listed in the audit's owner decisions. |
