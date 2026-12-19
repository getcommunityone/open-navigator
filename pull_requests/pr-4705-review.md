---
pr: 4705
branch: feat/4574-parentsquare-reader
title: "feat(scrapers): add ParentSquare board agenda/minutes file reader (#4574)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: e9b510522f1deb33170b04d7066c14389cd1c78a
verdict: approve-with-nits
---

# PR Review: feat(scrapers): add ParentSquare board agenda/minutes file reader (#4574)

## Summary
Adds `scrapers.platforms.parentsquare` (`platform = 'parentsquare'`), strictly implementing the owner's narrow `#4681` / PR `#4682` `AGENTS.md` exception for public, no-sign-in school board agenda and minutes PDFs on `files.smartsites.parentsquare.com`. Reads only already-discovered `kind = 'meeting_documents'` links from `bronze.bronze_jurisdiction_page_link` (never crawls `www.parentsquare.com`), enforces exact host / `https://` / `.pdf` / no-query URLs, rejects student/directory/roster/handbook/message/feed/IEP/FERPA and ambiguous filenames, requires one unambiguous date, defaults to dry-run, wires `'parentsquare'` into `doctext.PLATFORMS`, dbt `accepted_values`, `event_meeting_document.odcs.yaml` (`+1` line), and `place_platform_meeting.sql`, updates `meeting-platform-readers.md`, and adds 27 unit tests. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 8 (+434 / -3)
- Areas touched: packages/scrapers / dbt_project / web_docs
- Commits: `e9b510522` feat(scrapers): add ParentSquare board agenda/minutes file reader (#4574)

## CI Status
| Check | Status |
|---|---|
| Trusted author / PR conventions / CI - Build & Test / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (dry-run totals grounded in local warehouse: `122` districts, `542` meetings, `564` files kept).
- **Personal data / Privacy and data ethics:** clean. Strictly honors the owner's narrow `#4681` ParentSquare exception: `https://files.smartsites.parentsquare.com/<site_id>/<file>.pdf` only, `kind = 'meeting_documents'` only, no sign-in, blocks student/minor/directory/message/feed/IEP/FERPA filenames, zero crawling of `www.parentsquare.com`. Downstream privacy rule still applies: any student named in a PDF is never named, quoted, or tagged in served paths.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean (dry-run by default; `--apply` writes to local warehouse only, never Neon).

## Strengths
- Exact host, scheme, extension, query-free, and `unquote()` filename validation (`parse_file_url`, `classify_filename`).
- Conservative single-date rule (`len(found) == 1`) avoids misdating undated or multi-date files.
- All platform lists synced cleanly (`doctext.PLATFORMS`, `stg_platform_meetings`, `event_meeting_document`, `event_meeting_document.odcs.yaml`, `place_platform_meeting.sql`).
- Zero overlap with open PRs `#4699` and `#4700`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/scrapers/src/scrapers/platforms/parentsquare.py:306-310`: optional future belt-and-suspenders filename exclusions: `closed`, `executive`, `confidential`, `expulsion`.
- `parentsquare.py:425`: two meetings on the same date group into one row (`raw.files` keeps all URLs; `agenda_url`/`minutes_url` keep the first of each).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4574-parentsquare-reader` (slug 19 chars <= 40); `Refs #4574`; Jira Attributes table (`SRC` / `SRC-3.1`) |
| Conventional Commits | Yes | `feat(scrapers): ...` |
| New Python in `packages/` | Yes | `python -m scrapers.platforms.parentsquare [--limit N] [--since ...] [--apply]` |
| Scraping & owner approval | Yes | Owner's narrow `#4681` / PR `#4682` exception strictly enforced |
| ODCS | Yes | `models.odcs --check` reported passing (`213` contracts) |
| Docs | Yes | Updates `web_docs/docs/development/meeting-platform-readers.md` |
| Tests | Yes | `pytest` `27 passed`, `ruff` clean, `dbt parse` exit 0 |
| Author trust | Yes | `jcbowyer` |

## Test Coverage
- Reported locally: `pytest packages/scrapers/tests/test_parentsquare_4574.py` (`27 passed`), `ruff` clean, `models.odcs --write && --check` (`213` valid), `dbt parse --no-partial-parse` exit 0, dry-run on local warehouse (`2,345 -> 122` districts / `542` meetings / `564` files).
- Pending in CI: remaining required checks.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
