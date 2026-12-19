---
pr: 4666
branch: fix/4582-topic-nightly-timer
title: "fix(hosting): tag new transcripts with topics every morning (#4582)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: subagent (read-only general-purpose reviewer) and coordinator; an earlier 6-agent adversarial pass on c0cdf2c8f
verdict: approve-with-nits
---

# PR Review: fix(hosting): tag new transcripts with topics every morning (#4582)

## Summary
The PR builds option 1 from #4582, which the owner chose on 2026-12-18. Three incremental topic models come off
`protected_after_drop`, and a new 5:30 a.m. user timer runs `python -m hosting.topic_nightly` each morning:
1. the guarded meetings build;
2. a named build (no `+` walk) of the topic scan, its links and the weekly edition models, scanning 10,000 transcripts at
   a time, newest first;
3. row counts before and after, with a shrink check;
4. a move of the local API cache version;
5. a job alert if anything fails.

This reviewer found one Critical problem in the second commit: dbt pulled the scan-coverage test into the meetings
build, so the timer would have failed every morning. It also found two Important problems: topic edits during the
backlog, and a link kept for good. The third commit fixes the Critical and the topic-edit problems. The kept link is
tracked as #4667 because the fix removes rows from a protected table and needs the owner's yes. What is left is one
Should-fix that is already tracked, and nits, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 14 (+983 / -12), not counting this review file.
- Areas touched: packages (hosting), dbt_project (yml tags, selectors, one macro, one test), web_docs, agents
  (`.claude/commands/nightly-crawl.md`), Makefile.
