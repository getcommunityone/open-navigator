---
title: Obituary privacy
description: How an obituary notice is made safe to serve before it goes live (living people as "First L.", grandchildren as counts, no home addresses) and what puts a notice in front of a moderator.
---

# Obituary privacy

Epic: [#3238](https://github.com/getcommunityone/open-navigator/issues/3238). Redaction rules:
[#3240](https://github.com/getcommunityone/open-navigator/issues/3240). The tables that store notices and their flags:
[#3239](https://github.com/getcommunityone/open-navigator/issues/3239), below.

Partner notices go live at once, so the privacy rule for living people
([Privacy and data ethics](./privacy-and-data-ethics.md)) is applied by code before anything is served. The owner
prefers code rules to a paid model per page, so nothing here calls a model, the network or a lookup about anyone.

## The redaction rule (#3240)

`core_lib.privacy.obituary.redact(text, deceased_name) -> RedactResult(text, flags)`
(`packages/core-lib/src/core_lib/privacy/obituary.py`).

| In the notice | What is served |
|---|---|
| The deceased's name, in any form (full, first and last, with a nickname in quotes or brackets, a middle name or initial, or a maiden name between the first name and the surname) | Kept in full, everywhere |
| Any other person's name ("survived by his wife, Mary Smith") | "First L." ("Mary S."). Multi-part surnames take their first letter ("Maria De La Cruz" -> "Maria D."), and so do hyphenated ones ("Ann Lee-Park" -> "Ann L."). A suffix is dropped ("John Smith Jr." -> "John S."). |
| A named list of grandchildren or great-grandchildren | A count ("grandchildren Emma, Liam and Ava" -> "three grandchildren"). A count already written ("five grandchildren, …") is kept. One named grandchild -> "her granddaughter" or "a grandson". |
| A name marked as a minor ("Tyler (age 9)", "Tyler, 9,") | "a child (age 9)", and a `minor` flag |
| A street address | Removed, unless it is the service venue: a sentence about the service, visitation, burial or memorial, or an address right after a church, chapel, funeral home, cemetery or hall |

A name is found by rule:
- a capitalised known given name (the aggregate list in `given_names.py`) followed by surname words; or
- capitalised words right after a relationship word ("wife", "son", "sister", "survived by", "preceded in death by" …).

A given name that is also an ordinary word or a month ("Grant", "Hope", "June"; `news_gate.ORDINARY_WORDS`) counts only
when a surname follows it and it isn't a date ("June 3" stays). A name followed by, or containing, an organisation or
place word is kept ("Hope Lutheran Church", "Grant County", "Johnson Funeral Home"). Like the meeting-text redactor
(#1468), it is deliberately conservative: when a pair after a relationship word might be a name, it is shortened. The
deceased's parents' names are shortened too.

## Flags for a moderator

Any flag puts the notice in front of a moderator within a day, even when it is already live. Excerpts are taken from the
served text, so a stored flag never holds a name or address the notice no longer shows.

| Kind | When |
|---|---|
| `health` | A cause-of-death or health word anywhere ("cancer", "long battle with", "dementia", "overdose" …), the deceased's own included |
| `religion` | A church or faith word in a sentence that names a living person or a relative. A faith word about the deceased alone is not flagged. |
| `minor` | A name marked with an age under 18 |
| `address` | A street named without a number ("grew up on Magnolia Street"), outside the venue |
| `unsure` | Capitalised words right after a relationship word that weren't shortened and aren't the deceased |

## Tests

`packages/core-lib/tests/test_privacy_obituary.py` has 18 notices written for the tests (none copied from a real
obituary). They cover:
- the tricky given names Grant, Hope and June;
- hyphenated and multi-part surnames;
- suffixes, nicknames and maiden names;
- venue and home addresses;
- each flag kind.

## The decision (owner, 2026-12-11; #3239)

- **The person who died is shown by full name**, with birth and death dates, age, town and service details. The family
  or funeral home chose to publish them, and confirmed they have the right to.
- **Every living person named in a notice keeps the normal rules:**
  - adults appear as "First L.";
  - children under 18 are not named;
  - no health condition, religion, home address or workplace is shown for them.
- **We keep the submitted text privately and serve only the edited copy.** The redaction rule above (#3240) writes the
  served copy; a moderator sees both.
- **A removal request takes the notice down at once**, from the site, the API and the feed (#1064 applies to notices
  too).

Why: a notice exists to be shared, and the family asked for it to be. Survivors didn't ask, and many are private
residents, some of them children. Health details about the person who died (a cause of death) are the family's choice
to publish; health details about a living relative are never shown.

## How the tables enforce it (#3239)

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

## Partner keys (#3239)

An admin creates a partner with `POST /api/admin/obituary-partners` (`require_admin`), sending `{name, website_url,
city, state_code}`. The response is `{partner_id, api_key}`: the key (prefixed `obp_`) is shown once and only its hash
is stored. A new partner is unverified.

## Still to build

The partner submission API (#3241), the public JSON API and RSS feed (#3242), the family form and moderation queue
(#3243), the pages (#3244) and photo upload (#3250). The "Obituaries" bullet in `AGENTS.md` "Privacy and data ethics"
is an agent-rule change, so the owner adds it.
