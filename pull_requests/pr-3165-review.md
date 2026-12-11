---
pr: 3165
branch: fix/3157-meetings-read-on-topic
title: "fix(dbt): meetings_read counts the meetings read on the topic, so read never exceeds found"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5), verified against the local warehouse
verdict: approve-with-nits
---

# PR Review: fix(dbt): meetings_read counts the meetings read on the topic, so read never exceeds found

## Summary
`topic_place_reading.meetings_read` now counts only read meetings that are on the topic (tied by `topic_transcript_link`,
or with a Pass 2 side or vote filed under it), and `meetings_discussed` adds the read meetings only Pass 2 found, floored
at `meetings_read`. The question-readings API takes `meetings_found` from that column where meetings were read, and the
ⓘ now says "Read so far: N meetings on X in P, out of the M meetings found on it". I recomputed the union independently
against the local warehouse and it matches the mart on all 202 `all` rows. read <= found holds on every mart row and on
every area and total the API returns. The one blocking item was a Documentation Build failure (an unescaped `<=` in MDX).
I fixed it in this review commit, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 8 (+102 / -28, excluding `api.types.ts`), plus this review and the doc fix
- Areas touched: dbt_project, api, web_app, web_docs
- Commits: fc6971f7f fix(dbt): meetings_read counts the meetings read on the topic, so read never exceeds found (#3157);
  cea2c9129 docs(pr-3165): auto-write rubric review (bot); this review commit (doc MDX fix + review)
- Range reviewed: `3e3565016..cea2c9129`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | **fail** on cea2c91: MDX compile error at `meeting-reading-tables.md:126:132` (`<=`). Fixed here |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Every count in the ⓘ comes from the API. The test's 38/93 numbers stay in the test.
- Personal data / privacy: clean. No new person-level fields. Counts are meetings.
- Destructive or bulky data changes: clean. dbt-only model change, nothing deleted.

## Strengths
- The union (keyword link OR Pass 2 side/vote) keeps meetings the keyword linker missed, so read can't silently drop
  real Pass 2 finds. In Alabama that's 30 of the 284 read-on-topic meetings.
- The invariant has a dbt test (`topic_place_reading_meetings_read_lte_found`), and the API derives found from the same
  rows, so it holds per area by construction.
- The contract change (redefining `meetings_read` rather than adding `meetings_read_on_topic`) is logged as a dated
  line on #3157, as AGENTS.md requires.

## Findings
### 🔴 Blocking (Critical)
- **`web_docs/docs/development/meeting-reading-tables.md:126`**: `so read <= found` outside backticks broke the MDX
  build ("Unexpected character `=` before name"). I reproduced the failure by compiling the old file with
  `@mdx-js/mdx`. **Fixed in this commit:** reworded to "so read is never more than found" and rewrapped. Both changed
  docs now compile. I also rewrapped one overlong line in `map-colour-rule.md`.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/home/questionReads.ts:150`: "our reading of it found a question on it" is vague. Pass 2
  counts a public or official speaker for or against, a question asked (`asked_question`, 36 rows), or a vote. Plainer
  and exact: "...or our reading of it found someone speaking on it or a vote on it". The second line, "Found: M
  meetings...", also repeats the M already given in the first line.
- `tests/test_api_topic_question_readings.py`: the connection is mocked, so nothing pins `_FOUND_PLACES`. A revert to
  plain `topic_place_meeting` would still pass pytest. The mart-level dbt test plus the live check below cover it for
  now.
- Out of scope, now its own issue: `topic_place_reading` keeps 4 vote-only `all` rows for topic 100132 (Local
  taxation), which has no questions. They come from the unfiltered `vote` key CTE, and the rows predate this PR. They
  don't reach the home map or the API (question-readings returns the empty response for a topic with no questions),
  but they sit in the served `public` view. Filed as #3167 (`action-item`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `fix/3157-...`, `Closes #3157`, four parts; the contract change has a dated line on the issue |
| Conventional Commits | Pass | |
| No fabricated data | Pass | |
| New Python in `packages/` | n/a | |
| dbt for transformations | Pass | Union logic lives in dbt; the API only picks a column with a FULL JOIN/coalesce |
| Naming | Pass | `state_code` kept; no dim/fact |
| Keys | Pass | PK and grain unchanged; ODCS regenerated |
| Calendar years | n/a | |
| Scope label matches filter | Pass | Place and topic come from the same scope as the counts |
| Match evidence | n/a | |
| Docs | Pass (after fix) | `meeting-reading-tables.md`, `map-colour-rule.md` updated |
| Telemetry and logging | Pass | Existing span unchanged |
| Tests | Pass | dbt invariant test; vitest updated to the new wording |
| Shared libraries | n/a | |

## Test Coverage
Run locally on 2026-12-11:
- `dbt test --select topic_place_reading`: PASS=18, including the new lte test (0 violating rows of 278).
- `dbt ls --select topic_place_reading+`: no downstream models, only its 4 tests.
- Read-only warehouse check:
  - An independent recompute of meetings_read (`meeting_reading` × (`topic_transcript_link` ∪ `meeting_reading_side`
    via `topic_question` ∪ `meeting_reading_vote`)) gives 0 mismatches on 202 rows (284 read, 254 via link).
  - Ran the PR's `_AREAS_SQL`/`_FOUND_SQL` for the 7 topics, AL and national: no area with read > found. The AL totals
    match the PR table (data centers 33/95, short-term rentals 27/222, LPR 7/32, traffic 88/515, homelessness 57/410,
    health care 7/306, jobs 53/947).
- pytest `tests/test_api_topic_question_readings.py tests/test_api_topic_readings.py`: 77 passed. `ruff check` and
  `ruff format --check` are clean.
- vitest `questionReads.test.ts`: 13 passed. `tsc --noEmit` is clean.
- MDX compile of both changed docs: ok after the fix.

## Verdict
approve-with-nits. The only blocker, the Documentation Build MDX error, is fixed in this commit. The nits can follow
later.