- Commits:
  - c0cdf2c8f fix(hosting): tag new transcripts with topics every morning (#4582)
  - 7f856b048 fix(hosting): make the topic nightly safe on its first mornings (#4582)
  - 52e04f98c docs(pr-4666): auto-write rubric review [skip review] (CI bot)
  - d14cfd0f3 fix(hosting): keep the topic tests out of the meetings build (#4582)
- Range reviewed: `41f403e7a..d14cfd0f3`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass on 7f856b0; re-running on d14cfd0 |
| Documentation Build | pass on 7f856b0; re-running on d14cfd0 |
| Backend Tests | re-running on d14cfd0 |
| API Types | pass on 7f856b0; re-running on d14cfd0 |
| PR conventions / Trusted author | pass |

The status on the final head is checked again before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens or credentialed URLs in the diff. The unit reads `.env` and the job-alert file by
  path only.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/src/` changed. Every figure in the docs
  (345,200 unscanned, 309,325 already tagged, 731 and 730 links) was read from the local warehouse on 2026-12-18.
- **Personal data:** clean. Alerts carry the step name and time only. The runs file holds table names and counts.
- **Privacy, neutrality:** not touched.
- **Destructive data changes:**
  - The tag release is the owner's decision on #4582 (option 1).
  - `topic_link_sync` now removes fewer rows than before: it keeps a link that a speaker row points at.
  - Nothing removes rows from a protected table; that question is #4667.
  - No `data/cache/` deletion and no bulk files.

## Strengths
- Named model list, lock handling through `hosting.dbt_guard`, no dbt target named (so no Neon or Lakebase), and the
  publish left to the existing on-run-end hook in view mode.
- No build without row counts. A shrink of more than 10% fails the run; the live week is exempt because it empties
  every Monday.
- A stop by systemd or a failed step writes the run's line first, then sends the alert. dbt gets SIGINT to cancel its
  queries before it is killed.
- The backlog arithmetic is measured and stated: 20,000 took 102 minutes in #4627, so 10,000 a morning takes about 50
  minutes and the backlog is logged in about 35 mornings, near 2027-01-22. It is local work and costs nothing.
- 27 unit tests for the module. The tag test now checks that the released models are built by the timer.

## Findings
### 🔴 Blocking (Critical)
None open.

**Resolved in d14cfd0: the meetings build failed every morning.**
- **The problem:** `dbt build --selector nightly_meetings` uses eager test selection, which pulled in
  `assert_keyword_scan_covers_every_transcript`. Without a batch var that test is an error, and it returned 345,200
  unlogged videos.
- **How it was verified:** `dbt ls --selector nightly_meetings --resource-type test` listed it and two other topic tests.
- **First attempt:** `--exclude` was ignored, because dbt drops `--exclude` when `--selector` is given.
- **Fix:** a new selector `nightly_meetings_topic_nightly` (the `nightly_meetings` selector minus the three tests).
  `dbt ls` shows the same 8 models with 80 tests instead of 83, and none of the three. The topics step still runs them
  (`dbt ls` checked).
- **Also fixed:** `/nightly-crawl` step 4 had the same exposure and now uses the same selector.

### 🟡 Should fix (Important, non-blocking)
**`dbt_project/macros/topic_link_sync.sql:5-24`: a link that a speaker row points at is kept for good. Tracked as #4667.**
- **The problem:** `gold.meeting_passage_speaker` holds a non-deferrable foreign key to the links. Removing such a link
  would fail every build, so the hook keeps it. But the speaker table's input is built from the links, so the speaker
  row never goes either, and each keeps the other in place.
- **Scale:** 1 of 731 links on 2026-12-18 (topic 100018, video `mMfbt2YgYKA`). The link is still served through
  `public`, as it was before this PR.
- **Fix:** removing both, as a full rebuild would, needs the owner's yes because `meeting_passage_speaker` is
  protected. The docs and the macro comment say so.

**Resolved in d14cfd0: a topic edit while batching removed that topic's links for weeks.**
- **The problem:** `keyword_topic_sync` removes a changed topic's links on every transcript. A batched run re-scans
  only the batch plus the transcripts already logged.
- **Fix:** the timer no longer rebuilds `int_topic_phrase` or `int_topic_keyword_hash`, so an edit is applied by hand
  once the backlog is logged. A test pins this.
- **The #4582 comment about `int_topic_phrase`:** the comment asked for it to be in the build because its local table
  lacked `is_multi_word`. That table was rebuilt on 2026-12-18 at 09:37 and has the column.
- **Docs:** the wrong sentence about what the sync hooks remove is corrected.

### 🔵 Nits / suggestions (Minor)
- **`dbt_project/macros/topic_link_sync.sql` and `assert_keyword_scan_covers_every_transcript.sql` have no automated
  dbt test.** Both were checked by hand instead:
  - severity `warn` with a batch and `error` without, by `dbt ls --output-keys config`;
  - the macro's new rule by a read-only count (730 against 731);
  - `adapter.get_relation` returns None at parse.

  A `tests/db` case for the kept link would need a test database; the existing incremental test,
  `tests/db/test_keyword_topic_incremental_2510.py`, is the place.
- **`/nightly-crawl`'s hand-run topic links step still rebuilds `int_topic_keyword_hash` with a batch.** The same
  topic-edit effect applies there, but only when someone has edited a topic. The guard doc says to apply edits after
  the backlog.
- **Resolved in d14cfd0:**
  - The API cache URL no longer reads `API_BASE_URL`, which `.env` sets to 8000; it uses `TOPIC_NIGHTLY_API_URL`, with
    a default of 8001.
  - A run outside a checkout exits 1 with a log line.
  - The unit orders after `openpublica-nightly-dbt.service`.
  - `KillSignal=SIGINT` lets dbt cancel its queries.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/4582-topic-nightly-timer`; `Closes #4582`; the issue has all four parts, Story READ-3.3, and dated contract notes. The follow-up #4667 is filed with `action-item`, under READ-3.3 (SCRUM-2796). |
| Conventional Commits | Pass | Every agent commit is `fix(hosting): …` with the co-author trailer. |
| No fabricated data | Pass | No served constants; the doc figures come from the warehouse. |
| New Python in `packages/` | Pass | `python -m hosting.topic_nightly`; nothing in `scripts/`. |
| dbt for transformations | Pass | SQL stays in dbt; Python orchestrates, counts and alerts. |
| Naming | N/A | No new models. |
| Keys | Pass | No new public models. The foreign key interaction is handled, and its remainder is #4667. |
| Calendar years | N/A | |
| Scope label matches filter | N/A | |
| Match evidence on filtered tiles | Pass | No change to served passages. The one kept stale link was served before this PR too (#4667). |
| Docs | Pass | `start-all.md` (Nightly timers), `nightly-rebuild-guard.md` (Topics are tagged each morning), `bronze-rebuild-plan-2026-11-30.md` (dated note), `nightly-crawl.md`. |
| Telemetry and logging | Pass | loguru; alerts carry step and time only. |
| Tests | Pass | 27 module tests, the tag test, and a selector test. The dbt macro is checked by hand (nit). |
| Shared libraries | Pass | `packages/hosting/tests/`: 290 passed on d14cfd0; ruff check and format are clean. |

## Test Coverage
- **Run locally on d14cfd0:**
  - `pytest packages/hosting/tests/`: 290 passed.
  - `ruff check` and `ruff format --check` on the changed Python.
  - `dbt parse`.
  - `dbt ls` for both steps' test selection and for the scan test's severity, with and without a batch.
  - `python -m hosting.topic_nightly --dry-run`.
  - A read-only warehouse count for the link rule.
- **Not run:** the timer itself against the warehouse. Installing and the first run are the owner's
  (`make topic-nightly-install`). The first run's minutes and counts land in `data/cache/topic_nightly/runs.jsonl`.

## Verdict
approve-with-nits. Nothing is blocking. The one Should-fix is tracked as #4667 and waits on the owner's yes to remove
rows from a protected table. Merge once the required checks are green on the head commit.
