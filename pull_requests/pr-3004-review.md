---
pr: 3004
branch: fix/3002-same-name-speakers
title: "fix(speakers): count two people with the same \"First L.\" as two"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(speakers): count two people with the same "First L." as two

## Summary
Residents are shown as "First L.", so two people in one meeting who share it (John Smith, John Stevens) were counted
as one. This PR adds `meeting_comment.speaker_key` and `same_name_number`. The topic "What was said" count and the
data center passage count now count people by key, not by the name shown, and a second same-name person is labelled
"John S. (2nd speaker)". The reviewer found one real bug: keying on the exact heard name split one person whose name
the captions spelled two ways. That bug is fixed on this branch (commit a98955d5b) and measured. It works on the local
warehouse, nothing leaks a surname, and the remaining notes are minor. Approve with nits.

## Scope of Change
- Files changed: 8 (+197 / -25, excluding this review)
- Areas touched: api / dbt_project / web_docs / tests
- Commits:
  - 99c3237ae fix(speakers): count two people with the same "First L." as two (#3002)
  - a98955d5b fix(speakers): one person heard two ways stays one person (#3002)
  - (merges of main and of the bot's review commit)
- Range reviewed: `47f2fe7e1..661479b3c`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The pre-commit secret hooks passed too.
- **Fabricated data:** clean. The only new numbers are the ordinal-suffix SQL and issue references.
- **Personal data:** clean.
  - `heard_name` (the whole heard name) is used only inside `meeting_comment` and is never selected.
  - `speaker_key` is md5(video_id, first comment index), with no name in it.
  - Labels show "First L." plus an ordinal, and `commenter_names` cuts the base name to "First L." again.
- **Privacy, found next door:** `public.data_center_public_comment.speaker_id` already serves residents' full-name
  slugs. This PR doesn't cause that and only counts by it. Filed as #3003.
- **Destructive data changes:** none. Only the two changed models were rebuilt locally, by name.

## Strengths
- `meeting_speaker_id` is left unchanged, which protects the restored Jev stance readings joined on it.
- A serving copy without the new columns falls back to the old count instead of breaking the topic page.
- Every figure in the PR and the doc was measured on the local warehouse.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed on this branch: one person heard two ways counted as two.** `dbt_project/models/marts/meeting_comment.sql`.
  - Problem (reviewer): `speaker_key` partitioned on the exact heard name.
  - Verified: of 255 same-"First L." pairs, a sample showed most were one person misheard (two spellings of one
    surname).
  - Fix: two heard names are one person unless both surnames are present and differ in 60% or more of their letters.
  - Result: 50 of 255 pairs stay apart, nearly all real different people. Comments labelled "(2nd speaker)": 274 → 49.

### 🔵 Nits / suggestions (Minor)
- **A lone label.** `meeting_comment.sql`, `same_name_number`: it ranks every named comment in the meeting, but the
  public view keeps only topic-named public comments. A topic card can show "John S. (2nd speaker)" without the
  first. The label is still true. Ranking within the served subset would change meaning between surfaces, so it's
  left as is.
- **Pre-existing truncation.** `api/routes/topics.py`, `com` CTE: `array_agg(...)[1:12]` takes 12 comments, not 12
  people. A very talkative person can crowd others out before `commenter_names` dedupes them.
- **Title words in heard names.** Heard names with a title word ("attorney ...") can still split or merge wrongly.
  Rare in the sample.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch fix/3002-…, Closes #3002; issue has all four parts; follow-up #3003 filed |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | No new scripts |
| dbt for transformations | ✅ | Keying and clustering are in dbt; the API only counts |
| Naming | ✅ | No dim_/fact_ |
| Keys | ✅ | No key change; the new columns are documented in the schema yml |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | Section added to speaker-names-from-self-introductions.md |
| Telemetry and logging | ✅ | The fallback logs a loguru warning inside the existing span |
| Tests | ✅ | API tests for the count, label, key SQL and fallback. The dbt clustering is measured on the warehouse, not unit-tested |
| Shared libraries | n/a | No packages/ change |

## Test Coverage
- `pytest tests/test_api_topic_said.py tests/test_api_topic*.py tests/test_api_data_center*.py`: 485 passed, 27 skipped.
- `ruff check`: no new errors on the changed files (same counts as main).
- `dbt build --select int_meeting_comment__turns meeting_comment`, then `--select meeting_comment`: all tests pass
  except `relationships data_center_comment.meeting_comment_id` (253 rows). That one was already failing:
  `data_center_comment` is older than the current segmentation, and those ids are in neither the flags nor the turns
  table. #2967's chain rebuild covers it.
- Local warehouse after the rebuild:
  - People: 41,392 by name → 41,439 by key, across 46 meetings.
  - Fallback candidates with a same-first-name rival in the window: 10 → 0.

## Verdict
approve-with-nits: merge once the required checks are green.
