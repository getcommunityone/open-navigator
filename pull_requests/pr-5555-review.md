---
pr: 5555
branch: fix/5547-search-engine-text
title: "fix(privacy): the page text for search engines goes through the name and address filter"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: bb2249e7a9c4cca3f1e050e65464ebfcd55b3b0e
verdict: approve-with-nits
---

# PR Review: fix(privacy): the page text for search engines goes through the name and address filter

## Summary

The title, description and body text that search engines and link previews read for a meeting, committee, decision or legislation
page now go through the filter the API uses. An address that one decision hides goes from the whole meeting page.

## Scope of Change

`api/seo_detail.py`, `api/seo.py`, the officials list in `api/privacy_redaction.py`, the student rule in
`core_lib/privacy/student_passages.py`, their tests and one docs page. Nothing stored changes, and no route or field is added.

## CI Status

Read from the PR's checks on the latest commit before merging.

## Findings

### 🔴 Blocking (Critical)

None open. An independent review of an earlier version found one, and it is fixed with a test:

- **On a busy server every official's name was shortened.** The five-second limit on reading the officials also covered building the
  index from them. It now covers the database read only.

### 🟡 Should fix (Important)

None open. The same reviews found these, and they are fixed, each with a test:

- **A page built while the officials couldn't be read was kept** and served again later.
- **A committee's name and a decision's outcome** were not filtered.
- **An address hidden in a decision still showed** in the meeting's summary and in other headlines.
- **A month was read as a child's name** on a school board's page ("June 9").

### 🔵 Nit (Minor)

- When the filter would change a committee's name, the page shows the plain label "Governing body". 36 of 60,720 names are affected,
  and a few of those are ordinary committees.
- The query behind a decision or meeting page takes about 1.1 seconds here, on `main` too, against the page's 1.5-second limit. This
  change doesn't make it slower. It gets its own issue.

## Neutrality, privacy and content safety

- This closes a gap in a rule of `AGENTS.md`: a private person is "First L." at most, with no home address, in anything we serve.
- No name or address from a record is quoted in the PR, the commits, the code or the tests.

## Verification

- `test_seo.py`, `test_privacy_redaction_event_loop_3479.py`, `test_privacy_redaction_api.py` and `test_student_passages.py` pass.
- 732 real pages read on the local database: an address is now hidden on 26 of 250 decisions, 11 of 150 legislation pages, 3 of 82
  meetings and 0 of 250 committees. The filter takes 1 to 3 thousandths of a second a page.
- Month rule: 1,363 of 1,365 month words in school edition titles are kept, and on 1,355 transcript passages no person was read as a
  month.

## Verdict

approve-with-nits
