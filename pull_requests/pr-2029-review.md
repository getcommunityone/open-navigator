---
pr: 2029
branch: fix/2021-student-event-privacy
title: "fix(privacy): exclude student-event recordings and mask uncued student first names in school text"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(privacy): exclude student-event recordings and mask uncued student first names in school text

## Summary

This PR fixes #2021 (AGENTS.md minors and sensitive-data privacy rules). Non-governing school/student events (awards, banquets, graduations, recognitions, honors nights, homecomings, valedictorian luncheons, student sports/concerts, school district weekly news/podcasts) are excluded via one shared rule (`core_lib.privacy.is_student_event`, `student_event_sql_predicate`, and `dbt_project/macros/is_student_event.sql`) across `int_transcript_keyword_topic.sql`, every `topic_transcript_link` query in `api/routes/topics.py`, `/api/search`, `/api/meeting/{video_id}/transcript`, and `api/privacy_redaction.py`. For remaining school-board transcripts, `NameRedactor.redact(..., school=True)` masks uncued capitalised lone given names and possessives (including names ending in `-ly`/`-ed`/`-ing` such as `Emily`/`Jared`/`Mohammed` and possessives tied to religion/family/health such as `Maria's church`/`Maria's IEP`) while keeping roster officials, office titles, entity phrases, ordinary sentence-start nouns, and the jurisdiction's own place name. All 5 blocking findings, all technical should-fix items, and both nits from the initial rubric review were resolved and verified in the follow-up commit. Verdict: **approve**.

## Scope of Change
- Files changed: 13 (excluding this review file)
- Areas touched: packages/core-lib, api, dbt_project, tests, web_docs
- Range reviewed: `1499809f..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean.
- **Personal data / privacy & data ethics (#1080):** clean; strengthens minors and sensitive-data protection across topics, search, transcripts, and dbt marts.
- **Destructive or bulky data changes:** clean; protected live tables (`int_transcript_keyword_topic`, `topic_transcript_link`, `topic_meeting_year`) were NOT rebuilt on the warehouse (`bronze-rebuild-plan-2026-11-30.md`).

## Findings
### 🔴 Blocking (all 5 resolved in follow-up commit)
1. Updated `tests/db/seed.sql` (`topic_transcript_link.event_title`) so `test_topic_meetings_count` passes.
2. Updated `tests/db/test_topic_counts_exclude_non_meetings_1241.py` to register `dbt_project/macros/is_student_event.sql`, include `event_title`/`jurisdiction_type`, and test excluding a synthetic student-event banquet row in Postgres.
3. Fixed possessive masking under `school=True` (`Maria's church`, `Maria's parents`, `Maria's IEP`, `Maria's ADHD`, `Maria's Baptist church`, `Maria's school`) and narrowed non-possessive follow-word exemptions to place/body words (`_PLACE_FOLLOW_WORDS`) while excluding calendar words from the Title-Case entity guard (`Maria Monday morning spoke`).
4. Fixed `_span()` / step 3 so verified `given_names` ending in `-ly`/`-ed`/`-ing`/`-ful`/`-ous`/`-ness` (`Emily`, `Jared`, `Fred`, `Mohammed`, `Ahmed`, etc.) are masked under `school=True` (adding ambiguous `ally`/`ed`/`red`/`manly` to `_LONE_GIVEN_EXCLUDE`).
5. Wired `is_student_event()` into `api/routes/search.py` (`convert_pg_result`), and updated `api/privacy_redaction.py` to prefer explicit meeting-title fields (`meeting_title`, `event_title`, `meeting_name`) over generic `title` (fixing `TopicMeeting` school detection without false-suppressing `TopicDecision`).

### 🟡 Should fix (resolved in follow-up commit)
1. Updated `api/routes/meetings.py` (`get_meeting_transcript`) to suppress segments for student-event recordings and pass `_place_words(row.get("jurisdiction_name"))` to `redact_segments()`.
2. Expanded `_GOVERNING_MEETING_PAT` (and `dbt_project/macros/is_student_event.sql`) to keep `Board of Education Special Session` / `Regular Session` / `Workshop`.

### 🔵 Nits (resolved in follow-up commit)
- Preserved possessive `'s` consistently in step 1 and `_shorten` under `school=True`.
- Used `typing.get_args(ann)` in `_model_allows_none()`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2021-student-event-privacy`, `Closes #2021`, dated audit (84 rows / 47 videos / 80 passages) & contract posted on #2021 |
| Conventional Commits | Pass | Conventional Commit messages with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| Naming | Pass | Matches contract comment on #2021; no breaking schema change |
| Docs | Pass | Updated `web_docs/docs/development/privacy-and-data-ethics.md` |
| Tests | Pass | Core-lib privacy, API redaction, topics, and Postgres DB tests all pass; `dbt compile` clean |

## Verdict
**`approve`** — Ready to merge once required CI checks finish green on the latest commit (and after verifying no conflicting parallel PR/commit landed on `main` for #2021).
