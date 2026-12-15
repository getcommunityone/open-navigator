---
pr: 3574
branch: feat/3563-youtube-quota-survey-links
title: "feat(scrapers): YouTube Discover rotates API keys, logs quota, resolves survey links cheaply, loads 5 recent videos, launch set first"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (Claude Code agent; no reviewer subagent available in this run)
verdict: approve-with-nits
---

# PR Review: feat(scrapers): YouTube Discover rotates API keys, logs quota, resolves survey links cheaply, loads 5 recent videos, launch set first

## Summary
The PR makes five changes to YouTube Discover (#3563, #716). It adds a key pool that sets a spent key aside until midnight Pacific and logs every quota error and every skipped call at ERROR. It adds a CLI that resolves the survey's YouTube links with 1-unit list calls instead of 100-unit searches. Loads now default to 5 videos from the last 30 days, the recheck window is now 60 days, and an opt-in order puts the launch set first. Places whose API search was skipped for quota are no longer stamped as checked, which matters now that the recheck is 60 days. The change is covered by 22 new mocked-HTTP tests, and the scrapers suite and its dependents pass. A read-only dry run against the local warehouse confirms that the survey SQL works (4 s, 6,547 links for 3,240 counties and cities). Verdict: approve-with-nits. Nothing blocks.

## Scope of Change
- Files changed: 15 (+2,097 / -253, excluding this review file)
- Areas touched: packages (scrapers), web_docs, `.env.example`
- Commits:
  - e3a375617 feat(scrapers): YouTube Discover rotates API keys, logs quota, resolves survey links cheaply, loads 5 recent videos, launch set first
  - 100c59c17 docs(pr-3574): auto-write rubric review [skip review]
  - 74351cc53 fix(scrapers): survey-link gate accepts only state or local .us hosts, not any .us site
- Range reviewed: `cbb66b528..74351cc53`

## CI Status
| Check | Status |
|---|---|
| Write pull_requests/pr-N-review.md | pass |
| Backend Tests (Python) | pending at review time (re-checked before merge) |
| Frontend Build (TypeScript + Vite) | pending at review time |
| Documentation Build (Docusaurus) | pending at review time |
| API Types (OpenAPI -> TypeScript) | pending at review time |
| PR conventions (linked issue) | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. A grep of the added lines for Google/HF key shapes and credentialed DSNs found nothing. The key state file stores variable names and reset times only; a test asserts the key value is absent. Errors log the variable name, never the key. `YouTubeListClient` logs only the exception type for transport errors, because the URL carries the key.
- Fabricated data in a served path: clean. No `api/` or `web_app/` change.
- Personal data / privacy: clean. The tool reads public government channel metadata through the official API; no person data. API calls identify as `open-navigator/1.0`.
- Destructive or bulky data changes: clean. No deletes, no large files. The resolver writes CSVs under `data/cache/` and catalogs through the existing loader.

## Strengths
- The silent-empty failure is fixed at its root. `is_quota_error` reads the JSON error body that the old code took for "no items", and the all-out case is counted and logged per call.
- The shared state file makes the set-aside hold across the per-jurisdiction loader subprocesses.
- Cheap paths everywhere: batched `channels.list` for search hits, batched `videos.list` in the catalog loader, an early stop at the date cutoff, and the 100-unit live search skipped when the uploads already cover the window.
- The survey resolver reuses Discover's gates (junk flag, `title_names_other_government`) and adds a conservative rule for embedded videos (the channel must name the government).
- Existing shell runners that asked for 100 or 150 videos keep their full history with `--days 0`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None remaining. Found and fixed in 74351cc53: `found_on_government_site` accepted any `.us` host (for example a business on `.us`). It now accepts only state or local `.us` hosts (`<x>.<state>.us`, `k12`). A regression test was added.

### 🔵 Nits / suggestions (Minor)
- `packages/scrapers/src/scrapers/youtube/scrape_youtube_channels.py` (`get_channel_videos`): a non-quota, non-403 `HttpError` partway through paging now returns `[]`. The old code returned the videos already collected. Traced: the error is raised inside `_get_channel_videos_api`, so the partial list is dropped. This is rare and the next run catches up; returning the partial list would need the helper to catch and return it.
- `resolve_survey_youtube_links.choose_candidates`: township and school-district rows pass `jurisdiction_type="municipality"` to `title_names_other_government`. That can only over-reject, never over-accept, and the default `--entities` is county and municipality.
- The edited legacy files keep their `Dict`/`List`/`Optional` annotation style in new code (ruff UP006/UP045). This is consistent with the file, and CI does not run ruff.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3563-...`; `Closes #3563`, `Closes #716`; #3563 has all four parts and a Story line (triage, SCRUM-2348) |
| Conventional Commits | Yes | Both agent commits carry the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | New CLI `python -m scrapers.youtube.resolve_survey_youtube_links`; nothing in top-level `scripts/` |
| dbt for transformations | Yes | SQL in Python only selects rows to work on (ingestion), no transformation |
| Naming | Yes | `state_code`, `website_url` |
| Keys | n/a | No served model changed |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | Yes | `web_docs/docs/development/batch-jobs-discover.md` updated; new `youtube-discover-quota-and-survey-links.md` (kebab-case, frontmatter) |
| Telemetry and logging | Yes | loguru throughout |
| Tests | Yes | Each behaviour change has a test that fails on main (rotation, set-aside, SKIPPED logging, batching, cutoff stop, gates, defaults, launch order, unstamped-on-quota) |
| Shared libraries | Yes | `pytest packages/scrapers/tests` plus dependents in `tests/`, `packages/ingestion`, `packages/core-lib` |
| Scraping rules (AGENTS.md) | Yes | Official API only, identified as `open-navigator`, one call at a time with a delay, and a 403 quota answer rotates or stops, never hammers |

## Test Coverage
- Run locally on the worktree (`PYTHONPATH` set to the worktree packages):
  - `pytest packages/scrapers/tests`: 862 passed, 2 skipped.
  - Dependents (23 files across `tests/`, `packages/ingestion/tests`, `packages/core-lib/tests`): 205 passed, 3 skipped.
  - New test file after the `.us` fix: 22 passed.
- `ruff check` is clean on the new modules and the new test.
- Read-only warehouse dry run (no API calls):
  - Counties and cities: 6,547 links, 3,240 places, 1,604 in the launch set, about 1,927 units (versus 324,000 with search).
  - With townships and school districts added: 14,355 links, 7,057 places, about 4,221 units.
- Not tested: a live API run (it spends quota), and real `googleapiclient` behaviour beyond the `HttpError` shape built in the tests.

## Verdict
approve-with-nits. Merge once the required checks are green. The nits are optional follow-ups and do not need their own issues.
