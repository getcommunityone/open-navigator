---
title: Donations after an action
description: How the give option works. Every.org donate links tied to the action that prompted them, the partner webhook that records completed donations without donor data, the GA events, and the owner's setup (#2348).
sidebar_label: Donations
---

# Donations after an action

**Decision (owner, 7 December 2026):** every action can be followed by a donation, and the donation is tied to the action
that prompted it. The reader chooses who receives it: CommunityOne, or the nonprofit the action is about. Every.org
processes the payment. We never touch card data or hold funds.

**Decision (owner, 16 December 2026, #4224):** the last step, whenever a reader gets something useful, is a $1 a year gift to
CommunityOne, with the reason. It goes through our own Zeffy form. Every.org refuses less than $10. The form opens with $1,
and Zeffy suggested a 17 cent tip for itself, which the reader can change. Zeffy says it charges nonprofits no fee. Gifts to
another nonprofit stay on Every.org.

**Only in states where we may ask (owner, 17 December 2026, #4339).** Our own ask shows only on pages about Alabama, Idaho, Iowa,
Missouri, Nebraska, South Dakota or Texas. A reader whose saved town is in any other state never sees it, and a page with no state never shows it.
On the About page the Donate card offers our own form and PayPal to a reader whose saved town is in one of them; anyone else, and a
reader with no town chosen, gets PayPal alone, with who takes the gift ([#5625](https://github.com/getcommunityone/open-navigator/issues/5625)). The list is `ASK_STATES` in
`web_app/src/utils/givingStates.ts`. Why these states, and how to add one:
[Where we may ask for gifts](./nonprofit-law-and-neutrality.md#where-we-may-ask-for-gifts).

**The plain Donate link shows to everyone (owner, 29 December 2026, #5572).** The link in the header, the account menu and the
footer opens our Zeffy form for a reader whose saved town is in one of those states, and our PayPal Giving Fund page for
everyone else. One hook decides: `useGiveHref`.

## What the reader sees

After a key event fires (a meeting added to a calendar, a meeting sent to someone, an official called or emailed), a small
card appears under the action:

> **Did this help?** We're a small nonprofit. $1 a year helps keep local meetings free and searchable for everyone.
> It repeats every year until you stop it.
> **Give $1 a year ↗** · **Use PayPal ↗** · Not now

A town's Money tab ends with the same card, asking "Was this useful?" instead. The Community tab has no ask: it is where
a reader looks for shelter, food or care (#4288).

It shows at most once per visit (one browser tab, `sessionStorage` key `give_ask_seen`) and never before the action.
"Not now" closes it and keeps it away for 90 days on that device; a press on either give button, for a year (`localStorage`
key `give_ask_quiet_until`). The card still quiets on the press (we may not have the webhook yet for that session); a
completed gift is also counted server-side as `donation_completed`. The card gives no figure for our costs or for what
others gave. Code: `DollarAsk.tsx`; the form's address is `ZEFFY_FORM_URL` there, and the PayPal button's is
`PAYPAL_DONATE_URL`.

**PayPal is the second choice, not the first.** Since 18 December 2026 (#4622) it opens CommunityOne's
[PayPal Giving Fund page](https://www.paypal.com/us/fundraiser/charity/5964215), not our own hosted Donate button. The gift is
made to PayPal Giving Fund, a charity of its own, which passes it to us, typically within 15 to 45 days. The page offers $25,
$50, $100 and $200, and Other takes $1: the owner chose Other, entered $1 and reached payment on 18 December 2026,
stopping before paying (#4625).

A completed Zeffy gift is reported as `donation_completed` with `method` `zeffy` (#4234), once per gift, through the same
Measurement Protocol path as Every.org. A Giving Fund gift is paid to PayPal Giving Fund, not to our PayPal account, so our
PayPal webhook (below) never sees it and it isn't counted. Opening the form is still `donate_start`.

"Give to &lt;organization&gt;" (#2364) joins the card when the action's organization has an Every.org slug or a verified
9-digit EIN: "You can also **give to River Trust ↗** through Every.org, which handles the payment."
`GiveLine` takes it as the `nonprofit` prop (`{ein, everyorgSlug, name}`); the slug wins over the EIN, and a record with
neither, a malformed EIN or no name shows no such link, so a link never pays the wrong organization. It is hidden until
the owner turns Every.org on (`EVERYORG_COMMUNITYONE_SLUG`). Its click is `donate_start` with `method` `nonprofit`.
`GET /api/topics/{topic}/organizations` items now carry `ein`: only a 9-digit IRS EIN from `topic_organization_serving`, else
null (#2364, 16 Dec 2026, after the next dbt rebuild and Neon sync; an older serving copy without the column is read
without it). `everyorg_slug` is on the items too but is always null: no source we hold carries an Every.org slug. Still
to come: `ein` on upcoming items with `host_master_org_id`, and the action cards passing it into `GiveLine`. No donation total is shown anywhere until real donations exist, and never a made-up "raised so far" figure.

Code: `web_app/src/components/actions/GiveLine.tsx`, `web_app/src/utils/donateLink.ts`, `api/routes/donations.py`.

**Never to a religious or political organization (owner, 17 December 2026, #4319).** The organization page offers a give link
only when `GET /api/organizations/{id}` says `can_give`: a 501(c)(3) that the IRS doesn't class as a church or
religion-related, whose name says neither religious nor political. Anything unknown is no. Code: `can_give` in
`api/routes/organizations.py`. Why: [Nonprofit law and neutrality](./nonprofit-law-and-neutrality.md).

## The link

Every.org's documented donate link: `https://www.every.org/<slug-or-EIN>?…#donate`. Each click builds its own link with:

| Parameter | Value |
| --- | --- |
| `partner_donation_id` | A random UUID made for this click |
| `partner_metadata` | Base64 JSON `{action, topic, state_code, recipient, ga_client_id}`: coded values only |
| `webhook_token` | `EVERYORG_WEBHOOK_TOKEN`, which tells Every.org to notify our webhook |

`ga_client_id` is the anonymous id from the `_ga` cookie, so the completed donation lands on the GA session whose action
prompted it.

## The webhooks

`POST /api/donations/everyorg-webhook?secret=<EVERYORG_WEBHOOK_SECRET>`. The request Every.org sends carries no token of
its own, and the `webhook_token` is public because it sits in every link. So the URL registered with Every.org holds a
secret only we and Every.org know. A request without it gets 401, and every request gets 503 while the secret is unset.

`POST /api/donations/zeffy-webhook?secret=<ZEFFY_WEBHOOK_SECRET>` and
`POST /api/donations/paypal-webhook?secret=<PAYPAL_WEBHOOK_SECRET>` use the same secret check and the same
`ON CONFLICT (donation_action_id) DO NOTHING` dedupe. Zeffy rows use `zeffy:<payment id>` as the primary key; PayPal
rows use `paypal:<capture id>`. Neither route reads or stores donor name, email or address. GA `method` is `zeffy` or
`paypal`.

**What each route proves before it counts a gift (#4484):**

| Route | Who sent it | Counted only when | Ignored (200, nothing stored or reported) |
| --- | --- | --- | --- |
| PayPal | The URL secret, then PayPal's own signature, checked by PayPal's verify-webhook-signature API. 503 until `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` and `PAYPAL_WEBHOOK_ID` are set; 401 when PayPal says it didn't send the event; 502 when PayPal can't be asked. | The event is `PAYMENT.CAPTURE.COMPLETED` (resource `status` `COMPLETED`) or `PAYMENT.SALE.COMPLETED` (resource `state` `completed`). | Any other event: pending, denied, refunded or reversed. |
| Zeffy | The URL secret only: we have no signature to check on Zeffy's notifications. | The body has no status, or a completed one (`succeeded`, `completed`, `paid`, `captured`). | A body whose status is anything else (refunded, pending, failed), or whose `type` or `event` names a refund, dispute or chargeback. |
| Every.org | The URL secret only. | Every.org sends one call per completed donation. | — |

A Zeffy or PayPal gift must be in US dollars, a finite amount above zero and at most $10,000 (`MAX_GIFT_USD`); anything
else gets 422. An Every.org amount must be a finite number above zero. A refund doesn't remove a gift already counted:
the refund event is ignored, so a refunded gift stays in `donation_action` and in GA until someone removes it by hand.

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
3. In GA, go to **Admin → Data streams → Web → Measurement Protocol API secrets**, create a secret, and set it as
   `GA_MEASUREMENT_API_SECRET`. `donation_completed` is already marked as a key event (#4101).
4. Point Zeffy's and PayPal's completed-payment webhooks at
   `https://www.communityone.com/api/donations/zeffy-webhook?secret=…` and
   `…/paypal-webhook?secret=…`, and set `ZEFFY_WEBHOOK_SECRET` / `PAYPAL_WEBHOOK_SECRET` to those values (#4234).
   For PayPal, also create a REST app in the PayPal developer dashboard, subscribe its webhook to
   `PAYMENT.CAPTURE.COMPLETED` and `PAYMENT.SALE.COMPLETED`, and set `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` and
   `PAYPAL_WEBHOOK_ID` (the webhook's id) where the API runs (#4484). For PayPal's sandbox, also set
   `PAYPAL_API_BASE=https://api-m.sandbox.paypal.com`. Until those are set, PayPal's calls get 503 and no PayPal gift is counted.
5. Test with `staging.every.org` links and Every.org's test card before going live.
