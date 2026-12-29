---
pr: 5546
branch: fix/5543-address-in-headline
title: "fix(privacy): a decision's headline no longer shows the home address its sentence hides"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 2c4eab9169d16e35d6d24f90891ec37370e688c4
verdict: approve-with-nits
---

# PR Review: fix(privacy): a decision's headline no longer shows the home address its sentence hides

## Summary

The shared address filter now finds a numbered street with no word before it, and a home's address said without its street
word. An address taken out of one field of a record also comes out of its other fields, in every route that uses
`redact_response` and in search. A business's address stays (#4420).

## Scope of Change

`core_lib.privacy`, `api/privacy_redaction.py`, `api/routes/search.py`, their tests, and one docs page. Nothing stored changes:
bronze and the warehouse keep the source's words, and the filter works when a record is served.

## CI Status

Read from the PR's checks on the latest commit before merging.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None open. Found and fixed while reviewing: the new rule read back to the last full stop for each match, so captions with no
full stops took seconds. It now looks at most 300 characters each way, with a test.

Found by a second reading of tonight's changes together, and fixed:

- **Reels, the Topic map and the meeting page still showed an address the decision's own page hides.** They serve a headline without
  its sentence, so there was nothing to compare. Ten decisions depend on this. Every answer that shows a decision's headline
  alone (Reels, the Topic map, the meeting page, related decisions, a decision's thread, policy question rows, story cards, "near
  home", census tract records) now reads the sentence for the check and never serves it.
- **Public comment by decision had no filter at all.** It has now, and it is on the list of routes the tests watch.
- **A variance was not taken as a sign of a home**, so two applicants' addresses showed. It is one now.
- **The Topic map pinned an address the decision's sentence hides.** It doesn't any more. Two pins are left of five; the
  other places are roads and crossings.

### 🔵 Nit (Minor)

- A gas station that asked for a variance loses its address too: one headline in 2,689. Hiding too much is the safe side.

- A business on a numbered street loses its address when the text doesn't say it is a business ("license at Example Mart; 618
  88th Street"). The filter already did this on named streets. Hiding too much is the safe side.
- "1721 1/2 88th Avenue" leaves "1721 1/" in front of the mask. The street is gone.
- `_business_address` still reads back to the last full stop, as before. It is slow only for thousands of addresses in one text.

## Neutrality, privacy and content safety

- This closes a gap in a rule of `AGENTS.md`: a private resident's home address is never served.
- No address or name from a record is quoted in the PR, the commits, the code or the tests. All of them are made up.

## Verification

- Run on 2,113 headlines from our own records: 806 hide an address, up from 712. Six still show one their sentence hides, and all six are
  shops, offices or a church. It was 40.
- Run on 60,000 transcript passages, 23,075 document passages and 3,627 meeting summaries: 198 addresses newly hidden.
  Reading them found two agenda list numbers taken for addresses ("39 Appeal of…"); the rule now leaves those alone, with a test.
- 743 tests in every file that touches the filter, then 354 again after that change. After the second reading's fixes, all 57
  test files that touch these routes or the filter pass.
- Each changed route run on the local database, read only: all 709 meetings of the Topic map, a meeting page, related decisions,
  policy question rows, a tract. The public comment table isn't in the local database, so that route was checked by its tests.
- The published API shape is unchanged: the sentence is in no response and in no schema.

## Verdict

approve-with-nits
