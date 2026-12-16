---
pr: 4104
branch: feat/2767-league-save-tasks
title: "feat(ingestion): queue refused league directory pages for a person to save"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Claude Opus 5.5 (the author session, cloud worker 2)
verdict: approve
---

# PR Review: refused league directory pages in the save-a-page queue

## Summary
Adds `league` tasks to the save-a-page queue from the league-of-cities cache (refused homepage, `fetch_failed` pages)
and files a saved league page under `leagueofcities/<ST>/saved_pages/` with an index line. The API already routed
`league` tasks and had their "what to look for" text, so `submit` now picks the right cache by kind with no API
change. Read-only over cache files; nothing fetches. Refs #2767: the league downloader reading `saved_pages/` is next.

## Scope of Change
- Files changed: 3 (+ this review)
- Areas touched: packages (scrapers), web_docs
- Range reviewed: `origin/main..feat/2767-league-save-tasks`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Tasks come only from cache records; test fixtures use example domains.
- Personal data: clean. League directory pages list governments, not residents.
- Destructive: clean. Writes only new files and appends an index line; never deletes.

## Findings
- Blocking: none.
- Should fix: none.
- Nits: none.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Scraping rules (no bot-check bypass) | Yes | bot-check pastes refused; a person saves the page |
| New Python in packages/ | Yes | `scrapers.state_directories.save_page_queue` |
| Docs with the change | Yes | `google-website-lookup.md` |
| Issue, branch, Conventional Commit | Yes | #2767 |

## Test Coverage
`test_save_page_queue_league_2767.py`: task building (homepage and page reasons, state filter, missing dir, broken
JSON), filing into the league cache, the saved URL dropping out, bot-check refusal. 21 save-page tests pass locally.

## Verdict
approve
