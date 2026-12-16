---
pr: 4111
branch: feat/2767-league-read-saved
title: "feat(ingestion): read saved league pages before fetching them"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Claude Opus 5.5 (the author session, cloud worker 2)
verdict: approve
---

# PR Review: the league downloader reads saved pages

## Summary
`crawl_state_league` now reads a page a person saved (`leagueofcities/<ST>/saved_pages/`) instead of fetching it, and
fetches only unsaved URLs, pausing after each real request as before. `league_saved_pages` maps URL to file, ignores
missing files and paths outside the folder, and the last index line wins. This closes the loop opened by #4104: a page
saved through the queue now fills the state's directory. Refs #2767.

## Scope of Change
- Files changed: 4 (+ this review)
- Areas touched: packages (scrapers), web_docs
- Range reviewed: `origin/main..feat/2767-league-read-saved`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean; a saved page is the government league's own page, saved by a person.
- Personal data: clean; league directories list governments.
- Destructive: clean; reads files only.

## Findings
- Blocking: none.
- Should fix: none. Checked: the pause now follows every network fetch and never a saved read, which keeps the
  one-request-at-a-time, slow pacing for real requests (AGENTS.md, Scraping).
- Nits: none.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Scraping: no bot-check bypass, slow | Yes | saved pages replace requests; pacing unchanged for fetches |
| Docs with the change | Yes | `google-website-lookup.md` |
| Issue, branch, Conventional Commit | Yes | #2767 |

## Test Coverage
Mock-transport tests: a saved homepage isn't requested and gives no homepage error; without one the homepage is
requested and refused; index rules (missing file, last line, path escape). 18 related tests pass locally.

## Verdict
approve
