---
pr: 4558
branch: feat/4557-special-districts-discover
title: "feat(discover): count and search special districts, after the other types (#4557)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions, then Claude Code (agent review)
head_sha: bfaf7a142
verdict: approve-with-nits
---

# PR Review: feat(discover): count and search special districts, after the other types (#4557)

## Summary

Automated review (#648) for PR #4558 on `feat/4557-special-districts-discover`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/batch_jobs/discover_misses.py`
- `api/batch_jobs/discover_places.py`
- `packages/scrapers/src/scrapers/youtube/discover_progress.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/tests/test_discover_special_districts_4557.py`
- `packages/scrapers/tests/test_load_missing_county_channels_selection.py`
- `tests/db/test_discover_all_gov_types_3072.py`
- `tests/db/test_discover_misses_db_1659.py`
- `tests/test_discover_misses_1592.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/api/discoverMissEntities.test.ts`
- `web_app/src/pages/BatchDiscoverMissesPage.tsx`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `318ca4e9f7b6`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

- A special district's channel and videos are kept in bronze but don't reach place pages until special districts join `jurisdictions` (#2880, open). The docs page says so. Not a defect here: the owner asked for counts and search order.
- `discover_misses.py:210` B023 and `discover_progress.py` I001/S110 were already on main.

## Agent review (Claude Code)

Read the whole diff against `AGENTS.md`, `CLAUDE.md` and `.claude/review-rubric.md`.

- **Found and fixed in this PR (bfaf7a142):** the search gate refused any hit whose title had "fire", "library" or "hospital" in it as "another body". A fire, library or hospital district's own channel would have been refused. Now, for a special district, only the title words outside its own name count. This is tested.
- **Counts agree.** The badge (`pipeline_stage_report`) and its drilldown (`discover_misses`) read one list, `governments_sql`. The throwaway-database test checks that both give 5 types, and that the drilldown's total equals the badge's failed count.
- **No destructive change.** The new bronze table is made with `CREATE TABLE IF NOT EXISTS` and gets rows only through Discover stamps. Nothing is dropped or rewritten. No served path changes, and the admin pages only show counts.
- **Privacy and neutrality.** Special districts are public bodies. No personal data, and no wording that takes a side.
- **Big job.** This adds about 39.3k places to the end of the Discover queue and starts no run. The PR body gives the sum: about 80 places an hour today, so about 25 days for the other types, then about 20 more for special districts.

## Verdict

**approve-with-nits**
