---
title: Obituary partner API
description: How a funeral home partner sends, updates and archives obituary notices by API, under an open licence, and when a notice goes live or waits for review.
---

# Obituary partner API

Epic: [#3238](https://github.com/getcommunityone/open-navigator/issues/3238). This API:
[#3241](https://github.com/getcommunityone/open-navigator/issues/3241). Privacy rules for the text:
[Obituary privacy](./obituary-privacy.md). Code: `api/routes/obituary_partners.py`; tests:
`tests/test_api_partner_obituaries.py`.

Funeral homes and other partners push notices into CommunityOne and release them under an open licence (CC BY 4.0 or
CC0), so anyone may reuse them.

## Getting a key

An admin creates the partner with `POST /api/admin/obituary-partners` and gives the partner the key from the response.
The key starts with `obp_`, is shown once, and only its SHA-256 hash is stored. A new partner is **unverified**; an
admin marks it verified once its identity is checked.

## Sending a notice

```http
POST /api/v1/partners/obituaries
Authorization: Bearer obp_...
Content-Type: application/json

{
  "full_name": "Jane Doe",
  "death_date": "2026-12-01",
  "obituary_text": "Jane Doe of Testville passed away on December 1, 2026. ...",
  "confirm_open_license": true,
  "birth_date": "1942-03-04",
  "age": 84,
  "city": "Testville",
  "region": "Test County",
  "state_code": "AL",
  "photo_url": "https://example.com/jane.jpg",
  "service_details": {
    "date": "2026-12-06",
    "time": "2 p.m.",
    "location_name": "Testville Funeral Home",
    "address": "100 Main St",
    "livestream_url": "https://example.com/live"
  },
  "license_type": "CC-BY-4.0"
}
```

| Field | Required | Rule |
|---|---|---|
| `full_name` | yes | the person who died, shown in full |
| `death_date` | yes | `YYYY-MM-DD` |
| `obituary_text` | yes | up to 20,000 characters |
| `confirm_open_license` | yes | must be exactly `true` (the JSON boolean); anything else is refused with 422 and nothing is saved |
| `birth_date` | no | not after `death_date` |
| `age` | no | 0 to 150 |
| `city`, `region` | no | |
| `state_code` | no | two-letter code; the full state name is stored beside it |
| `photo_url` | no | must start with `https://` |
| `service_details` | no | `date`, `time`, `location_name`, `address`, `livestream_url` (`https://`) |
| `license_type` | no | `CC0` or `CC-BY-4.0` (default) |

Unknown fields are refused (422), so a misspelt field never drops data silently.

**Response (201):**

```json
{
  "id": "6f1c…",
  "slug": "jane-doe-2026",
  "status": "published",
  "url": "https://www.communityone.com/obituaries/jane-doe-2026",
  "privacy_flags": []
}
```

The slug is the name and the year of death; a second notice with the same name and year gets a short random suffix.

## When a notice goes live

Every notice's text runs through the privacy check (`core_lib.privacy.obituary.redact`) before it is stored as the
copy we serve. Living people become "First L.", grandchildren lists become counts and home addresses are removed. The
text the partner sent is kept privately and never served.

| Partner | Privacy flags | Status |
|---|---|---|
| verified | none | `published`, live at once |
| verified | any | `pending_review` (moderation queue) |
| unverified | any or none | `pending_review` (moderation queue) |

`service_details` is checked too, because `redact` only sees the notice text. An `address` goes live only beside a
named public venue in `location_name` (a church, funeral home, cemetery, hall and so on; "the family home" is not one).
A `location_name` or `time` that names a living person also needs a moderator. Those flags name the field, never its
value.

`privacy_flags` lists what the check couldn't settle, as `{kind, excerpt}` with `kind` one of `health`, `religion`,
`minor`, `address` or `unsure`. The excerpt is from the served text.

## Updating and archiving

- `PUT /api/v1/partners/obituaries/{id}` replaces the notice with a full body (the same fields and rules, licence
  included). The privacy check runs again and the status is set again by the table above. An edit clears any earlier
moderator review, because the approved text is no longer the one served. An archived notice can't be
  updated (409).
- `DELETE /api/v1/partners/obituaries/{id}` sets the status to `archived` and records when. The row is kept, not
  deleted. Archiving twice is fine.

A partner can change only its own notices. Another partner's notice, or an id that doesn't exist, answers 404.

## Errors and limits

| Status | When |
|---|---|
| 401 | no `Authorization: Bearer` header, or a key we don't know |
| 404 | the notice isn't this partner's, or doesn't exist |
| 409 | updating an archived notice |
| 422 | a body that breaks a rule above, including `confirm_open_license` not exactly `true` |
| 429 | over **60 requests a minute** for this partner; the message says how many seconds to wait |

The limit is kept in each API worker's memory, like the contact form's.

## Not built yet

- Photo upload and the public photo route ([Obituary module](./obituary-module.md)).
- The public JSON API and the RSS feed, the family form and the moderation queue (other issues under #3238).
