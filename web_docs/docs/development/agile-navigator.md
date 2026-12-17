---
sidebar_position: 68
title: agile_navigator, the private operations database
description: Why keys, data requests, API access, tech grants and donations live in a separate private database, its tables, how it is published to Lakebase, and the build order.
---

# agile_navigator, the private operations database

[#2908](https://github.com/getcommunityone/open-navigator/issues/2908). Owner decision, 2026-12-09.

2026-12-11: the admin pages over this database move to the private repo getcommunityone/agile-navigator ([#3125](https://github.com/getcommunityone/open-navigator/issues/3125), its epic AN-7), and data requests move there as AN-7.2. New admin work happens there, not in this repo (AGENTS.md, "Admin pages live in agile-navigator", [#3248](https://github.com/getcommunityone/open-navigator/issues/3248)).

## The decision

Some of what we run the project with is private: which keys we hold and when they expire, who we have asked for data
and what they said, and who gave us money. None of it belongs in `open_navigator`, the warehouse whose `public` schema
feeds the site, and none of it belongs in public GitHub issues.

It lives in a separate database, **`agile_navigator`**:

- **Local first.** `agile_navigator` sits on the local cluster (localhost:5433) next to `open_navigator`, with no
  shared tables. The admin pages read and write it. It's the master copy.
- **Published on request.** `python -m agile.publish --target lakebase` copies it to a Lakebase database of the same
  name. That job is separate from the warehouse publish (`hosting.neon.sync_public_to_neon`). It refuses any target
  whose database isn't `agile_navigator`, and it runs only when the owner says so.
- **Never public.** No dbt model reads it, no `public` view exposes it, and no public API route serves it. Every route
  over it is admin-only (`require_admin`).
- **Donations only.** CommunityOne Navigator is a nonprofit and will stay one (owner: "we will never be anything but non
  profit"). There is no investment or securities crowdfunding.

## Tables

Every table has a primary key, and every relationship has a foreign key (`CLAUDE.md`, "Data Pipeline Standards").
Money is stored as whole cents (`bigint`). Dates are `date`, and moments are `timestamptz`. Tables are created by
versioned SQL migrations in `packages/agile` (`python -m agile.migrate`), not by dbt: these are records people enter,
not data we transform.

### credential: one row per `.env` setting that holds a secret

| Column | Type | Notes |
|---|---|---|
| `credential_id` | bigint PK | |
| `env_var` | text UNIQUE NOT NULL | The setting's name, for example `YOUTUBE_API_KEY_2` |
| `provider` | text NOT NULL | For example Google Cloud, GitHub, Hugging Face |
| `account` | text | Which account or project it's under |
| `purpose` | text | What uses it |
| `obtained_on` | date | |
| `expires_on` | date | Null when it doesn't expire or isn't known |
| `expiry_source` | text | `provider` (read from the provider's API), `manual` or `none` |
| `renew_url` | text | Where to renew or rotate it |
| `plan_tier` | text | Free, billed, prepaid credit and so on |
| `status` | text | `active`, `out_of_credit`, `revoked` or `unknown` |
| `data_request_id` | bigint FK → `data_request` | The API-access request that got it, if any. Added by #2910's migration, which creates `data_request` |
| `notes` | text | Rejected if it looks like a key |
| `last_checked_at`, `created_at`, `updated_at` | timestamptz | |

**The key itself is never stored.** No column can hold it, and a test checks that no value-like column exists. The
page shows whether each setting is filled in `.env` (`is_set`), the days to expiry, and a flag for anything that
expires within 30 days. `python -m agile.credentials sync` adds a row for each key-like name in `.env` (names only)
and reads expiry dates where the provider reports them (GitHub does, in a response header); the rest are entered by hand.

### data_request: one row per ask to one organization

This covers the three kinds the admin page already shows ([#2869](https://github.com/getcommunityone/open-navigator/issues/2869)):
data requests, API access requests and tech grants.

| Column | Type | Notes |
|---|---|---|
| `request_id` | bigint PK | |
| `kind` | text NOT NULL | `data`, `api_access` or `tech_grant` |
| `organization` | text NOT NULL | |
| `source_name`, `source_url` | text | The source or program asked about |
| `send_to` | text | Address or form |
| `channel` | text | `email`, `contact_form` or `other` |
| `contact_seen_at` | text | Where we found the address |
| `draft_url` | text | |
| `status` | text NOT NULL | `drafted`, `sent`, `replied`, `granted`, `declined`, `referred`, `bounced` or `no_contact` |
| `requested_on`, `expected_reply_on`, `granted_on`, `renews_on` | date | Never guessed: null when unknown |
| `value` | text | Seats, credit or discount, as the program states it |
| `referred_to_request_id` | bigint FK → `data_request` | The request opened for the source they pointed us to |
| `github_issue_number` | int UNIQUE | The issue it was imported from |
| `created_at`, `updated_at` | timestamptz | |

### data_request_event: one row per thing that happened on a request

| Column | Type | Notes |
|---|---|---|
| `event_id` | bigint PK | |
| `request_id` | bigint FK → `data_request` NOT NULL | |
| `occurred_on` | date NOT NULL | |
| `kind` | text NOT NULL | `sent`, `reply`, `auto_ack`, `bounce` or `note` |
| `summary` | text NOT NULL | What they said, in our words |
| `created_at` | timestamptz | |

The status categories and when to use each are in [Data requests to publishers](./data-requests.md).

### donation_campaign, donor, donation

| Table | Grain | Columns |
|---|---|---|
| `donation_campaign` | one row per campaign | `campaign_id` PK, `name`, `platform`, `url`, `goal_cents`, `starts_on`, `ends_on`, `status` (`planned`, `live`, `closed`) |
| `donor` | one row per person or organization that gave | `donor_id` PK, `display_name`, `email` UNIQUE, `is_anonymous` (default false), `email_opt_in` (default false), `created_at` |
| `donation` | one row per gift | `donation_id` PK, `campaign_id` FK, `donor_id` FK, `amount_cents` (> 0), `currency` (default `USD`), `received_on`, `is_recurring`, `platform`, `platform_ref`, `receipt_sent_on`; UNIQUE (`platform`, `platform_ref`) so a gift is never counted twice |

- **Donor details stay here.** Names and emails never reach `open_navigator`, the public API, logs or the site.
- **Anonymous means anonymous.** An anonymous donor is never named outside the admin page.
- **Email only with consent.** A donor gets email only with `email_opt_in`, and every email says who it's from, why
  they're getting it and how to opt out (CAN-SPAM; AGENTS.md "Contact").
- **Totals are real.** Raised totals are summed from `donation` rows. With no rows, the page shows that nothing has
  been raised, never a placeholder (`CLAUDE.md`, "No Fabricated Data").

## Admin pages

| Page | Reads and writes |
|---|---|
| `/admin/credentials` | `credential` |
| `/admin/data-requests` | `data_request`, `data_request_event` (moved from GitHub issues) |
| `/admin/donations` | `donation_campaign`, `donor`, `donation` |

## Settings

- `AGILE_DATABASE_URL`: the local database.
- `AGILE_LAKEBASE_DATABASE_URL`: the publish target, used only by `agile.publish`.

## Build order

1. [#2909](https://github.com/getcommunityone/open-navigator/issues/2909): the database, migrations, the publish
   command and the key inventory.
2. [#2910](https://github.com/getcommunityone/open-navigator/issues/2910): data requests, API access and tech grants
   move from GitHub issues into `data_request`. The existing issues are imported once with their comments, then closed
   with a note saying where they now live.
3. [#2911](https://github.com/getcommunityone/open-navigator/issues/2911): donations.

## Tests

- Migrations and route tests run against a throwaway database, never the live one.
- No column can hold a key value.
- A gift with the same platform reference can't be stored twice.
- `agile.publish` refuses a target that isn't `agile_navigator`, so it can never write into `open_navigator`.
- No public route returns a donor's name or email.
