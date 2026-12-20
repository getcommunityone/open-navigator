---
pr: 4811
branch: feat/4738-add-122-gov-channels
title: "feat(youtube): add Open Publica and LocalView channel catalog loader (#4738)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(youtube): add Open Publica and LocalView channel catalog loader (#4738)

## Summary
Adds `packages/scrapers/src/scrapers/youtube/catalog_discovered_channels.py` (+1,172) to resolve Open Publica and LocalView candidate channels via official YouTube Data API v3 (`YouTubeKeyPool`), apply conservative non-government/junk screening, match `gold.jurisdictions` (including consolidated aliases, township/charter preference, and LocalView title override when `st_fips` disagrees), and idempotently insert missing rows into `bronze.bronze_events_channels` and `bronze.bronze_youtube_channel_classification`. Adds offline unit tests (+234) and updates `web_docs/docs/development/youtube-channel-rules.md` (+20). Closes #4738; follow-up #4810.

## Scans
- **Secrets / Security:** Clean. Nit #1 fixed before merge: `_yt_get_json` now raises `YouTubeStopError(...) from None` so `HTTPError.url` (which holds `?key=...`) is not chained onto tracebacks.
- **Scraping & HTTP politeness (`AGENTS.md`):** Clean. Official YouTube Data API v3 batched 50/call, sequential with `YouTubeKeyPool` and `USER_AGENT`, stops immediately on non-quota HTTP `403`/`429`.
- **Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Dry-run by default; `ON CONFLICT (channel_id) DO NOTHING` never overwrites existing rows or classifications.
- **Conventions & sync:** Clean. Branch `feat/4738-add-122-gov-channels` (slug 20 chars), `Closes #4738`, Jira Attributes table (`OPS` / `OPS-2.1` / `SCRUM-2812`), `jcbowyer` (`Trusted author` + `PR conventions` passed), docs updated in same PR, no overlap with open PRs `#4761`/`#4763`/`#4807`/`#4808`/`#4809`.

## Verification
- Full diff, issue #4738, and open PR list inspected directly.
- Author verified: `pytest` (`8 passed`), `ruff check` clean, live `dev` apply (`bronze_events_channels`: `4,867 -> 4,987`, `bronze_youtube_channel_classification`: `2,188 -> 2,190`), `0` `unmatched_place` rows.
- Wait for all CI checks to turn green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `packages/scrapers/src/scrapers/youtube/catalog_discovered_channels.py`: Fixed before merge — raised `YouTubeStopError(...) from None` so `HTTPError.url` (which holds `?key=...`) is not chained onto tracebacks.
- `packages/scrapers/src/scrapers/youtube/catalog_discovered_channels.py`: Default-allow junk screening only blocks empty/radio/newspaper channels; add explicit TV-news/church/personal-creator screening before reusing on uncurated inputs.
- `packages/scrapers/src/scrapers/youtube/catalog_discovered_channels.py`: Word-prefix guard skips title overrides when `lv_norm` is a prefix of `stated_norm` (e.g., `"Springfield"` vs `"City of Springfield Gardens"`).
