---
pr: 5571
branch: fix/5570-names-that-end-like-words
title: "fix(privacy): residents called Kelly, Emily, Jared or Fred, and zoning applicants, are shown as First L."
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: c2125c95e0257728028e591b575b21cf6805468e
verdict: approve-with-nits
---

# PR Review: fix(privacy): residents called Kelly, Emily, Jared or Fred, and zoning applicants, are shown as First L.

## Summary

The shared name filter served some residents' full names, because a first name or surname looked like an ordinary word. It now
shortens them to "First L." ("[name]" for school boards). It uses a stored list of ordinary words counted in our own text. The
filter runs where text is served, so quotes, search, transcripts, alerts and the weekly email all change with it.

## Scope of Change

`core_lib.privacy.names`, the new `ordinary_words` module with its generated list, tests, and the privacy page in the docs. The
interface of `NameRedactor` doesn't change. No dbt model, table, API field or screen changes.

## CI Status

The checks run on the commit that adds this file.

## Findings

A second reviewer, who had not seen the author's reasoning, read the change three times with new made-up names each time. The
first two asked for changes, and so did the third. Everything they found that this change caused is fixed and has a test.

### 🔴 Blocking (Critical)

None left. Fixed after the third reading:

- "Sen" had become a title everywhere, so a resident with that surname was shown in full. It is a title only before a name.
- Two people named in a row ("Maria Fleming", then "John Q. Quenby" on the next line or caption) hid the second one.
- `redact_segments` left the end of a name in the next caption when nothing else changed there. This one was on `main` already.

### 🟡 Should fix (Important)

- **Surnames that are very common words** (Hall, Lane, Mills, Day, Long) are still shown in full, as on `main`. It is a separate
  cause, and #5574 has it.

### 🔵 Nit (Minor)

- Four first names in a row at a school board ("John Jared Ann Springs") stay in full, where `main` masked the last two words.
- A neighborhood that reads as a person and isn't on the list is shortened. The docs say so: we would rather blur a place.
- The word list can hold a surname that is also a word. `SURNAMES_TOO` keeps out the ones we know.

## Neutrality, privacy and giving

- The issue, tests, docs and commits use made-up names. The real items are named by record id only.
- The word list is refused unless the database is on this machine, and holds words written in lower case in at least 50 texts for
  anything that is also a first name or a short surname.
- Nothing is looked up about anyone, and no new data is collected.

## Verification

- 325 privacy tests and 160 tests of the pages and the macro that use the filter pass.
- 26,448 made-up sentences through the filter on `main` and here: 17,581 no longer show a surname, and one does that didn't.
- 3,900 made-up addresses: none that `main` masks is shown.
- Real text, before and after: 20 of the decision headlines, 39 item titles, 21 topic headlines, 41 legislative titles and 462 of
  4,000 meeting summaries change. The author read what changed. Places that `main` cut by mistake read in full again.
