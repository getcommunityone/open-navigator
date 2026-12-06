---
pr: 2047
issue: 627
branch: fix/627-untyped-meetings-with-meeting-titles
title: "fix(llm): analyze untyped videos whose title names a meeting, on with --newest"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: coordinator (Claude Opus 5.5, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(llm): analyze untyped videos whose title names a meeting, on with --newest

## Summary

`fetch_videos` left out every video typed OTHER, UNKNOWN or blank, so `--newest` could not pick up committee meetings
and briefings that the scraper types `Other`. The PR adds `include_untyped_meetings`, which keeps such a video when its
title matches the issue's regex, and turns it on with `--newest`. A db test runs the function's own SQL on Postgres
and shows the meeting titles coming in and sports, parade and junk-channel videos staying out. Nothing blocks. The
change does widen what `--newest` sends to paid analysis, which the owner should know before the next run.

## Scope of Change

- Files changed: 5 (+179 / -1), plus this review file
- Areas touched: packages (llm), tests, web_docs
- Commits: a98f4f1 fix(llm): analyze untyped videos whose title names a meeting, on with --newest
- Range reviewed: merge base with `main` (fbf6d4e)..a98f4f1

## CI Status

Running when this was written. Local: `REQUIRE_DB_TESTS=1 python -m pytest -q -p no:cacheprovider` 4483 passed, 89
skipped (main: 4477 passed, 89 skipped); `ruff check` finding counts on the two changed modules equal `main`'s, new
tests clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The offline test uses a dummy DSN; the db test connects only to the cluster the fixture started.
- Fabricated data in a served path: clean. Test titles and ids are synthetic and stay in tests.
- Personal data, privacy and data ethics: clean. Selection reads video titles and types of government channels.
- Destructive or bulky data changes: clean. The db test creates and drops its own database.

## Strengths

- The default path is byte-for-byte the old filter; the new branch is only taken when asked for (or with `--newest`).
- The regex is passed as a query parameter, not formatted into the SQL.
- The db test calls `fetch_videos` itself, so the real query, `search_path` handling and row mapping are exercised.
- The junk-channel, `excluded:` transcript and LocalView exclusions are untouched and covered by a case.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **More paid analysis on `--newest`.** The flag is on by default there, as #627 asks, so the next `--newest` run
   will analyze untyped meeting-titled videos it used to skip. The count was not measured (no warehouse here). Worth a
   `--dry-run` before the next paid run.
2. **The issue's warehouse check was not run** (Tuscaloosa November 17 committee videos in a dry-run).

### 🔵 Nits / suggestions (Minor)

1. No word boundaries, matching the issue's contract: "Skateboard Park Opening" would match "board". The loader's
   later title rule (#829) is stricter; aligning the two could be a follow-up.
2. The issue spoke of an existing `--include-untyped-meetings` flag; it did not exist on `main`, so the PR adds it.
   The browser drip's CLI does not expose it.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/627-untyped-meetings-with-meeting-titles`; `Closes #627`; the issue has the four parts |
| Conventional Commits | Yes | `fix(llm): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Library change in `packages/llm` |
| dbt for transformations | n/a | Selection query for an ingestion/analysis job, not a transformation |
| Docs | Yes | `development/batch-load-tab.md` |
| Tests | Yes | db test failed before the fix; offline test for the CLI wiring |
| Shared libraries | Yes | Full suite, including `packages/llm/tests` |
| Paid compute waits for the owner | Yes | Nothing was run; the PR body flags the wider selection |

## Test Coverage

Covered: default unchanged, flag on, meeting titles in, sports, events and junk channels out, CLI wiring. Not covered:
the real warehouse.

## Verdict

approve-with-nits. Nothing must change first. The owner merges, ideally after a `--dry-run` to see the new count.
