---
pr: 5546
branch: fix/5543-address-in-headline
title: "fix(privacy): a decision's headline no longer shows the home address its sentence hides"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: e122f93fa5c08b4df2f4074476f2532615cf48ce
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

### 🔵 Nit (Minor)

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
- Run on 60,000 transcript passages, 23,075 document passages and 3,627 meeting summaries: 200 addresses newly hidden, read through by eye.
- 743 tests in every file that touches the filter, then 354 again after the last change.

## Verdict

approve-with-nits
