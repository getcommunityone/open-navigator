---
title: Obituary privacy
description: How an obituary notice is made safe to serve before it goes live (living people as "First L.", grandchildren as counts, no home addresses) and what puts a notice in front of a moderator.
---

# Obituary privacy

Epic: [#3238](https://github.com/getcommunityone/open-navigator/issues/3238). Redaction rules:
[#3240](https://github.com/getcommunityone/open-navigator/issues/3240). The tables that store notices and their flags
belong to the epic's tables issue, which adds its own section here.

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
