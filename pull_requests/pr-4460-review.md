---
pr: 4460
branch: cursor/fix-4332-youtube-catalog-month-holes-c8ad
title: "fix(youtube): fail when a government catalog loses a past month"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: cursor-cloud-agent (coordinator worker; /pr-review)
head_sha: d7a2646dc6028fdbd7f9b2c0a9cf0e1a8139c2d6
verdict: approve-with-nits
---

# PR Review: fail when a government catalog loses a past month (#4332)

## Summary

Adds a nightly CLI that fails when a government YouTube channel's past-month
`bronze_event_youtube` count goes down, plus a dbt warn test for mid-catalog
zero months, and records Tuscaloosa's second loss in the gap doc. This covers
the detection and documentation Done when lines on #4332; cause-naming and a
national audit remain as #4463 and #4464. Cherry-picks the Cursor
`cursor/…-c8ad` PR-conventions commit so conventions CI can pass. Verdict:
**approve-with-nits** — PR body updated to `Refs #4332` with follow-ups linked;
docstring nit fixed in the same push.

## Scope of Change

- Files changed: 8 (+448 / −6) plus this review
- Areas touched: packages (scrapers), dbt_project (singular test), web_docs,
  `.claude/commands`, ci (pr_conventions + AGENTS.md via cherry-pick)
- Commits:
  - `8d7326588` chore(ci): accept Cursor cloud agent branch names in PR conventions
  - `c93a0012c` fix(youtube): fail when a government catalog loses a past month
  - (plus review / docstring commits after rebase)
- Range reviewed: `ab5868833..c93a0012c` (feature commits); review supersedes the
  automated heuristic file from github-actions

## CI Status

| Check | Status |
|---|---|
| Write pull_requests/pr-N-review.md | satisfied by this file (replaces auto stub) |
| Required builds / backend tests | pending on latest push |
| CodeQL | in progress / queued at first review |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean — no credentials, cookies, or `.env` content.
- **Fabricated data:** clean — month counts in tests are fixtures; docs cite
  warehouse/API figures from the issue, not invented stand-ins for the UI.
- **Personal data / privacy:** clean — government channel catalog only.
- **Nonprofit / neutral:** clean — no candidate, legislation, worship, or giving copy.
- **Destructive / bulky data:** clean — writes only
  `data/cache/youtube_catalog_month_counts.json` at runtime (not committed);
  no warehouse deletes.

## Strengths

- Detection lives in `packages/` as `python -m scrapers.youtube.check_channel_catalog_months`, not a new `scripts/` file.
- Regression tests cover vanished past months, ignoring the current month, and snapshot round-trip.
- Docs refuse to state a cause without warehouse evidence (hypothesis wording kept).
- Nightly step 3e tells operators to keep publishing after a drop (right failure mode).
- dbt hole test is warn-severity until coverage supports error.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **Partial Done when on #4332 (addressed in PR body).**
   “Name what removed the rows” and “other channels checked / refilled” are not
   in this diff. Follow-ups: #4463, #4464. PR keyword set to `Refs #4332`.

### 🔵 Nits / suggestions (Minor)

1. **`save_snapshot` docstring** — fixed in this push to match the merge that
   keeps vanished non-zero months so nightly keeps alerting.

2. **Nightly step numbering** (`.claude/commands/nightly-crawl.md`): new step
   is `3e` placed before existing `3c`. Harmless; renumber later if desired.

3. **Accepting a deliberate lower baseline:** after an investigated wipe that
   should not be restored, operators must edit the snapshot JSON by hand.
   A `--accept-current` flag later would help; not required for this PR.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch + `Refs #4332`; remaining Done when → #4463 / #4464 |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | CLI module under scrapers |
| dbt for transformations | ✅ | Hole detection is a singular dbt test; Python only reads counts |
| Naming / keys | ✅ | N/A (no new public models) |
| Calendar years | ✅ | Wire months are `YYYY-MM` strings |
| Docs | ✅ | Existing kebab-case page updated |
| Telemetry / logging | ✅ | loguru |
| Tests | ✅ | Drop detection covered |
| Shared libraries | ✅ | scrapers unit tests run locally |

## Test Coverage

- Local: `pytest packages/scrapers/tests/test_check_channel_catalog_months_4332.py --import-mode=importlib` → **3 passed**.
- Warehouse / `dbt test --select assert_government_channel_catalog_month_holes` not run here (`localhost:5433` unavailable); first nightly run writes the baseline snapshot with no drops expected.

## Verdict

**approve-with-nits** — detection and docs are ready; remaining #4332 Done when
tracked in #4463 / #4464. No blocking code defects.
