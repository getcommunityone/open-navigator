---
pr: 5783
branch: fix/5779-discover-home-line-retry
title: "fix(scrapers): Discover asks a town website once from the home line when it refuses the VPN (#5779)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: f8687d227b0a
verdict: approve-with-nits
---

# PR Review: fix(scrapers): Discover asks a town website once from the home line when it refuses the VPN (#5779)

## Summary

Discover now follows the owner's one-retry rule (#2555) for a town's own site: a 403 or bot check over the VPN is asked
once more from the home line. A site that cuts the VPN off is remembered, so its other pages don't wait again. The survey
can re-read the sites it marked blocked before it had that retry. Read in full by the agent that wrote it; no second
reviewer.

## Scope of Change

- `dead_hosts.py`: the retry, once per host, with a 2 second pause.
- `scrape_http.py`: remembers a host after its existing home-line retry works.
- `survey_meeting_sources.py`: `--retry-blocked`.
- `platform_detector.py`: a city's own `/calendar.aspx` is not Legistar.
- Tests and `web_docs/docs/data-sources/youtube-discovery.md`.

## Rules checked

- **Scraping (AGENTS.md):** a 429 never gets the retry. Google, YouTube and shared vendor hosts never get it. A second
  refusal stands. The crawler still names `open-navigator`. No login, no bot check passed.
- **Secrets, personal data, fabricated data, destructive changes:** none.
- **Lint:** no new `ruff` errors against `main`; one old one is gone.

## Tests

- 102 passed on the new file and the four files nearest the change. The 31 wider files (686 passed, 2 skipped) ran before
  the second commit; Backend Tests covers them on the latest one.
- Real site, VPN on: www.mtnbrook.org was cut off over the VPN and read from the home line.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `remember_direct_host` in `scrape_http` now also applies after a one-off VPN failure, so a healthy site can move to the
  home line until its entry expires. Its pacing and stop rules are the same there.
- `--retry-blocked` relies on a fixed date (2026-12-15). It can be removed once the re-read is done.

## Verdict

**approve-with-nits**
