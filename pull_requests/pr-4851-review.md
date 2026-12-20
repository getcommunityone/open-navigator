---
pr: 4851
branch: fix/4839-loc-heading-wikidata-429
title: "fix(places): log Wikidata 429 details and add wbgetentities/batch flags (#4839)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: fix(places): log Wikidata 429 details and add wbgetentities/batch flags (#4839)

## Summary
Hardens `packages/ingestion/src/ingestion/wikidata/place_loc_names.py` (+145/-16) with raw `Retry-After` and sanitized 240-char body snippet logging on HTTP `403`/`429` (`Blocked(...) from None`), adds `--source {sparql,api}` (MediaWiki `wbgetentities`, up to 50 items/call, skipping deprecated rank, reading `P244` + `P1810`), adds `--batch-size` and `--max-batches` flags while keeping the shared `User-Agent` unchanged, adds 3 offline unit tests (+98), and documents the 2026-12-19 `429` timeline and recovery commands in `web_docs/docs/data-sources/library-of-congress-place-names.md` (+30). Refs #4839.

## Scans
- **Secrets / Scraping (`AGENTS.md`) / Privacy / Neutrality / Destructive changes / Owner gates:** Clean. Zero live calls to `query.wikidata.org`; shared `User-Agent` unchanged; no chained `HTTPError`; additive recovery flags and docs only.
- **Conventions & sync:** Clean. Branch `fix/4839-loc-heading-wikidata-429` (slug 24 chars), `Refs #4839`, Jira Attributes table (`CORE` / `CORE-4.2` / `SCRUM-2865`), `jcbowyer`, docs updated in same PR, no overlap with open PRs `#4761`/`#4763`/`#4852`.

## Verification
- Full diff, issue #4839, and open PR list inspected directly.
- Author verified: `pytest` (`13 passed`) and `ruff check` clean.
- Wait for CI checks to pass green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `packages/ingestion/src/ingestion/wikidata/place_loc_names.py`: Optional empty-list guard in `api_url([])` for direct callers.
