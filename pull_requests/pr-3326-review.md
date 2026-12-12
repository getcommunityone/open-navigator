---
pr: 3326
branch: feat/3180-read-every-known-portal
title: "feat(scrapers): read upcoming meetings from every known meeting portal (#3180)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (read-only review of the diff, traced against the code)
verdict: approve-with-nits
---

# PR Review: feat(scrapers): read upcoming meetings from every known meeting portal (#3180)

## Summary
The PR makes the portal crawler read every known meeting portal (`--known-sources`, with `--data-center` kept as an alias), makes `doctext` read agendas for all platforms, adds `doctext --upcoming`, and widens the `platform` accepted_values test to the platforms the crawler writes. The SQL change, the argument plumbing and the platform lists are correct, and the scraping rules in AGENTS.md are respected. Two nits (an outdated `--platform` choices list and line length) do not block. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 8 (+147 / -14)
- Areas touched: packages (scrapers), dbt_project (staging schema tests), web_docs, agents (nightly-crawl command)
- Commits:
  - 873f69f0b feat(scrapers): read upcoming meetings from every known meeting portal (#3180)
  - 86a5b2f6c feat(scrapers): doctext --upcoming reads only agendas of meetings today or later (#3180)
  - c8d6eff5f docs(nightly): first full portal read took 7.5 hours (#3180)
  - 766220c40 docs(topic-upcoming): coverage after reading every known portal (#3180)
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | in progress when read; re-check before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (the docs mention `SURVEY_DATABASE_URL` by name only, no values).
- Fabricated data: clean. The numbers in `topic-upcoming.md` and `nightly-crawl.md` are reported run results from the local warehouse (dated 11-12 Dec 2026), not served code paths.
- Personal data: clean.
- Privacy / scraping: clean. Platforms are the meeting vendors named in AGENTS.md. The crawler keeps its `open-navigator` User-Agent (`platforms/http.py`), one request at a time per host, `--min-interval`. 403 and 429 are recorded as blocked and not retried. `doctext` stops at 403/429 (`BLOCK_STATUSES`). The doc says so.
- Destructive or bulky changes: clean. No deletions and no data files.

## Strengths
- `build_select_sql(upcoming_only=...)` adds `AND k.meeting_date >= current_date` after `WHERE k.census_geoid IS NOT NULL`, so it combines correctly with the `done` and platforms clauses. `upcoming_only` is passed through `select_docs` and both `run` branches (dry-run and real). `doc_types` is narrowed to agendas under `--upcoming`.
- The default run passes `platforms=()`, so no `ANY(platforms)` filter is applied and every platform is read. This also covers the platforms in the new list.
- The dbt accepted_values list (legistar, granicus, the 10 `public_portals.READABLE` names, vimeo) matches `READABLE_PLATFORMS` in `run.py`. The doctext `PLATFORMS` list is the same set without vimeo, which has no document links.
- `--data-center` keeps working through the parser alias, and a test covers it.
- The nightly doc and `topic-upcoming.md` are updated in the same PR (docs-with-change).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions
- `packages/scrapers/src/scrapers/platforms/doctext.py` (the `main()` argparse, ~line 427): `--platform choices=PLATFORMS` still rejects any platform outside that list (for example `vimeo`), while the default run now has no filter at all. This is harmless, but the help text "default all of: ..." now means "no filter". Say so, or note that the list is only the `--platform` choices.
- `doctext.py`, `run()` (~lines 381 and 387): the two `select_docs(...)` calls are 126 to 131 characters wide. Wrap them (Ruff line-length). Repo-wide ruff on this directory reports many pre-existing errors, so this is style only.
- `topic-upcoming.md` says "`--data-center --known-sources`". The two are the same flag, so use `--known-sources` alone.
- `_m()` in `test_platforms_known_sources_3180.py` wraps a long line. This is cosmetic.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `feat/3180-...`; the body says `Closes #3180`. I did not re-check the issue's four parts, because the PR conventions check covers that. |
| Conventional Commits | Pass | All four commits. The trailer was not checked. |
| No fabricated data | Pass | Doc figures are recorded run results. |
| New Python in `packages/` | Pass | Nothing added to `scripts/`; runs as `python -m scrapers.platforms.*`. |
| dbt for transformations | Pass | Only a test and descriptions changed; no SQL logic added to Python (the `doctext` SELECT is ingestion bookkeeping). |
| Keys / naming | Pass | No model structure change. |
| Docs | Pass | Existing pages updated, kebab-case. |
| Logging | Pass | loguru, as before. |
| Tests | Pass | See below. |
| Shared libraries | Pass | `packages/scrapers` tests run. |

## Test Coverage
- New tests: the default run applies no platform filter; `--upcoming` adds the date clause, passes `upcoming_only` and agenda-only doc types; `--known-sources` and the `--data-center` alias parse; `summarize` counts upcoming meetings, upcoming meetings with an agenda URL, and upcoming governments (the first two checked against hand-built meetings).
- Run locally: `PYTHONPATH=packages/scrapers/src pytest packages/scrapers/tests/test_platforms*.py -q` gives 66 passed. dbt and the crawlers were not run (not asked); the PR body reports a `dbt build` pass of 33 on the local warehouse.
- Not tested: the SQL against a real database (only string assertions on the generated SQL).

## Verdict
approve-with-nits. Nothing must change first. Confirm the required CI checks are green on the head commit before merging.
