---
pr: 3667
branch: feat/3578-topic-alerts
title: "feat(alerts): topic alerts on the follow model, daily alerts and email settings"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: read-only reviewer subagent (rubric + AGENTS.md + design doc); findings verified by reading the code and running the tests
reviewed_range: origin/main...ee2415b88 (4 commits) plus the working-tree test fix; fixes in d87a9da8d
verdict: approve-with-nits
---

# PR Review: topic alerts on the follow model (#3578)

## Summary

The PR adds topic alerts on the follow model:

- **Matching.** Alerts are recorded in `alert_match`, only for `topic_upcoming` rows with `match_basis` `agenda_text` or
  `official_notice`.
- **Weekly email.** It gains a "Your topics this week" section.
- **Daily job.** `core_lib.notify.alerts` sends the daily alert email, with dry run as the default.
- **API.** `GET`/`PUT /api/me/email-prefs`. A new topic follow turns `notify` on and answers `topic_alerts`.
- **Web.** A topic alerts switch, an email settings panel and a Topics tab in Settings → Following.
- **Workflow.** `topic-alerts.yml`, run by hand only.

The claim, the send, its record and marking the matches share one transaction, with the matches locked inside it. An
alert therefore goes out once, and a stop, an unfollow or a change of frequency during a run takes effect before that
send. Dry runs write nothing. Logs hold counts only. No Critical findings.

The review raised one Important finding: alerts for `agenda_text` items (the main kind) named only the state code,
because the mart leaves `jurisdiction_name` NULL on those rows and the test fixture filled it in. Fixed in d87a9da8d
(see Resolution).

## Scope of Change

- Files changed: 37, about +3,250 / −160, including the generated `api.types.ts`.
- Areas: api, web_app, web_docs, packages (core-lib), ci.
- Commits reviewed:
  - 45720c473 `feat(api): topic follows turn alerts on, and GET/PUT /api/me/email-prefs`
  - 9f6dbaaed `feat(email): topic alert matching, daily alerts and "Your topics this week"`
  - 9b2045656 `feat(web): topic follow button with alerts, alerts switch and email settings`
  - ee2415b88 `docs(email): topic alerts as built`

## CI Status

The review ran locally. CI is checked on the final head in the PR. The repository's automated rubric review (#648,
github-actions) ran on d87a9da8d: no secrets found, no findings, verdict `approve`. Its file was merged into this one.

## Scans

- **Secrets:** clean. The workflow reads only `${{ secrets.* }}`. The tests use `example.test` addresses and a dummy
  secret.
- **Fabricated data:** clean.
  - Each alert line is copied from its `topic_upcoming` row: the title, else the board, else the source label.
  - A row with no http(s) link or no date is dropped.
  - No matched passage, no `<mark>`, no AI text. The tests assert that passages and guesses are absent.
- **Personal data:** clean.
  - The address is read from `"user".email` inside the claim. It is never stored or logged.
  - Logs and the CLI summaries hold counts only. Database errors log only the class name.
  - The `email_prefs` spans and logs carry the setting, never the user.
  - `ONLY_USER` is set on one workflow step only.
  - The DB test asserts that `caplog` holds no `@`, topic slug or place id.
- **Destructive data changes:** none. There is no migration: the PR uses the tables from migrations 120 and 121.

## Strengths

- **One shared claim.** Both jobs use `deliver` and `claim_and_send`. The `email_send` claim,
  `CLAIM_PENDING_SQL ... FOR UPDATE OF m`, the record and `ATTACH_SQL ... AND email_send_id IS NULL` run in one asyncpg
  transaction.
  - Both lockers take rows in the same order, so they can't deadlock.
  - Under READ COMMITTED, a second job that waits on the lock checks `email_send_id IS NULL` again, so it drops rows the
    first job already sent.
- **Failed sends and retries.** A failed send leaves its matches unmarked, so the retry or the next email carries them.
  A retry whose matches a later email already carried finds nothing to send and rolls back.
- **Changes during a run.** The claim re-reads the frequency, `all_off_at`, `is_verified`, the topic's `notify` and the
  place follow. `STILL_ON_SQL` uses a LEFT JOIN, so a reader with only topic alerts still resolves.
- **Guesses never alert.** They are filtered when matching (`ITEMS_FOR_SQL`) and again at send time (`DETAILS_SQL`).
- **Reruns are safe.** The `UNIQUE (user_id, topic_upcoming_id)` key with `ON CONFLICT DO NOTHING` stops duplicate
  matches. Joining `"user"` in `RECORD_SQL` keeps a deleted account from failing the batch.
- **CAN-SPAM.** Each topic has its own stop link, with a topic-scope token that the existing unsubscribe route accepts.
  Every email also has a stop-all link and the RFC 8058 one-click header. `check_sender` enforces the postal address.
- **Workflow.** Runs by hand only (`workflow_dispatch`), with `dry_run: true` by default and the cron commented out. It
  warns and stops when a secret is missing. Inputs are passed through env, never interpolated into the script.
