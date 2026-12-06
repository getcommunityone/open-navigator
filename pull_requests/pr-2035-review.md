---
pr: 2035
branch: fix/2011-civicclerk-paging-and-files
title: "fix(scrapers): follow CivicClerk @odata.nextLink, map publishedFiles, and register Tuscaloosa"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(scrapers): follow CivicClerk @odata.nextLink, map publishedFiles, and register Tuscaloosa

## Summary

This PR fixes #2011: `_read_civicclerk()` now follows `@odata.nextLink` across pages (omitting `$top` so OData doesn't stop at 100 events), `meetings_from_civicclerk()` maps `publishedFiles` (`Agenda`/`Agenda Packet` → `agenda_url`, `Minutes`/`Synopsis` → `minutes_url`) to CivicClerk's verified OData PDF stream endpoint `GetMeetingFileStream(fileId=<id>,plainText=false)`, and Tuscaloosa (`tuscaloosa_0177256`, AL, `tuscaloosaal.portal.civicclerk.com`) is registered in `discover.REGISTERED_PORTALS` with `--civicclerk-tenant` support in `run.py`. Both should-fix items and all minor nits from the initial rubric review were resolved in the follow-up commit. Verdict: **approve**.

## Scope of Change
- Files changed: 5 (excluding this review file)
- Areas touched: packages/scrapers, web_docs
- Range reviewed: `1499809f..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean.
- **Personal data / privacy & data ethics (#1080):** clean. CivicClerk is an explicitly listed public meeting vendor under `AGENTS.md`, fetched politely via `PoliteClient`.
- **Destructive or bulky data changes:** clean; no schema change.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (resolved in follow-up commit)
1. Added `resolve_civicclerk_tenant()` in `run.py` to validate `--civicclerk-tenant` arguments (rejecting blank values, reserved hosts, and non-CivicClerk URLs instead of building bogus portal URLs).
2. Validated `@odata.nextLink` scheme (`http`/`https`) and normalized `http://` → `https://` in `_read_civicclerk()` so proxy nextLinks never downgrade TLS or split `PoliteClient` robots cache.

### 🔵 Nits (resolved in follow-up commit)
1. Accepted digit-string `fileId` in `civicclerk_file_url()` and explicit `type == "Synopsis"` in `_civicclerk_event_files()`.
2. Guarded against non-dict JSON payloads in `_read_civicclerk()`, used `all(d < since for d in dated)` over `startDateTime` for resilient pagination cutoff, and logged a warning if `max_pages` truncates pagination.
3. Normalized CivicClerk dedup keys by tenant in `run.py` and added unit tests for `http://`/off-host nextLinks, `fileId` edge cases, and `--civicclerk-tenant` validation.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2011-civicclerk-paging-and-files`, `Closes #2011`, issue #2011 has all 4 sections |
| Conventional Commits | Pass | Conventional Commit messages with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| Naming | Pass | No schema change; confirmed `GetMeetingFileStream` URL live before coding |
| Docs | Pass | Updated `web_docs/docs/development/meeting-documents.md` |
| Tests | Pass | 52 platform/doctext tests pass; live Tuscaloosa sync landed 177 meetings (126 agendas, 99 minutes) across 12 pages and `doctext` reads the PDFs |

## Verdict
**`approve`** — Ready to merge once required CI checks finish green on the latest commit and Tuscaloosa `doctext` extraction finishes cleanly.
