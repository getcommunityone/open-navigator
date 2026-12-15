---
title: Social follows
description: The social_follows table, the target types it allows, the two key spaces, and the migrations that shaped it.
---

# Social follows

`public.social_follows` holds one row per follow: a signed-in user (`follower_id`) following a user, an organization,
a tag (a cause), a place, a local leader or a topic. Places, leaders and topics are the launch follow model, with their own
routes in `api/routes/follows.py` ([Follows and subscriptions](./follows-and-subscriptions.md), #3569). The API routes are in `api/routes/social.py`, the ORM model is `SocialFollow` in
`api/models.py`, and the migrations are in `packages/hosting/scripts/neon/migrations/`. The table is a runtime table:
the running app writes it, and it holds personal data, so it is left out of `make backup-public`
([quickstart](../quickstart.md)).

## Target types and keys

| `target_type` | Key column | Key | Written by |
|---|---|---|---|
| `user` | `target_id` | `user.user_id` | `POST /api/social/follow/user/{id}` |
| `organization` | `target_uid` | `mdm_organization.master_org_id` | `POST /api/social/follow/organization/{id}` |
| `tag` | `target_uid` | `tag.tag_id` (for example `everyorg|climate`) | `POST /api/social/follow/tag/{tag_id}` |
| `place` | `target_uid` | `jurisdictions.jurisdiction_id` | `POST /api/follows` (#3569) |
| `leader` | `target_uid` | `person_government.person_id` (the official's id) | `POST /api/follows` (#3569) |
| `topic` | `target_uid` | curated topic slug (`curated_topics.csv` `query_id`) | `POST /api/follows` (#3569) |
| `official` | `target_id` | allowed by the CHECK, from the 085 backfill | no current route; leaders use `leader` |

Exactly one of `target_id` and `target_uid` is set. Two partial unique indexes enforce one follow per target:
`uq_social_follow_intid` (`follower_id, target_type, target_id` where `target_uid` is null) and `uq_social_follow_uid`
(`follower_id, target_type, target_uid` where it is not).

The CHECK `social_follows_target_type_check` allows `user`, `official`, `organization`, `tag`, `place`, `leader` and
`topic`.

Every route in `api/routes/social.py` and `api/routes/follows.py` needs sign-in and answers 401 without it, except
`GET /api/follows/count`. Until #3569 the social routes used `get_current_user`, which returns nothing when signed out,
so they answered 500.

## How it got here

| Migration | What it did |
|---|---|
| 085 | Folded four follow tables into `social_follows`, with `CHECK (target_type IN ('user', 'official', 'organization', 'cause'))`. |
| 093 | Added `target_uid` and the two partial unique indexes; organization follows moved to `master_org_id`. |
| 099 | Moved cause follows to the tag taxonomy (`target_type = 'tag'`) and dropped the `cause` table. It did not widen the CHECK. |
| 117 | Replaced the CHECK so it allows `tag` (#1629). Until then every tag follow failed with a CHECK violation, a 500. `cause` is kept only while a cause row remains; re-running 099 converts those rows. |
| 118 | Added `place`, `leader` and `topic` to the CHECK. It also re-applies 117 on a database that skipped it, as the local API DB had. It adds the index `idx_social_follows_type_uid` and the view `public.follow_daily_count` (#3569). |

Migrations target the dev database only (`NEON_DATABASE_URL_DEV`). Applying one to production is the owner's call.

`tests/db/test_social_follows_tag_db.py` runs 085, 093, 099 and 117 in order on a throwaway Postgres and calls the
tag-follow route with a real session. `tests/db/test_follows_db.py` does the same for 118 and the place, leader and topic
routes ([database tests](database-tests.md)).