- **API.**
  - Both routes use `require_auth`.
  - Every answer sends `no-store`, including the 500 path.
  - The route is listed as never cached, and `/me` is in `AUTH_PATH_PREFIXES`.
  - `GET` writes no row.
  - A race on `IntegrityError` is retried once.
  - The unsubscribe event is written only when the call actually stopped all email.
- **Frontend.** It shows only the server's state, and nothing while that state is unknown. GA fires only after the
  server's `created` or `changed`, and never carries an id.
- **No regression for place-only readers.** The weekly email behaves as before: `test_weekly_email_db.py` passes
  unchanged. A serving database without `topic_upcoming` degrades with one warning, and a test covers it.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

1. **The government's name is missing from `agenda_text` alerts.** (`topic_alerts.py`: `DETAILS_SQL` and `alert_item`.)
   - **Problem.** The mart writes `null::text as jurisdiction_name` for every `agenda_text` row
     (`dbt_project/models/marts/topic_upcoming.sql`, `agenda_items`). Alert lines therefore read "AL · Test City
     Council: …", and the daily subject reads "… in AL".
   - **Why the tests missed it.** The fixtures filled the name in on those rows.
   - **Fix.** Take the name from the served `jurisdictions` table, and make the fixtures leave it empty as the mart does.

### 🔵 Nits

1. **The topic-only weekly heading shows last week's dates.** The heading carries the dates of the last full week,
   while the alert items are still to come. Drop the dates.
2. **Items after the fifth are marked as sent but never listed.** They are counted only as "And N more". Either mark
   just the listed items, or document that the count counts as carried.
3. **`RunCounts.readers` now includes topic-only readers.** Its comment still says place readers. Update the comment.
4. **`TOPIC_NAMES_SQL` doesn't filter to curated topics.** A CivicSearch theme with the same slug and a lower id could
   name the alert. Add `source = 'curated'`.
5. **The design's Jobs section still puts the alerts job in `weekly-edition.yml`.** Add a pointer to
   `topic-alerts.yml`.

## Resolution (d87a9da8d)

| Finding | Status |
|---|---|
| Important 1 | Fixed. `DETAILS_SQL` takes `coalesce(row name, jurisdictions.display_name, name)` through a LATERAL lookup on the served `jurisdictions` table. Without that table, it falls back to the row's own name. Every `agenda_text` fixture row now has `jurisdiction_name = NULL`, as in the mart, and the tests still expect "Testville, AL". A unit test pins the state-only fallback. |
| Nit 1 | Fixed. A topic-only weekly email is headed "Your topics this week", with no dates. |
| Nit 2 | Fixed. Only the listed items (`TopicAlerts.shown`, `MAX_ITEMS = 5`) are marked as sent. The rest go in the next email while they are still to come. A new DB test sends 7 items: the first email lists 5 plus "And 2 more", and the next day's email lists the other 2. |
| Nit 3 | Fixed. The comment is updated. |
| Nit 4 | Fixed. `AND source = 'curated'` is added. The fixture adds a CivicSearch theme with the same slug, and the test asserts that its name never appears. |
| Nit 5 | Fixed. The Jobs section points to `topic-alerts.yml`. |

Also found while rerunning the full web suite:

- `TopicStory.test.tsx` rendered the new follow button without an `AuthProvider`. It now mocks a signed-out reader.
- The `FollowState` fixture in `FollowTargetButton.test.tsx` gains `topic_alerts`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `feat/3578-…`. The PR and the design page explain where the build departs from the issue: `/follows/notify` instead of `/follows/alerts`, no place alerts, radius alerts dropped. |
| Conventional Commits | Pass | |
| No fabricated data | Pass | |
| New Python in `packages/` | Pass | `python -m core_lib.notify.alerts`. |
| Keys and migrations | Pass | No new tables. |
| Scope label matches content | Pass | After Nit 1. |
| Telemetry and logging | Pass | Spans on the routes; loguru in packages; counts only. |
| Tests | Pass | |
| Docs | Pass | "As built (#3578)", follows and subscriptions, analytics events. |

## Test Coverage

Local runs:

- Unit and route tests: `packages/core-lib/tests/test_topic_alerts.py`, `test_weekly_email.py`,
  `tests/test_email_prefs_routes.py`, `test_follows_routes.py`, `test_response_cache_allowlist_3540.py`.
- DB tests on a throwaway Postgres: `tests/db/test_topic_alerts_db.py`, `test_weekly_email_db.py`, `test_follows_db.py`,
  `test_email_and_alerts_db.py`, `test_public_reader_no_personal_tables.py`.
- vitest: the full suite. The one other failure, a `SiteHeader` CSS test, timed out once and passed on rerun.

Not covered: two jobs racing on the same reader. The reviewer judged it correct by reading the code.

## Verdict

**approve-with-nits.** The Important finding and every nit are fixed in d87a9da8d. Merging waits for the owner, as the
task asked.
