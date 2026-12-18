---
pr: 4615
branch: fix/4523-nightly-meeting-list
title: "fix(nightly): rebuild the meeting list each night with a no-lost-rows check (#4523)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: read-only subagent (data-dbt rubric) and thread
head_sha: see branch head
verdict: approve-with-nits
---

# PR Review: rebuild the meeting list each night with a no-lost-rows check

## Summary
Refs #4523. Adds the `nightly_meetings` selector and a /nightly-crawl step 4 build of it, so `meeting_browse` and the
tables under it move forward each night. `guard_no_lost_keys` rolls a model's own transaction back when the rebuild
would lose a key it had, except keys removed for a recorded reason. The first review round found one real problem (the
sync hooks remove transcripts on purpose, so the strict check would have stopped normal nights); it is fixed in
956775c. Approve with nits: the issue's "Done when" still needs one supervised night, so this PR says Refs.

## Scope of Change
- Files changed: 11 (+489 / -6)
- Areas touched: dbt_project, packages (hosting tests), tests/db, web_docs, agents (.claude/commands/nightly-crawl.md)
- Commits:
  - 9445aad fix(nightly): rebuild the meeting list each night with a no-lost-rows check
  - 62df67a, 01e1e15, 95eb495 docs(pr): review file
  - 956775c fix(nightly): let recorded removals through the no-lost-rows check
- Range reviewed: `d71a35f..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | green on 95eb495; re-run on the new head before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (no served-path constants). Personal data: clean.
- Privacy and data ethics, nonprofit and neutral: not touched.
- Destructive data changes: none; the change refuses row loss and deletes nothing.

## Strengths
- The checks run inside each model's own transaction and are ordered after `swap_guard()` and the sync hooks, before
  the after-commit analyze hook, so a failure rolls back cleanly.
- The selector names eight models with no parents and no views (#1884).
- The excused reasons are the ones the sync hooks already remove rows for; only a transcript whose bronze row is gone
  (the 2026-11-30 loss) stops the run.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed in 956775c: `event_documents_sync` and `events_text_search_sync` delete rows on purpose (gated channels,
  excluded or tombstoned transcripts, places out of scope). Verified by reading both macros. The guards now take an
  `excused` query; `tests/db/test_guard_no_lost_keys_4523.py` covers loss, excused removal and growth.
- Fixed in 956775c: a missing snapshot passed silently; incremental models now pass `snapshot=true`, which raises.
- Fixed in 956775c: `allow_lost_rows` was all-or-nothing; it now takes a list of model names.
### 🔵 Nits / suggestions (Minor)
- `bronze_meetings_from_ai` and `bronze_decisions_from_ai` have no `full_refresh=false`, so `--full-refresh` on
  this selector rebuilds them unguarded. Left as is: `llm.gemini.reanalyze_decision` tells users to full-refresh
  `bronze_decisions_from_ai`.
- `recent_transcribed_meeting` is tagged `serving`, so it builds twice a night; `guard_no_shrink` applies to both.
- A transcript removed by the third `events_text_search_sync` delete (bronze row updated, now failing a filter) is
  excused because its bronze row exists. A LocalView-only document that leaves for a legitimate reason is not excused
  and would stop the night; rare, and it is the lossy source.
- Not run: `dbt parse` and a warehouse build (the warehouse is the owner's laptop). The configs were rendered with
  Jinja for both targets.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch fix/4523-…; Refs #4523 (Done when needs a supervised night); issue has all four parts |
| Conventional Commits | Yes | Co-author trailer on each commit |
| No fabricated data | Yes | |
| New Python in packages/ | Yes | Tests only |
| dbt for transformations | Yes | Guards are dbt macros |
| Naming, keys, calendar years, scope labels, match evidence | n/a | |
| Docs | Yes | nightly-rebuild-guard.md section; nightly-crawl.md step 4 |
| Telemetry and logging | n/a | |
| Tests | Yes | Static tests plus a db test that fails on the old strict guard's false trips and on real loss |
| Shared libraries | Yes | hosting tests run |

## Test Coverage
- `packages/hosting/tests`: test_nightly_meetings_4523.py (6) and test_protected_after_drop_tags_1825.py (2), 8 passed.
- `tests/db/test_guard_no_lost_keys_4523.py`: 9 passed on a throwaway Postgres 16 (loss rolls back, excused removal
  passes, missing snapshot raises, first build passes, meeting list keeps or lets go correctly, per-model allow).
- ruff clean on the changed Python.

## Verdict
**approve-with-nits**: merge when the required checks are green on the new head. The first supervised night records
`meeting_browse`'s count and newest date before and after, which closes #4523.
