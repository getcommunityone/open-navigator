---
pr: 3189
branch: fix/3187-filter-dates-times
title: "fix(dbt): the transcript name filter serves dates, times and caption tags (#3187)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: subagent (adversarial privacy reviewer, Sonnet) and coordinator
verdict: approve
---

# PR Review: fix(dbt): the transcript name filter serves dates, times and caption tags (#3187)

## Summary
The PR changes the allowlist name filter so that it no longer holds back months inside a date, AM/PM after a clock
time, or bracketed caption tags. A month in a person-name position, or right after a word it could complete as a
name, is still held back. A separate reviewer subagent tried to get a private full name through the new exceptions,
using 198 strings compared between main and the branch. Its first pass found one leak: `Jane (Cross) said`, where a
tag word is also a surname and removing the tag made the first name look like a sentence opener. The leak was fixed
in the same PR, and the second pass found nothing Critical or Important. Fixtures, docs and the local dbt build all
pass. Verdict: approve.

## Scope of Change
- Files changed: 4 (+277 / -9, including this review file)
- Areas touched: dbt_project, web_docs
- Commits:
  - cb319a824 fix(dbt): the transcript name filter serves dates, times and caption tags (#3187)
  - 6087c8ae4 docs(pr-3189): auto-write rubric review [skip review]
  - d4e599408 test(dbt): more caption-tag fixtures for the transcript name filter (#3187)
- Range reviewed: `313addbc3..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pending at time of writing |
| API Types | pending at time of writing |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (pre-commit secret hooks passed; the diff has no credentials).
- Fabricated data in a served path: clean (no api/ or web_app/ change; the counts in the docs come from read-only
  queries on the local warehouse).
- Personal data: no private personal data is newly served.
  - Under both macros, 906 turns move from held back to served, and none move the other way.
  - I read a sample of 40 of those turns: they are dates, times and tags.
  - I scanned all 906 for capitalised runs. Every run is a body or place name, a roster official, or a staff speaker's
    own name heard on their own turn (the existing #3162 rule). Those staff turns were held before only because of a
    date in the same turn.
  - The fixture strings live only in the test.
- Destructive data changes: none. Only the two marts were rebuilt by name, with no `+` selector.

## Strengths
- Months stay off the allowlist. A month is taken out of the check only in a date context, and only with a safe token
  before it. Whatever is taken out ends a run, so a capitalised neighbour still has to pass on its own.
- A caption tag inside the text becomes a hidden mark. The mark does not split a run ("Jane [Applause] Doe" is held
  back), and it never makes the word before it a sentence opener.
- The 52 probe strings from the #3164 review give the same results as on main.

## Findings
### 🔴 Blocking (Critical)
None. The one leak found in review (`Jane (Cross) said`) was fixed in cb319a824 before this file was written: the
hidden mark plus a tag-word list without surnames. Fixtures `tag after first name`, `surname as tag word` 1 to 3 cover it.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Fixed in d4e599408:
  - `web_docs/docs/development/meeting-reading-tables.md`: dropping a tag that opens the text lets a lone word after
    it open the quote ("[Music] Pruitt said it."). This is the known lone-opener gap (#3116), and the docs now say so.
  - Fixtures added for a leading tag followed by a full name, a tag before an opener, a tag joining a county pair, a tag
    before a date month, `[Static]` as a surname, and official quotes with a tag between roster or resident names.
- `dbt_project/macros/meeting_reading_name_filter.sql` (`mr_caption_tag_words`): Music, Silence and Cheers are rare
  surnames. They are safe only because of the hidden mark guard, and the macro comment now says to keep that guard.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/3187-…`, `Closes #3187`, issue has the four parts |
| Conventional Commits | Yes | fix(dbt), test(dbt), with the co-author trailer |
| No fabricated data | Yes | Docs counts are measured |
| New Python in `packages/` | N/A | No Python |
| dbt for transformations | Yes | Macro change only |
| Naming / Keys / Calendar years | N/A | No new models or columns; the contract is unchanged |
| Docs | Yes | `meeting-reading-tables.md` describes the exceptions and the counts |
| Tests | Yes | 48 new fixture cases, which would have failed before the change (served cases were held) |
| Privacy (AGENTS.md) | Yes | Adversarial review found no full-name leak after the fix |

## Test Coverage
- `dbt build --select meeting_reading_turn meeting_reading_side assert_meeting_reading_name_filter_fixtures
  assert_meeting_reading_turn_filter_fixtures`: PASS=35, ERROR=0. This covers every test downstream of both marts
  (`dbt ls --select meeting_reading_side+ meeting_reading_turn+`).
- The fixture tests were re-run after d4e599408 and pass.
- The #3164 probe (52 strings) gives the same results as on main.
- Not covered: all-caps transcripts, which the run rule still holds back (listed under Not in this PR).

## Verdict
Approve. No blocking findings. Merge once Backend Tests and API Types are green.
