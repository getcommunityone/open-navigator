---
title: Donations after an action
description: How the give option works. Every.org donate links tied to the action that prompted them, the partner webhook that records completed donations without donor data, the GA events, and the owner's setup (#2348).
sidebar_label: Donations
---

# Donations after an action

**Decision (owner, 7 December 2026):** every action can be followed by a donation, and the donation is tied to the action
that prompted it. The reader chooses who receives it: CommunityOne, or the nonprofit the action is about. Every.org
processes the payment. We never touch card data or hold funds.

## What the reader sees

After a key event fires (a meeting added to a calendar, a meeting sent to someone, an official called or emailed), one line
appears under the action:

> Done. If this helped, you can **support CommunityOne ↗** through Every.org, which handles the payment.

It is hidden until the owner sets CommunityOne's Every.org page (`EVERYORG_COMMUNITYONE_SLUG`).

"Give to &lt;organization&gt;" (#2364) joins the line when the action's organization has an Every.org slug or a verified
9-digit EIN: "Done. If this helped, you can **give to River Trust ↗** or **support CommunityOne ↗** through Every.org".
`GiveLine` takes it as the `nonprofit` prop (`{ein, everyorgSlug, name}`); the slug wins over the EIN, and a record with
neither, a malformed EIN or no name shows only the CommunityOne link, so a link never pays the wrong organization. It
waits for the same owner switch as the CommunityOne link. Its click is `donate_start` with `method` `nonprofit`.
`GET /api/topics/{topic}/organizations` items now carry `ein`: only a 9-digit IRS EIN from `topic_organization_serving`, else
null (#2364, 16 Dec 2026, after the next dbt rebuild and Neon sync; an older serving copy without the column is read
without it). `everyorg_slug` is on the items too but is always null: no source we hold carries an Every.org slug. Still
to come: `ein` on upcoming items with `host_master_org_id`, and the action cards passing it into `GiveLine`. No donation total is shown anywhere until real donations exist, and never a made-up "raised so far" figure.

Code: `web_app/src/components/actions/GiveLine.tsx`, `web_app/src/utils/donateLink.ts`, `api/routes/donations.py`.

## The link

Every.org's documented donate link: `https://www.every.org/<slug-or-EIN>?…#donate`. Each click builds its own link with:

| Parameter | Value |
| --- | --- |
| `partner_donation_id` | A random UUID made for this click |
| `partner_metadata` | Base64 JSON `{action, topic, state_code, recipient, ga_client_id}`: coded values only |
| `webhook_token` | `EVERYORG_WEBHOOK_TOKEN`, which tells Every.org to notify our webhook |

`ga_client_id` is the anonymous id from the `_ga` cookie, so the completed donation lands on the GA session whose action
prompted it.

## The webhook

`POST /api/donations/everyorg-webhook?secret=<EVERYORG_WEBHOOK_SECRET>`. The request Every.org sends carries no token of
its own, and the `webhook_token` is public because it sits in every link. So the URL registered with Every.org holds a
secret only we and Every.org know. A request without it gets 401, and every request gets 503 while the secret is unset.

Each completed donation becomes one row in `public.donation_action`:

| Column | Type | From |
| --- | --- | --- |
| `donation_action_id` (PK) | text | Every.org's `chargeId` |
| `partner_donation_id` | uuid | `partnerDonationId` |
| `action` | text | `partnerMetadata.action`, only if it is one of the conversion events |
| `topic` | text | `partnerMetadata.topic`, only a slug |
| `state_code` | char(2) | `partnerMetadata.state_code` |
| `recipient_kind` | text | `communityone` when `toNonprofit.slug` is CommunityOne's page, else `nonprofit` |
| `recipient_ein` | text | `toNonprofit.ein`, 9 digits |
| `amount` | numeric(12,2) | `amount` |
| `currency` | text | `currency` |
| `frequency` | text | `once`, `monthly` or `yearly` |
| `donated_at` | timestamptz | `donationDate` |
| `received_at` | timestamptz | when we stored it |

**No donor data.** Every.org's partner webhook includes donor info by default: `firstName`, `lastName`, `email`,
`address`, `publicTestimony` and `privateNote`. None of it is read or stored. A repeat of the same `chargeId` is stored
once. The table is created by the API on first use, like the other app-written tables.

## GA events

- `donate_start` (engagement): the reader opened the donate link. Carries `content_type` (the action event), `method`
  (`communityone`) and the topic and state.
- `donation_completed` (key event): sent by the server through GA4's Measurement Protocol when a new donation is stored,
  with `value`, `currency`, the action and the recipient. It is skipped when `GA_MEASUREMENT_API_SECRET` is unset or the
  link carried no client id.

See [Analytics events and conversions](./analytics-events.md) and
[Site goal and conversion funnel](./site-goal-conversion-funnel.md).

## Owner setup

1. CommunityOne's page on Every.org is https://www.every.org/communityone-navigator, so set
   `EVERYORG_COMMUNITYONE_SLUG=communityone-navigator` where the API runs. The Give line appears once this is set.
2. In Every.org's developer dashboard, create a partner webhook pointing to
   `https://www.communityone.com/api/donations/everyorg-webhook?secret=<a long random value>`. Set that value as
   `EVERYORG_WEBHOOK_SECRET`, and the webhook's token as `EVERYORG_WEBHOOK_TOKEN`. Ask Every.org to exclude donor info
   from the webhook too.
3. In GA, go to **Admin → Data streams → Web → Measurement Protocol API secrets**, create a secret, set it as
   `GA_MEASUREMENT_API_SECRET`, and mark `donation_completed` as a key event once it first arrives.
4. Test with `staging.every.org` links and Every.org's test card before going live.
