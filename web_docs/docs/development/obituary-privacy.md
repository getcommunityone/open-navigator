---
title: Obituary privacy
description: Who an obituary notice may name, what is kept private, and how the obituary and partner tables enforce it (#3238, #3239).
sidebar_label: Obituary privacy
---

# Obituary privacy (#3238, #3239)

The obituary module lets funeral home partners and families publish a notice under an open licence (CC BY 4.0 or CC0),
so local outlets, newsletters and neighbours can reuse it. Every other part of the site follows
[Privacy and data ethics](./privacy-and-data-ethics.md): a private person is shown at most as "First L.". A notice is
the one place where a private person is named in full, so the rule is written down here before anything is served.

## The decision (owner, 2026-12-11)

- **The person who died is shown by full name**, with birth and death dates, age, town and service details. The family
  or funeral home chose to publish them, and confirmed they have the right to.
- **Every living person named in a notice keeps the normal rules:**
  - adults appear as "First L.";
  - children under 18 are not named;
  - no health condition, religion, home address or workplace is shown for them.
- **We keep the submitted text privately and serve only the edited copy.** The automatic check (#3240) writes the
  served copy; a moderator sees both.
- **A removal request takes the notice down at once**, from the site, the API and the feed (#1064 applies to notices
  too).

Why: a notice exists to be shared, and the family asked for it to be. Survivors didn't ask, and many are private
residents, some of them children. Health details about the person who died (a cause of death) are the family's choice
to publish; health details about a living relative are never shown.

## How the tables enforce it

`api/models.py` (`ObituaryPartner`, `Obituary`), created by `Base.metadata.create_all` like `contact_submission`.
Both are runtime-owned: the serving sync never copies them (`RUNTIME_OWNED` in `hosting.neon.sync_public_to_neon`),
and they are outside the data version hash (`RUNTIME_WRITTEN_TABLES` in `api/data_version.py`).

| Table | Grain | Key | Private columns |
|---|---|---|---|
| `obituary_partner` | one row per funeral home or organisation | `partner_id uuid` | `api_key_hash` (a SHA-256 hash; the key itself is never stored) |
| `obituary` | one row per notice | `id uuid`, `slug` unique | `submitted_text`, `submitter_email`, `privacy_flags`, `reviewed_by` |

- **No rights, no row.** `ck_obituary_rights_confirmed` rejects any notice whose `rights_confirmed` is not true, so
  nothing is saved without the submitter's explicit confirmation.
- **Open licence only.** `license_type` is `CC-BY-4.0` (the default) or `CC0`.
- **Moderation.** `status` is `pending_review` (the default), `published` or `archived`. A family notice waits for a
  moderator; a verified partner's notice goes live after the automatic check (#3241).
- **Photos over HTTPS only** (`ck_obituary_photo_https`).
- `source_partner_id` points at `obituary_partner` (null for a family submission; set to null if the partner is
  removed). `submitter_email` is nullable so retention can clear it; it is used only for removal and verification.

## Partner keys

An admin creates a partner with `POST /api/admin/obituary-partners` (`require_admin`), sending `{name, website_url,
city, state_code}`. The response is `{partner_id, api_key}`: the key (prefixed `obp_`) is shown once and only its hash
is stored. A new partner is unverified.

## Still to build

The partner submission API (#3241), the public JSON API and RSS feed (#3242), the family form and moderation queue
(#3243), the pages (#3244) and photo upload (#3250). The "Obituaries" bullet in `AGENTS.md` "Privacy and data ethics"
is an agent-rule change, so the owner adds it.
