---
pr: 5554
branch: fix/5548-names-in-headlines
title: "fix(privacy): shorten a four-word name, a middle initial, and a name followed by a result word in a headline"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 8ae0a1784de1b0021d1d3a89c622e896ffdff3de
verdict: approve-with-nits
---

# PR Review: fix(privacy): shorten a four-word name, a middle initial, and a name followed by a result word in a headline

## Summary

The shared name filter now finds a private name of four words, one with a middle initial, and one followed by what happened. It
stops taking ordinary headline words for surnames, and no longer fails on a title with only a suffix after it.

## Scope of Change

`core_lib/privacy/names.py`, its tests and one docs page. Nothing stored changes: the filter works when a record is served, so
every route, the search index text and the emails that use it change together.

## CI Status

Read from the PR's checks on the latest commit before merging.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None open. An independent review of the first version found these, and they are fixed, each with a test:

- **An official with a middle name lost it** when a noun followed ("Mary Ellen Quillfeather Appointment").
- **A firm, an area, a medal or an agreement was taken for a surname** in legislation titles.
- **The new rules switched off** after a capitalised verb ("Resolution Honoring …") or before "Jr.".

Found while fixing them:

- **A middle initial let a private name through whole.** About 60 names in our own records.
- **"Mr. Jr." made the filter fail** with an error. One transcript has it.

### 🔵 Nit (Minor)

- "Sandy Run Rezoning" reads "Sandy R. Rezoning": a place that starts with a given name and isn't followed by an entity word. One
  title in 343,811.
- A name already shortened at the source, with a capitalised verb after it ("Jane D. Complains"), loses the initial it had ("Jane
  C."). One title. The name stays hidden.
- "Taylor Morrison Variance Granted" is shortened, and Taylor Morrison is a company. The old rule did the same before "Approved".
- The word lists are written by hand. A word that is missing leaves the old behaviour.

## Neutrality, privacy and content safety

- This closes gaps in a rule of `AGENTS.md`: a private person is "First L." at most.
- No name from a record is quoted in the PR, the commits, the code or the tests.

## Verification

- 96 tests in `test_privacy_names.py` pass, 46 of them for this change, and so does every test file that uses the filter.
- Old rule against new on 391,000 titles, sentences and summaries and 63,000 passages from our own records. Every word newly shown
  was read: none is a private person's name.
- The passages take the same time as before.

## Verdict

approve-with-nits
