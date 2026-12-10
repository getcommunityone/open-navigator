---
pr: 3047
branch: feat/3046-survey-all-meeting-sources
title: "feat(scrapers): survey every city, county and school district website for meeting sources"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: python-packages-specialist subagent (read-only) and coordinator
head_sha: bcaffdfe9
verdict: approve-with-nits
---

# PR Review: feat(scrapers): survey every city, county and school district website for meeting sources

## Summary
This PR makes `scrapers.discovery.survey_meeting_sources` run over every city, town, county and school district that has a website.
- It selects with `--types` and `--states`, skips governments already surveyed, and saves every `--batch N` governments.
- It adds school-district name checks, so district sites and channels are recognised.
- The first version had five Important problems for a 36,000-site run. Three were fixed in `bcaffdfe9`, and the
  other two are covered below:
  - numbered districts never matched their own name;
  - city and county districts of one place took each other's channels;
  - vendor probes attached the city's portal to a district;
  - failed sites were never retried (fixed with `--retry-failed`, and history is now saved before the rows);
  - website ranking dropped district URLs (does not apply, see below).

Each fix has a regression test, and the scraping rules are unchanged. Verdict: approve-with-nits. The nits are optional
and don't block the full run.

## Scope of Change
- Files changed: 3 (+379 / -16, excluding `pull_requests/`)
- Areas touched: packages (scrapers), web_docs
- Commits:
  - d24b61044 feat(scrapers): survey every city, county and school district website for meeting sources (#3046)
  - 3e5d9b0ba feat(scrapers): survey saves every --batch N governments so a long run keeps its work (#3046)
  - bcaffdfe9 fix(scrapers): school-district name checks, no city vendor probes for districts, --retry-failed (#3046)
- Range reviewed: `origin/main...bcaffdfe9`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks on the head commit |
| Documentation Build | see PR checks on the head commit |
| Backend Tests | see PR checks on the head commit |
| API Types | see PR checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens or credentialed URLs in the diff.
- **Fabricated data in a served path:** clean. No `api/` or `web_app/` changes.
- **Personal data:** clean. Rows hold government meeting-platform URLs only.
- **Destructive data changes:** clean. The added SQL is reads only (`SELECT`, `EXISTS`, `to_regclass`). The per-government
  replace in `write_rows` already existed and is unchanged.

## Strengths
- The selection is pure (`selection_sql`) and unit-tested, and resume is just "run the same command".
- `--batch` turns a multi-day, all-or-nothing run into one that keeps its work.
- The school-district checks prefer missing a source over attaching another government's source.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important): all fixed in bcaffdfe9 or not applicable
1. **Numbered districts didn't match their own name** (`_core_name`, `names_government`). Verified by the reviewer
   with "Independent School District 625" and "Sioux Falls School District 49-5". Fixed:
   - trailing numbers and codes are stripped;
   - "community unit" is stripped;
   - the district's full name always matches.

   Test: `test_numbered_school_districts_match_their_own_name`.
2. **City and county districts took each other's pages and channels.** "Marshall City Schools" passed for Marshall County
   School District. Fixed:
   - the words after a district's name no longer allow city or county;
   - the bare place name matches only "X Schools", "X School District" or "X Board of Education".

   Test: `test_school_district_never_takes_the_other_qualifier`.
3. **Vendor probes attached the city's portal to a district.** Verified with `vendor_page_matches` on a Springfield, OR
   city agenda. Fixed: school districts skip `probe_vendor_hosts`. Test: `test_school_district_skips_vendor_probes`.
4. **Website ranking drops district URLs whose host lacks the name.** It doesn't apply here:
   - `rank_websites` only drops `wikidata` and `scraped` rows;
   - every school-district website in `int_jurisdiction_websites` is from `nces_directory` (9,941) or `gsa` (45).

   Checked on the local warehouse on 2026-12-10. No change. Adding the bare place name as a host token would rank the
   city's site for the district.
5. **Failed sites were never retried, and history could be lost on a crash.** Fixed:
   - `--retry-failed` re-reads `unreachable` and `missing` sites, never `blocked` ones (403/429/bot check means stop);
   - history is now written before each batch's rows (history upserts on `meeting_source_id`, so a repeat is safe).

   Test: `test_selection_retry_failed_reads_unreachable_and_missing_but_never_blocked`.

### 🔵 Nits / suggestions (Minor)
- The YouTube search cap is spent on the first batches in state order. The full run uses no `--youtube-search`, so this
  doesn't bite.
- The JSON/CSV report is written only after the loop, so an interrupted run has no report. The database rows are kept.
- Concurrency is per government, not per host. A county and its school district on one domain could be fetched at once.
  This predates the PR.
- There's no global stop after many 403/429s across different hosts. Each host still stops on its own. This predates
  the PR.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3046-...`, `Closes #3046`, the issue has all four parts |
| Conventional Commits | ✅ | All three commits, with co-author trailers |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | ✅ | `python -m scrapers.discovery.survey_meeting_sources`; nothing in `scripts/` |
| dbt for transformations | ✅ | Ingestion only; no SQL transformation in Python |
| Naming | ✅ | n/a (bronze table unchanged) |
| Keys | ✅ | n/a (no `public` model) |
| Calendar years | ✅ | n/a |
| Scope label / match evidence | ✅ | n/a (no UI) |
| Docs | ✅ | `web_docs/docs/development/data-center-meeting-sources.md`, "Survey everyone (#3046)" |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 12 new tests; each fix has a test that fails without it |
| Shared libraries | ✅ | scrapers survey, platforms and history tests run |

## Test Coverage
- Local run: `PYTHONPATH=packages/scrapers/src pytest packages/scrapers/tests/test_survey_meeting_sources.py test_platforms.py
  test_meeting_source_history_1824.py`, 88 passed.
- `ruff check` on the changed files shows only the file's existing style rules (UP045, FURB167, UP017 and others on lines
  this PR didn't change).
- Live dry run on AL (`--limit 3`, no `--apply`) selected 3 municipalities and wrote nothing.
- Not run: a live `--apply` run, which starts after merge. The `web_docs` build is left to CI.

## Verdict
**approve-with-nits.** The Important findings are fixed or shown not to apply. The nits can be follow-ups and don't block
the run.
